"""Public-source-only evaluation of local conversation memory and answer relevance.

Runs real providers with synthetic owned turns held only in process memory. No
conversation, account, source or application deployment is created or modified.
No database is opened. Only public FSSAI passages in the committed deployment
corpus and synthetic questions can enter provider requests. Retrieval is a local
lexical fixture, not a benchmark of the deployed hybrid index.
"""
import json
from pathlib import Path
import re
import sys
from time import perf_counter
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.config import Settings
from backend.conversations import SavedTurnRequest
from backend.generation import Generator
from backend.models import ProductFacts, Evidence
from backend.service import ChatService
from backend.telemetry import trace_request


class PublicSources:
    def __init__(self):
        from urllib.parse import urlparse
        corpus=json.loads((ROOT/'deployment/phase1-corpus.json').read_text(encoding='utf-8'))
        sources={item['id']:item for item in corpus['sources'] if item['topic'] in ('food','ayush')
            and ((urlparse(item['url']).hostname or '').endswith('.fssai.gov.in')
                 or urlparse(item['url']).hostname=='ayush.gov.in')}
        self.passages=[]
        self.topics={}
        for chunk in corpus['chunks']:
            source=sources.get(chunk['source_id'])
            if source:
                self.topics[chunk['id']]=source['topic']
                self.passages.append(Evidence(id=chunk['id'],title=source['title'],locator=chunk['locator'],
                    text=chunk['text'],url=source['url'],jurisdiction='India',version=source['version'],
                    checked_on=source['checked_on']))
        if not self.passages:
            raise RuntimeError('No public FSSAI fixture passages found.')

    def search(self, question, vector, jurisdiction, topic, **options):
        if jurisdiction!='India' or topic not in ('food','ayush'):
            return []
        terms=set(re.findall(r'[a-z]{3,}',question.lower()))
        def score(item):
            text=item.locator+' '+item.text
            tokens=set(re.findall(r'[a-z]{3,}',text.lower()))
            anchors=re.findall(r'Regulation\s+\d+',question,re.I)
            return len(terms.intersection(tokens))+20*sum(item.locator.lower().startswith(anchor.lower()+' ') or item.locator.lower()==anchor.lower() for anchor in anchors)
        return sorted([item for item in self.passages if self.topics[item.id]==topic],key=score,reverse=True)[:6]

    def close(self):
        pass


class TextOnlyQueries:
    def encode(self, texts):
        return [None for _ in texts]


