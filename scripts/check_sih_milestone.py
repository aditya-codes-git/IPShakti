"""Read-only staging. Synthetic prompts only. Never read history or overwrite existing reports."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from time import monotonic

import psycopg
from psycopg.rows import dict_row

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.config import Settings
from backend.corpus_profiles import PHASE1_RELEASE
from backend.embeddings import create_embedder
from backend.generation import Generator
from backend.models import ChatRequest, PlannedGeneratedAnswer
from backend.repository import Repository
from backend.service import ChatService
from backend.telemetry import trace_request

FIXTURES = ROOT / 'planning/stage3/retrieval-cases.json'
EXTRA = [
    ('paired', 'Explain Ayurveda Aahara Regulation 13 and Regulation 4.', ['Regulation 13','Regulation 4']),
    ('single', 'Explain Ayurveda Aahara Regulation 4.', ['Regulation 4']),
    ('definition', 'What is Ayurveda Aahara?', ['Regulation 2']),
    ('exclusion', 'Explain Section 3(p) of the Patents Act.', ['Section 3(p)']),
    ('switch', 'Explain PCT Article 33.', []),
    ('mixed', 'Explain patent Section 10 and PCT Article 33 in India.', []),
    ('six', 'Explain patent Section 3(p) and Section 3(e) and Section 10 and Section 39 and Section 48 and Section 6.',
     ['Section 3(p)','Section 3(e)','Section 10','Section 39','Section 48','Section 6']),
    ('paraphrase', 'Explain patent exclusions for traditional knowledge.', ['Section 3(p)']),
    ('phyto', 'What is a phytopharmaceutical?', []),
    ('cosmetic', 'What is a cosmetic?', []),
    ('nutraceutical', 'What is a nutraceutical?', []),
]


class StagingRepository(Repository):
    @property
    def pool(self):
        return self

    @contextmanager
    def connection(self):
        with self.db.transaction():
            self.db.execute('set transaction read only')
            assert self.db.execute('show transaction_read_only').fetchone()['transaction_read_only'] == 'on'
            yield self.db


class Lexical:
    def encode(self, queries):
        return [None] * len(queries)


class Recorder:
    def generate(self, question, facts, jurisdiction, evidence, **options):
        self.packet = evidence
        return PlannedGeneratedAnswer(abstain=True)


def retrieve(settings, repository, mode):
    generator = Recorder()
    engine = ChatService(settings, repository, create_embedder(settings) if mode == 'hybrid' else Lexical(), generator)
    cases = json.loads(FIXTURES.read_text(encoding='utf8'))['cases']
    cases += [dict(id=k, question=q, required=gold, jurisdiction='India') for k,q,gold in EXTRA]
    for case in cases:
        generator.packet = []
        start = monotonic()
        answer = engine.chat(ChatRequest(question=case['question'], jurisdiction=case['jurisdiction']))
        found = [e.locator.split(' ·')[0] for e in generator.packet]
        missing = [a for a in case['required'] if a not in found]
        deferred = [a for a in missing if any(a in c.note for c in answer.coverage if c.id == 'additional_issues')]
        valid = (answer.status == 'abstained' and not set(missing).difference(deferred)
                 and all(e.jurisdiction == case['jurisdiction'] for e in generator.packet))
        if case['id'] in ('switch','mixed'):
            valid &= not found and 'International' in answer.message and answer.retrieval.get('mode') == 'not_run'
        elif not case['required']:
            valid &= not found and any(c.status == 'coverage_gap' for c in answer.coverage)
        else:
            valid &= answer.retrieval.get('mode') == ('cloudflare_hybrid' if mode == 'hybrid' else 'text_only')
        yield dict(case=case['id'], requested=mode, actual=answer.retrieval.get('mode'), seconds=round(monotonic()-start,3),
                   selected=found, missing=missing, deferred=deferred, passed=valid)


def live(settings, repository):
    engine = ChatService(settings, repository, create_embedder(settings), Generator(settings), Generator(settings,'nvidia'), True)
    for name, question in [('gi','What is a geographical indication?'), ('switch',EXTRA[4][1]), ('mixed',EXTRA[5][1]),
                           ('phyto',EXTRA[8][1]), ('paired',EXTRA[0][1]), ('definition',EXTRA[2][1])]:
        start = monotonic()
        with trace_request() as trace:
            answer = engine.respond(ChatRequest(question=question), [])[0]
        locators = [e.locator.split(' ·')[0] for e in answer.evidence]
        if name in ('paired','definition'):
            valid = (answer.status == 'answered' and bool(answer.claims)
                     and all(e.jurisdiction == 'India' for e in answer.evidence))
            if name == 'paired':
                valid &= {'Regulation 4','Regulation 13'} <= set(locators)
        else:
            valid = answer.status == 'abstained' and not answer.claims and not locators
        yield dict(case=name, status=answer.status, seconds=round(monotonic()-start,3), locators=locators,
                   claims=len(answer.claims), attempts=trace.attempts, usage=trace.providers, passed=valid)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['lexical','hybrid','live'])
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    settings = Settings(_env_file=ROOT/'.env.staging')
    if not (settings.app_env == 'staging' and settings.corpus_release == PHASE1_RELEASE
            and settings.retrieval_policy == 'issues_v1' and settings.knowledge_enabled
            and settings.knowledge_extra_release == 'knowledge-aahara-2025-v1'):
        raise SystemExit('Expected the isolated audit staging profile.')
    repo = StagingRepository(settings)
    report = dict(utc=datetime.now(timezone.utc).isoformat(), mode=args.mode, runs=[],
                  revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
                  fixture=sha256(FIXTURES.read_bytes()).hexdigest(), releases=repo.releases(),
                  settings={k:getattr(settings,k) for k in ('retrieval_policy','embedding_revision','groq_model',
                            'groq_language_model','nvidia_model')})
    with args.output.open('x',encoding='utf8') as file:
        try:
            with psycopg.connect(settings.database_url, connect_timeout=8, row_factory=dict_row) as repo.db:
                report['eligible'] = sum(r['eligible_passages'] for r in repo.source_inventory())
                if report['eligible'] != 436:
                    raise SystemExit('Inventory differs from baseline.')
                for record in (live(settings,repo) if args.mode == 'live' else retrieve(settings,repo,args.mode)):
                    report['runs'].append(record)
                    print(record['case'], record['passed'], flush=True)
        finally:
            json.dump(report,file,indent=2)
            file.write('\n')
    if not all(record['passed'] for record in report['runs']):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
