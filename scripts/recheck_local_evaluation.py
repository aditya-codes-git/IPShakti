"""Recheck public development traces against original documents without inference."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from backend.models import GeneratedAnswer
from backend.verification import verify
from scripts.unverified_corpus import ExperimentalCorpus


def main(paths):
    settings = SimpleNamespace(app_env='staging',knowledge_channel='',knowledge_enabled=True)
    corpus = ExperimentalCorpus(SimpleNamespace(settings=settings,close=lambda:None),offline=True)
    try:
        for path in paths:
            accepted = total = 0
            for line in Path(path).read_bytes().splitlines():
                row = json.loads(line)
                if not row.get('unverified'):
                    raise ValueError('Requires an isolated unverified development trace')
                if row['status']!='answered':
                    if row.get('citations'):
                        raise ValueError('Unexpected citations on a non-answer')
                    continue
                refs = {e['id']:e for e in row['experimental_sources']}
                for claim in row['citations']:
                    total += 1
                    evidence = []
                    for key in claim['evidence_ids']:
                        if key in refs:
                            item = corpus.records[key]
                            if refs[key]['url']!=item.url or refs[key]['locator']!=item.locator:
                                raise ValueError('Experimental source changed')
                        elif not row.get('local_model') and not key.startswith('unverified-'):
                            # Hosted staging retains the actual base chunk ID.
                            # Only archived base text can be replayed offline.
                            item = corpus.records['unverified-base-'+key].model_copy(update={'id':key})
                        else:
                            raise ValueError('Missing unverified source metadata')
                        evidence.append(item)
                    if not evidence or any(s.jurisdiction!=row['scope'] or
                            s.locator not in row['sources'] or claim['supporting_quote'] not in s.text for s in evidence):
                        raise ValueError(f"Original passage mismatch for {row['case']}")
                    # Deterministic English checks run before translation in ChatService.
                    if row['language']=='en':
                        _,errors=verify(GeneratedAnswer(claims=[claim],abstain=False,limitations=[]),evidence)
                        if errors:
                            print(row['case'],errors)
                            continue
                    accepted+=1
            print(Path(path).name, total,'exact quotes,',accepted,'passed applicable structural checks')
    finally:
        corpus.close()


if __name__=='__main__':
    main(sys.argv[1:])
