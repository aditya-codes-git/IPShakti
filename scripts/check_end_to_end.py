"""Live Supabase + BGE-M3 + Groq/Gemini checks on public synthetic questions."""
import json
import sys
import time
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.config import Settings
from backend.embeddings import Embedder
from backend.generation import Generator
from backend.models import ChatRequest, ProductFacts
from backend.repository import Repository
from backend.service import ChatService


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--case', action='append');args=parser.parse_args()
    settings = Settings(); repository = Repository(settings)
    service = ChatService(settings, repository, Embedder(settings), Generator(settings), fallback_generator=Generator(settings, provider='gemini'))
    cases = [
        ('ayush-definition', ChatRequest(question='What does AYUSH mean by an Ayurvedic drug? Explain only the supplied definition.'), {'answered'}),
        ('food-definition', ChatRequest(question='What is the FSSAI definition of Ayurveda Aahara, including its exclusions?'), {'answered'}),
        ('biodiversity-objectives', ChatRequest(question='Why was the Biological Diversity Act enacted? Explain its core objectives.'), {'answered'}),
        ('abs-decision-boundary', ChatRequest(question='Is my herbal product exempt from ABS approval?'), {'abstained'}),
        ('food-licensing-boundary', ChatRequest(question='What FSSAI licence do I need for amla juice?'), {'abstained'}),
        ('traditional-knowledge', ChatRequest(question='What does Section 3(p) say about traditional knowledge and patents?'), {'answered'}),
        ('product-clarification', ChatRequest(question='Can I patent my herbal tonic made from an old Ayurvedic formulation?'), {'clarification'}),
        ('classical-orientation', ChatRequest(question='Explain the patent exclusions relevant to my unchanged Ayurvedic formulation, without deciding whether I qualify for a patent.',
            facts=ProductFacts(intended_use='medicine', formulation_basis='authoritative_unchanged')), {'answered'}),
        ('pct-framework', ChatRequest(question='Does a PCT application give me a worldwide patent?', jurisdiction='International'), {'answered'}),
        ('fees-out-of-scope', ChatRequest(question='What are the latest patent fees?'), {'abstained'}),
        ('jurisdiction-boundary', ChatRequest(question='Explain Indian Section 3(p)', jurisdiction='International'), {'abstained'}),
    ]
    results=[]
    try:
        for name, request, expected in cases:
            if args.case and name not in args.case:continue
            start=time.monotonic(); response=service.chat(request)
            no_leak=all(e.jurisdiction == request.jurisdiction for e in response.evidence)
            passed=response.status in expected and no_leak and (response.status!='answered' or bool(response.claims and response.evidence))
            expected_prefix = {'ayush-definition': 'ayush-', 'food-definition': 'fssai-',
                               'biodiversity-objectives': 'nba-', 'traditional-knowledge': 'patents-',
                               'classical-orientation': 'patents-', 'pct-framework': 'pct-'}.get(name)
            if response.status == 'answered' and expected_prefix:
                passed = passed and all(e.id.startswith(expected_prefix) for e in response.evidence)
            results.append({'name':name,'passed':passed,'seconds':round(time.monotonic()-start,2), 'expected_status':sorted(expected),'response':response.model_dump()})
            print('PASS' if passed else 'FAIL',name,response.status,flush=True)
            if not passed:print('Reason:',response.message,response.limitations,flush=True)
    finally:
        repository.close()
    report={'scope':'Public synthetic development scenarios across five authorities; no independent legal accuracy certification',
            'primary_model':settings.groq_model,'fallback_model':settings.gemini_model,'reported_primary_model_version':service.generator.last_model_version,'embedding_revision':settings.embedding_revision,'corpus_release':settings.corpus_release,
            'passed':sum(r['passed'] for r in results),'total':len(results),'results':results}
    filename='end-to-end-live.json' if not args.case else f'end-to-end-{"-".join(args.case)}.json'
    (ROOT/'planning'/filename).write_text(json.dumps(report,indent=2),encoding='utf-8')
    if not all(r['passed'] for r in results):raise SystemExit(1)


if __name__=='__main__':main()
