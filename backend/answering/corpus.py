"""Development corpus from pinned official-source captures. No database writes."""
from collections import defaultdict
from dataclasses import dataclass
import json
from pathlib import Path
import re
import sqlite3
from threading import Lock
from urllib.parse import urlparse

import httpx
import numpy as np

from backend.config import ROOT
from backend.embeddings import CF_MODEL, CF_REVISION
from backend.knowledge_models import digest, references
from backend.models import Evidence

PIN = ROOT / "planning/sih26045-intake/intake.json"
WARNING = "Development corpus. Source currency and legal applicability have not been independently reviewed."


@dataclass(frozen=True)
class Passage:
    evidence: Evidence
    topic: str


def archived_passages():
    from scripts.prepare_intake import manifest, prepare

    batch = list(prepare())
    if manifest(batch) != json.loads(PIN.read_bytes()):
        raise ValueError("The archived extractions do not reproduce the pinned manifest.")
    for document in batch:
        source = document["source"]
        for unit in document["units"]:
            if unit["tables"]:
                continue
            yield Passage(Evidence(
                id=unit["id"], title=source["title"], locator=unit["locator"],
                text=unit["body"], url=source["url"], jurisdiction=source["jurisdiction"],
                version=document["snapshot"], checked_on="unverified", review_status="unverified",
                provenance={"sha256": unit["sha"], "original_sha256": document["hash"],
                            "publisher": source["authority"], "dates_verified": False},
            ), source["topic"])
    base = json.loads((ROOT / "deployment/phase1-corpus.json").read_bytes())
    sources = {source["id"]: source for source in base["sources"] if source["active"]}
    for chunk in base["chunks"]:
        if not (source := sources.get(chunk["source_id"])):
            continue
        yield Passage(Evidence(
            id="archive-" + chunk["id"], title=source["title"], locator=chunk["locator"],
            text=chunk["text"], url=source["url"], jurisdiction=source["jurisdiction"],
            version=source["version"], checked_on=source["checked_on"], review_status="unverified",
            provenance={"sha256": digest(chunk["text"]), "publisher": source["authority"],
                        "dates_verified": False},
        ), source["topic"])


def cached_vectors(passages, embedder, path: Path):
    """Cache only public passage vectors, keyed by the exact embedding input and profile."""
    path.parent.mkdir(parents=True, exist_ok=True)
    inputs = [f"{p.evidence.title}\n{p.evidence.locator}\n{p.evidence.text}" for p in passages]
    inputs = [item[:4500] for item in inputs]
    keys = [digest(f"{CF_MODEL}/{CF_REVISION}\n{item}") for item in inputs]
    prior = {}
    with sqlite3.connect(path) as db:
        db.execute("create table if not exists vectors (key text primary key, vector blob not null)")
        prior.update(db.execute("select key, vector from vectors"))
        missing = list({key: value for key, value in zip(keys, inputs) if key not in prior}.items())
        for start in range(0, len(missing), 24):
            batch = missing[start:start + 24]
            encoded = embedder.encode([value for _, value in batch])
            rows = [(key, np.asarray(vector, dtype="<f4").tobytes())
                    for (key, _), vector in zip(batch, encoded, strict=True)]
            db.executemany("insert or ignore into vectors values (?,?)", rows)
            db.commit()
            prior.update(rows)
    return np.stack([np.frombuffer(prior[key], dtype="<f4") for key in keys])


def search_terms(query):
    return list(dict.fromkeys(re.findall(r"[^\W_\d]+", query.casefold())))[:24]


def provision_heading(text):
    # Captured legislation generally starts with the provision caption. Preserve
    # the source body unchanged and index the lead separately from the document title.
    return re.split(r"\s+[—–]\s*|\n|(?<=\.)\s+(?=\()", text.lstrip(), maxsplit=1)[0][:210]


def locator_key(locator):
    head = locator.split(" · ", 1)[0].strip().casefold()
    return " ".join(head.split())


def document_key(evidence):
    return evidence.jurisdiction, evidence.url, evidence.version, evidence.title


def excerpt_group(locator):
    return re.sub(r"\s+·\s+excerpt\s+\d+/\d+$", "", locator, flags=re.I)


