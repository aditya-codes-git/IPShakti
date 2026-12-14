"""Ephemeral CLI experiment only. No server config, publication or database writes."""
import json
import re
import sqlite3
from pathlib import Path
from threading import Lock

from backend.knowledge_models import digest
from backend.models import Evidence
from backend.generation import Generator
from backend.generation_recovery import request_timeout
from backend.question_planning import anchor_matches, merge_rankings, REFERENCE

WARNING = 'UNVERIFIED DEVELOPMENT TEST ONLY — source editions, dates and applicability require legal review.'


class LocalExperiment(Generator):
    """Explicit loopback-only evaluation with the same citation and support checks."""
    def __init__(self, settings, model):
        if settings.app_env != 'staging' or not re.fullmatch(r'[a-zA-Z0-9_.:-]+',model):
            raise ValueError('Staging and a local Ollama model name required')
        self.provider = self.quota_scope = 'ollama'
        self.settings = settings
        self.model = model

    def warm(self):
        """Load weights once before per-turn deadlines. Do not send any user data."""
        import httpx
        from time import perf_counter
        start=perf_counter()
        with httpx.Client(trust_env=False,timeout=180) as client:
            response=client.post('http://127.0.0.1:11434/api/chat',json={
                'model':self.model,'messages':[],'stream':False,'options':{'num_ctx':12288}})
        response.raise_for_status()
        return round(perf_counter()-start,2)

    def _model(self):
        return self.model

    def _send(self, system, packet, schema, output_tokens):
        import httpx
        import time
        from backend.generation_recovery import current_budget
        started = time.monotonic()
        timeout = request_timeout(self.provider)
        messages=[{'role':'system','content':system+' Return JSON matching '+json.dumps(schema)},
                  {'role':'user','content':json.dumps(packet,ensure_ascii=False)}]
        if any(key.startswith('text_') for key in packet):
            # Devanagari needs more tokens than English on the local model.
            # Retain the overall request deadline and all translation checks.
            budget = current_budget.get()
            if budget:
                timeout = max(.1,min(55,budget.deadline-time.monotonic()))
            messages[-1]['content'] += '\nTranslate all values. '+system.split('Target for every field: ')[-1]
        with httpx.Client(trust_env=False,timeout=timeout) as client:
            response = client.post('http://127.0.0.1:11434/api/chat',json={
                'model':self.model,'think':False,'stream':False,'format':schema,
                'options':{'temperature':0,'num_ctx':12288,'num_predict':output_tokens},
                'messages':messages})
        self._record(response,packet,output_tokens,started)
        result = response.raise_for_status().json()
        if result.get('done_reason')!='stop' or result.get('prompt_eval_count',12288)>=12288:
            raise ValueError('Incomplete local response')
        return {'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':result['message']['content']}]}}]}