def main():
    settings = Settings(_env_file=ROOT / '.env.staging')
    settings=settings.model_copy(update={'database_url':'public-corpus-only-no-database',
        'embedding_backend':'lexical','embedding_revision':'public-text-fixture','knowledge_enabled':False})
    repository = PublicSources()
    pipeline = ChatService(settings, repository, TextOnlyQueries(), Generator(settings, 'groq'),
        Generator(settings, 'nvidia'), fallback_only_capacity=True)
    destination = ROOT / 'planning/chat-memory'
    destination.mkdir(exist_ok=True)
    results = []
    only_hinglish = '--only-hinglish' in sys.argv
    reported_chain = '--reported-chain' in sys.argv
    numbered = '--numbered' in sys.argv
    if only_hinglish:
        previous=json.loads((destination/'live-results.json').read_text(encoding='utf-8'))
        if previous.get('environment')!='local code, committed public FSSAI corpus and real providers':
            raise SystemExit('Only this public-source evaluation can be resumed.')
        results=[item for item in previous['results'] if item['case']!='hinglish_followup']

    def run(name, request, rows):
        started = perf_counter()
        with trace_request() as trace:
            answer, payload, snapshot = pipeline.respond(request, rows)
        text = ' '.join(claim.text for claim in answer.claims)
        result = {'case':name, 'question':request.question, 'status':answer.status,
            'checks':{'no_repeated_question':answer.status!='clarification',
                'checked_answer_present':answer.status=='answered' and bool(answer.claims),
                'no_unrelated_medicine_definition':not any(re.search(
                    r'^\s*["“]?(?:patent\s+or\s+proprietary\s+(?:Ayurvedic\s+)?medicine|an?\s+Ayurvedic.{0,25}drug)\b.{0,15}(?:means|is defined)',
                    claim.text,re.I) for claim in answer.claims),
                'fresh_retrieval':answer.retrieval.get('mode')=='text_only'},
            'resolved_question':payload.question, 'facts':payload.facts.model_dump(),
            'answer':answer.model_dump(mode='json'), 'provider_usage':trace.providers,
            'seconds':round(perf_counter()-started,2)}
        if name.startswith('gulkand'):
            result['checks']['retained_food_intent']=payload.facts.intended_use=='food'
            result['checks']['retained_no_claims']=payload.facts.therapeutic_claims=='no'
            result['checks']['uncertainty_preserved']=payload.facts.formulation_basis=='unknown'
            result['checks']['gulkand_context_retained']='Gulkand' in payload.question
        if name=='hinglish_followup':
            result['checks']['requested_script_retained']=answer.language=='hi-Latn'
        if reported_chain and name in ('comparison','simplification'):
            result['checks']['both_frameworks_retrieved']=set(answer.retrieval.get('topics',[]))=={'food','ayush'}
            result['checks']['both_frameworks_explained']=bool(re.search(r'food',text,re.I) and re.search(r'diagnos|treat|mitigat|prevent',text,re.I))
        result['passed']=all(result['checks'].values())
        results.append(result)
        report={'environment':'local code, committed public FSSAI corpus and real providers',
            'writes':'none; no database connection; synthetic turns exist only in process memory',
            'scope':'Engineering and answer-relevance checks, not independent legal review.',
            'results':results,'passed':sum(item['passed'] for item in results),'total':len(results)}
        (destination/('numbered-chain.json' if numbered else 'reported-chain.json' if reported_chain else 'live-results.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(json.dumps({key:result[key] for key in ('case','status','passed','checks','seconds')}),flush=True)
        return {'id':request.id,'question':request.question,'facts':request.facts.model_dump(),
            'jurisdiction':request.jurisdiction,'legal_as_of':request.legal_as_of,'input_type':'text',
            'answer':answer.model_dump(mode='json')}

    try:
        if reported_chain:
            rows=[]
            for index,(name,question) in enumerate([('definition','What is Ayurveda Aahara?'),
                    ('significance','What is the significance of it?'),
                    ('comparison','How is it different from Ayurvedic medicine?'),
                    ('simplification','Explain that in simple words.')],1):
                if numbered:
                    question=f'{index}. “{question}”'
                rows.insert(0,run(name,SavedTurnRequest(id=uuid4(),question=question,language='en'),rows))
            if not all(result['passed'] for result in results):
                raise SystemExit(1)
            return
        if only_hinglish:
            context=[]
            for name in ('significance','definition'):
                item=next(result for result in results if result['case']==name)
                context.append({'id':uuid4(),'question':item['question'],'facts':item['facts'],
                    'jurisdiction':'India','legal_as_of':None,'input_type':'text','answer':item['answer']})
            run('hinglish_followup',SavedTurnRequest(id=uuid4(),question='Iska matlab simple words mein samjhao.',language='hi-Latn'),context)
            if not all(result['passed'] for result in results):
                raise SystemExit(1)
            return
        definition = run('definition',SavedTurnRequest(id=uuid4(),question='What is Ayurveda Aahara?',language='en'),[])
        significance=run('significance',SavedTurnRequest(id=uuid4(),question='what is the significance of it?',language='en'),[definition])
        run('hinglish_followup',SavedTurnRequest(id=uuid4(),question='Iska matlab simple words mein samjhao.',language='hi-Latn'),[significance,definition])
        parent={'id':uuid4(),'question':'I make Gulkand from rose petals and sugar and want to sell it as food. What should I check before calling it Ayurveda Aahara?',
            'jurisdiction':'India','legal_as_of':None,'input_type':'text','facts':ProductFacts().model_dump(),
            'answer':{'status':'clarification','language':'en','facts_used':ProductFacts().model_dump(),
                'clarification_questions':[
                    {'id':'use','question':'What will people use your Gulkand for?','options':['Food','Medicine']},
                    {'id':'basis','question':'Is the recipe based on an Ayurvedic book?','options':['Book recipe','New recipe']},
                    {'id':'claims','question':'Will you make health or therapeutic claims?','options':['Yes','No']} ]}}
        reply=SavedTurnRequest(id=uuid4(),question='Product details supplied',language='en',clarification_reply={
            'turn_id':parent['id'],'answers':[{'question_id':key,'answer':value} for key,value in [('use','Food'),('basis','Not sure'),('claims','No')]]})
        completed=run('gulkand_details',reply,[parent])
        run('gulkand_followup',SavedTurnRequest(id=uuid4(),question='What should I check before printing the labels?',language='en'),[completed,parent])
    finally:
        repository.close()
    if not all(result['passed'] for result in results):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
