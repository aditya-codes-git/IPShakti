"""Real selected-supplement retrieval and bounded generation checks; no user data."""
import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.config import Settings
from backend.embeddings import CloudflareEmbedder
from backend.repository import Repository
from scripts.release_aahara import RELEASE


def run(settings,answers=False):
    if settings.knowledge_extra_release not in ('',RELEASE):
        raise ValueError('Another supplement is selected; reconcile it before replacing it.')
    settings=settings.model_copy(update={'knowledge_enabled':True,'knowledge_extra_release':RELEASE})
    repository=Repository(settings);embedder=CloudflareEmbedder(settings)
    checks=[]
    questions=[('Is Gulkand rose petal jam listed as Category A Ayurveda Aahara?', 'Recipe 05.1'),
        ('Is Lajadi Kashaya parched rice tea in the Ayurveda Aahara list?', 'Recipe 12.1'),
        ('What does the order say about Category A products not mentioned in the list?', 'Order paragraph 3'),
        ('What is Nimbukaphala Panaka lemonade in the Ayurveda Aahara recipe list?', 'Recipe 22.3')]
    try:
        vectors=embedder.encode([q for q,_ in questions])
        for (question,expected),vector in zip(questions,vectors,strict=True):
            hybrid=repository.search(question,vector,'India','food')
            lexical=repository.search_lexical(question,'India','food')
            checks.append({'question':question,'expected':expected,'dimensions':len(vector),
                'hybrid_top6':[e.locator for e in hybrid],'keyword_top6':[e.locator for e in lexical],
                'hybrid_passed':any(e.locator.startswith(expected) for e in hybrid),
                'keyword_passed':any(e.locator.startswith(expected) for e in lexical)})
        inventory=repository.source_inventory()
        supplemental=sum(r['eligible_passages'] for r in inventory if r['id'].startswith('knowledge-'))
        report={'environment':settings.app_env,'release':RELEASE,'retrieval_checks':checks,
                'supplemental_passages':supplemental,'eligible_passages':repository.count()}
        if supplemental!=94 or not all(c['hybrid_passed'] and c['keyword_passed'] for c in checks):
            report['passed']=False
        else:report['passed']=True
        if answers:
            from backend.generation import Generator
            from backend.service import ChatService
            from backend.models import ChatRequest
            service=ChatService(settings,repository,embedder,Generator(settings),fallback_generator=Generator(settings,provider='nvidia'))
            results=[]
            for question in [
                'Is Gulkand listed in FSSAI\'s 25 July 2025 Category A Ayurveda Aahara recipe list? What precaution does that entry record about diabetes?',
                'For an Ayurveda Aahara product falling under Category A but not mentioned in the July 2025 list, what does the FSSAI order say the business must do?']:
                answer=service.chat(ChatRequest(question=question))
                expected='Recipe 05.1' if not results else 'Order paragraph 3'
                results.append({'question':question,'status':answer.status,
                    'expected_source_used':any(e.locator.startswith(expected) for e in answer.evidence),
                    'retrieval':answer.retrieval,'claims':[c.model_dump(mode='json') for c in answer.claims],
                    'message':answer.message,'source_locators':[e.locator for e in answer.evidence]})
            report['answers']=results
            report['passed']=report['passed'] and all(r['status']=='answered' and r['expected_source_used'] for r in results)
        return report
    finally:repository.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--production',action='store_true');parser.add_argument('--answers',action='store_true');args=parser.parse_args()
    settings=Settings(_env_file=ROOT/('.env' if args.production else '.env.staging'))
    report=run(settings,args.answers)
    path=ROOT/'planning/aahara-2025'/('production-evaluation.json' if args.production else 'staging-evaluation.json')
    path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'environment':report['environment'],'passed':report['passed'],'checks':report['retrieval_checks'],
        'answers':[(r['status'],r['source_locators']) for r in report.get('answers',[])]}))
    if not report['passed']:raise SystemExit(1)


if __name__=='__main__':main()