class ExperimentalCorpus:
    additional_topics = True
    ranker = None

    def __init__(self, repo, *, offline=False, ranker=None):
        self.ranker = ranker
        self.repo = repo
        self.settings = s = repo.settings
        if s.app_env != 'staging' or s.knowledge_channel or not s.knowledge_enabled:
            raise ValueError('Use isolated snapshot staging only')
        path = Path(__file__).resolve().parents[1]/'planning/sih26045-intake/intake.json'
        batch = json.loads(path.read_bytes())
        expected = {u['id']:(d,u) for d in batch for u in d['units']}
        self.offline = offline
        if offline:
            from scripts.prepare_intake import prepare, manifest
            rebuilt = list(prepare())
            if manifest(rebuilt) != batch:
                raise ValueError('Archived originals do not reproduce the pinned manifest')
            rows = [dict(id=u['id'], snapshot_id=d['snapshot'], document_id=d['document'],
                         text_sha256=u['sha'], body_sha256=d['hash'], official_url=d['source']['url'],
                         locator=u['locator'], original_text=u['body'])
                    for d in rebuilt for u in d['units'] if not u['tables']]
        else:
            rows = self.registry_rows(repo,expected)
        self.build(rows,expected)
        if offline:
            # Frozen public base documents only. No claim of live status.
            base = json.loads((path.parents[2]/'deployment/phase1-corpus.json').read_bytes())
            sources = {s['id']:s for s in base['sources'] if s['active']}
            for item in base['chunks']:
                source=sources.get(item['source_id'])
                if not source:
                    continue
                key='unverified-base-'+item['id']
                scope,topic=source['jurisdiction'],source['topic']
                self.records[key]=Evidence(id=key,title=source['title'],locator=item['locator'],
                    text=item['text'],jurisdiction=scope,version='unverified-base',url=source['url'],
                    checked_on='unverified',review_status='unverified')
                self.domains.setdefault(scope,set()).add(topic)
                self.db.execute('insert into docs values (?,?,?,?,?)',(key,scope,topic,item['locator'],item['text']))
            self.db.commit()
        print(WARNING,len(self.records),'experimental passages',flush=True)

    @staticmethod
    def registry_rows(repo,expected):
        with repo.pool.connection() as conn:
            if conn.execute("show transaction_read_only").fetchone()['transaction_read_only'] != 'on':
                raise ValueError('Read-only session required')
            return conn.execute("""select v.id,v.snapshot_id,v.original_text,v.text_sha256,
                p.locator,k.body_sha256,k.official_url,k.document_id
                from ipshakti.knowledge_versions v
                join ipshakti.knowledge_provisions p on p.id=v.provision_id
                join ipshakti.knowledge_snapshots k on k.id=v.snapshot_id
                where v.id=any(%s) and v.state in ('extracted','technical_checked')
                and k.state='technical_checked' and v.chunk_id is null and v.legacy_release is null
                and not v.dates_verified and not v.table_based""", (list(expected),)).fetchall()

    def build(self,rows,expected):
        self.db = sqlite3.connect(':memory:', check_same_thread=False)
        self.lock = Lock()
        self.db.execute("""create virtual table docs using fts5(
            key unindexed, scope unindexed, topic unindexed, locator, body, tokenize='porter unicode61')""")
        self.records = {}
        self.domains = {}
        for row in rows:
            d,u = expected[row['id']]
            source = d['source']
            if (d['hash'] != row['body_sha256'] or d['snapshot'] != row['snapshot_id']
                    or d['document'] != row['document_id'] or source['url'] != row['official_url']
                    or row['locator'] != u['locator'] or u['sha'] != row['text_sha256']
                    or digest(row['original_text']) != u['sha']):
                raise ValueError('Pinned intake mismatch')
            key = 'unverified-' + row['id']
            scope, topic = source['jurisdiction'], source['topic']
            self.records[key] = Evidence(id=key,title=source['title'],locator=u['locator'],
                text=row['original_text'], jurisdiction=scope, version='unverified-intake',
                url=source['url'],checked_on='unverified',review_status='unverified',
                provenance=dict(snapshot_id=d['snapshot'],version_id=u['id'],dates_verified=False))
            self.domains.setdefault(scope,set()).add(topic)
            self.db.execute('insert into docs values (?,?,?,?,?)',
                            (key,scope,topic,u['locator'],row['original_text']))
        self.db.commit()

    def eligible_topics(self, jurisdiction, as_of):
        serving = set() if self.offline else self.repo.eligible_topics(jurisdiction,as_of)
        return serving if as_of else serving | self.domains.get(jurisdiction,set())

    def search(self, question, vector, jurisdiction, topic, legal_as_of=None):
        serving = [] if self.offline else self.repo.search(question,vector,jurisdiction,topic,legal_as_of)
        if legal_as_of or topic not in self.domains.get(jurisdiction,set()):
            return serving
        with self.lock:
            matches = self.lookup(question,jurisdiction,topic)
        candidates = merge_rankings(serving,matches)
        if self.ranker and len(candidates)>1 and not REFERENCE.fullmatch(question.strip()):
            # Keep the native ranking as an independent lane. The lightweight
            # cross-encoder only sees a prefix and can miss the operative clause.
            candidates = merge_rankings(candidates,self.ranker(question,candidates))
        return candidates[:8]

    def lookup(self, question, scope, topic):
        if REFERENCE.fullmatch(question.strip()):
            # PDF page metadata follows the pinpoint in the archived base corpus.
            rows = self.db.execute("""select key from docs where scope=? and topic=?
                and locator like ? order by key""",(scope,topic,question.strip()+'%'))
            return [self.records[k] for k, in rows if anchor_matches(self.records[k],question.strip())][:8]
        else:
            terms = dict.fromkeys(re.findall(r'[a-z]{3,}',question.lower()))
            value = ' OR '.join('"'+term+'"' for term in list(terms)[:60])
            if not value:
                return []
            where = 'docs match ?'
        rows = self.db.execute(f"""select key from docs where scope=? and topic=? and {where}
              order by rank,key limit ?""",(scope,topic,value,20 if self.ranker else 6))
        return [self.records[key] for key, in rows]

    def evidence_still_eligible(self, ids, legal_as_of=None):
        local = set(ids).intersection(self.records)
        serving = set(ids)-local
        if self.offline:
            return bool(local) and not serving and legal_as_of is None
        if serving and not self.repo.evidence_still_eligible(serving,legal_as_of):
            return False
        if not local:
            return bool(serving)
        if legal_as_of:
            return False
        with self.repo.pool.connection() as conn:
            found = conn.execute("""select v.id from ipshakti.knowledge_versions v
                join ipshakti.knowledge_snapshots k on k.id=v.snapshot_id
                where v.id=any(%s) and k.state='technical_checked'
                and v.state in ('extracted','technical_checked') and v.chunk_id is null
                and not v.table_based and not v.dates_verified""",
                ([self.records[key].provenance['version_id'] for key in local],)).fetchall()
        return len(found)==len(local)

    def close(self):
        self.db.close()
        self.repo.close()