class ArchiveIndex:
    def __init__(self, passages, embedder, vectors):
        self.passages = list(passages)
        self.embedder = embedder
        self.vectors = vectors
        if len({p.evidence.id for p in self.passages}) != len(self.passages):
            raise ValueError("Duplicate passage identifiers")
        if vectors.shape != (len(self.passages), 1024) or not np.isfinite(vectors).all():
            raise ValueError("Invalid vector matrix")
        self.scopes = defaultdict(list)
        self.locations = defaultdict(list)
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db_lock = Lock()
        self.db.execute("""create virtual table passages using fts5(
            scope unindexed, title, locator, heading, body, tokenize='porter unicode61')""")
        for index, p in enumerate(self.passages):
            e = p.evidence
            url = urlparse(e.url)
            if url.scheme != "https" and url.scheme != "http" or not url.hostname:
                raise ValueError("Invalid source URL")
            if not e.text.strip() or digest(e.text) != e.provenance["sha256"]:
                raise ValueError("Passage integrity check failed")
            self.scopes[e.jurisdiction].append(index)
            self.locations[document_key(e), locator_key(e.locator)].append(e)
            self.db.execute("insert into passages values (?,?,?,?,?)",
                            (e.jurisdiction, e.title, e.locator, provision_heading(e.text), e.text))
        self.db.commit()
        self.db.execute("pragma query_only=on")

    def topics(self, scope):
        return sorted({self.passages[i].topic for i in self.scopes[scope]})

    def connected(self, evidence):
        """Resolve explicit links only within the same captured document edition."""
        doc = document_key(evidence)
        # Internal sub-sections are not references to another numbered section.
        text = re.sub(r"\bsub[-\s](?:section|rule|regulation)\b", "", evidence.text, flags=re.I)
        links = {locator_key(ref) for ref in references(text)}
        if re.search(r"\bthe schedule\b(?!\s+(?:[IVX]+|[0-9]+|[A-Z])\b)", text, re.I):
            links.add("schedule")
        links.update(locator_key(ref) for ref in re.findall(
            r"\b(?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth)\s+schedule\b", text, re.I))
        matches = {}
        group = excerpt_group(evidence.locator)
        if group != evidence.locator:
            for sibling in self.locations.get((doc, locator_key(evidence.locator)), ()):
                if sibling.id != evidence.id and excerpt_group(sibling.locator) == group:
                    matches[sibling.id] = sibling
        for link in sorted(links, key=lambda label: ("schedule" not in label, label)):
            parent = link.split("(", 1)[0]
            if parent == locator_key(evidence.locator).split("(", 1)[0]:
                continue
            candidates = self.locations.get((doc, link)) or self.locations.get((doc, parent), ())
            for passage in candidates:
                if passage.id != evidence.id:
                    matches.setdefault(passage.id, passage)
        return list(matches.values())[:3]

    def rank(self, issues, question, scope, timings):
        queries = list(dict.fromkeys([question, *(i.anchor for i in issues), *(i.query for i in issues),
                                      *(i.legal_terms for i in issues if i.legal_terms)]))
        try:
            vectors = dict(zip(queries, self.embedder.encode(queries), strict=True))
        except (ValueError, RuntimeError, httpx.HTTPError) as exc:
            timings["embedding_error"] = type(exc).__name__
            vectors = {}
        indices = np.array(self.scopes[scope], dtype=int)
        matrix = self.vectors[indices]

        def dense(query):
            if query not in vectors:
                return []
            scores = matrix @ np.asarray(vectors[query], dtype=np.float32)
            return indices[np.argsort(-scores, kind="stable")[:20]].tolist()

        def lexical(query, columns="heading body"):
            terms = search_terms(query)
            if not terms:
                return []
            match = "{" + columns + "} : (" + " OR ".join(f'"{term}"' for term in terms) + ")"
            with self.db_lock:
                return [i - 1 for (i,) in self.db.execute(
                    """select rowid from passages where passages match ? and scope=?
                    order by bm25(passages,0,0,0,3,1),rowid limit 20""", (match, scope))]

        original = dense(question)
        rankings = []
        for issue in issues:
            scores = defaultdict(float)
            lanes = [(1.0, dense(issue.query)), (1.0, lexical(issue.query)),
                     (0.65, original), (0.65, dense(issue.anchor)), (0.65, lexical(issue.anchor))]
            if issue.legal_terms:
                lanes.extend([(0.65, dense(issue.legal_terms)), (0.9, lexical(issue.legal_terms)),
                              (0.55, lexical(issue.legal_terms, "heading"))])
            for weight, lane in lanes:
                for rank, i in enumerate(lane, 1):
                    scores[i] += weight / (40 + rank)
            if issue.locator and issue.locator.casefold() in question.casefold():
                for i in indices:
                    e = self.passages[i].evidence
                    if e.locator.casefold() == issue.locator.casefold() and self.passages[i].topic in issue.topics:
                        scores[i] += 0.08
            for i in scores:
                if self.passages[i].topic in issue.topics:
                    scores[i] += 0.012 if self.passages[i].topic == issue.topics[0] else 0.004
            ranked = {}
            for i in sorted(scores, key=scores.get, reverse=True):
                e = self.passages[i].evidence
                ranked.setdefault((e.url, e.locator, e.provenance["sha256"]), e)
            rankings.append(list(ranked.values())[:12])
        return rankings


