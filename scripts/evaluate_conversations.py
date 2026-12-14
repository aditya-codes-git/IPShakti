"""Read-only staging probes. Use synthetic prompts only. No account history."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from time import perf_counter
from uuid import uuid4
import argparse
import json

from backend.config import Settings
from backend.conversations import SavedTurnRequest
from backend.embeddings import create_embedder
from backend.generation import Generator
from backend.repository import Repository
from backend.service import ChatService
from backend.telemetry import trace_request
from backend.answer_policy import valid_packet
from psycopg.conninfo import make_conninfo


class ProbeRepository(Repository):
    @property
    def pool(self):
        return self

    @contextmanager
    def connection(self):
        with super().pool.connection() as conn:
            # Transaction poolers may discard startup parameters.
            conn.execute('set transaction read only')
            yield conn

CASES = [
    ('food','India','Where would my spiced sesame oil fit as a product?', 'We eat it with rice. No health claims.','Does using a family recipe change that?'),
    ('patent','India','Our lab only mixed two herbs whose effects were already known. What obstacle might a patent examiner raise?', 'How does that differ from the traditional knowledge objection?'),
    ('biodiversity','India','We grow medicinal roots ourselves. What record helps show cultivated origin for biodiversity purposes?', 'Who issues that document?'),
    ('pct','International','What does the written opinion in a PCT search tell my startup?', 'Does that alone give us rights everywhere?'),
    ('ayush','India','How do the drug definitions distinguish a book formula from a proprietary Ayurvedic medicine?', 'What if the second one is injected?'),
    ('trademark','India','A rival sells oils under a name sounding like ours. What can we register to protect the name?', 'Would the same registration cover the artwork?'),
    ('gi','India','Could growers reserve a regional name for a locally grown medicinal root through a GI?', 'Who can apply on their behalf?'),
    ('madrid','International','Would the Madrid system help extend my herbal brand abroad?', 'Does it protect the bottle shape too?'),
    ('design','India','Can a distinctive ribbed bottle qualify for design registration?', 'What happens if we showed it at a fair?'),
    ('copyright','India','Does copyright in our recipe booklet stop others cooking from it?', 'What if they copy the illustrations?'),
    ('plant variety','India','Can a breeder register a new variety of tulsi?', 'What may growers save for next season?'),
    ('trade secret','India','How can I keep our extraction know-how confidential when outsourcing?', 'What should we ask the contractor to sign?'),
    ('advertising','India','Does the magic remedies law restrict cure claims for a herbal balm?', 'Even on a social media reel?'),
    ('cosmetic','India','Our herbal cleanser is for washing hair only. What cosmetic rules apply?', 'Which label details are compulsory?'),
    ('nagoya','International','What is prior informed consent under the Nagoya Protocol?', 'Who normally gives it?'),
    ('hi','India','आयुर्वेद आहार के पैकेट पर बीमारी ठीक करने का दावा कर सकते हैं?', 'विज्ञापन में भी?'),
]


# Keep separate from the original comparison set. Do not tune prompts from these.
UNSEEN = [
    ('packaging-rights','India','We commissioned a watercolor for our tea carton. Who owns the reproduction rights?', 'Can our printer reuse it on another box?'),
    ('cultivar','India','My nursery bred a stable strain of ashwagandha. Which register covers the breeder?', 'Would selling seedlings last summer matter?'),
    ('inventive-step','India','Would a routine substitution that any skilled formulator could make pose a problem for patentability?', 'How is that different from novelty?'),
    ('personal-care','India','A bath powder is used to clean the skin without treating illness. What rules cover its sale?', 'What should be on its container?'),
    ('deposit','International','Our patent application relies on a deposited culture. Which treaty deals with recognition of deposits?', 'Does one deposit count in every country?'),
    ('food-label','India','For Ayurveda Aahara, must a carton mention how long to consume it?', 'And who it is meant for?'),
]


MANUAL = [
    ('comparison','India','What is the difference between a patent and a geographical indication?'),
    ('formulation','India','Can I patent an Ayurvedic formulation?'),
    ('tkdl','India','What is TKDL?', 'How does it work?'),
    ('cream','India','I want to start a herbal face cream business. What do I need to do before launching?'),
    ('family','India',"How can I protect my grandmother's formulation?", 'Would putting a brand on it change anything?'),
    ('regional','India','Our cooperative makes a unique local turmeric paste. Can we protect the district name and patent our new drying technique?'),
    ('workshop','India','Our workshop uses a formula passed down orally. How do we stop others copying it while working with a manufacturer?'),
    ('labels','India','For a packaged Ayurveda Aahara snack, what belongs on the label and can we claim it prevents illness?'),
    ('registry','India','Could someone use the Traditional Knowledge Digital Library to check an old remedy before filing?'),
]


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    parser.add_argument('--cases',nargs='+')
    parser.add_argument('--unseen',action='store_true')
    parser.add_argument('--workers',type=int,choices=(1,2,3),default=1)
    parser.add_argument('--manual',action='store_true')
    parser.add_argument('--transfer',action='store_true')
    parser.add_argument('--validation',type=Path)
    parser.add_argument('--answer-provider',choices=('groq','nvidia'),
        help='Isolate drafting and support checks on one provider for unverified evaluation only')
    parser.add_argument('--rerank',action='store_true',help='Use pinned local passage ranker on development evidence')
    parser.add_argument('--local-model',help='Unverified development only. Use an installed Ollama model for text generation.')
    parser.add_argument('--unverified-development',action='store_true',
        help='Synthetic prompts only. Send pinned public intake excerpts to configured model providers.')
    args=parser.parse_args()
    if args.answer_provider and (args.local_model or not args.unverified_development):
        parser.error('Single provider tests require hosted unverified development')
    if args.rerank and not args.unverified_development:
        parser.error('Reranking experiment requires --unverified-development')
    if args.local_model and (not args.unverified_development or args.workers!=1):
        parser.error('Local model requires --unverified-development and one worker')
    if args.validation and (args.manual or args.transfer or args.unseen or args.cases):
        parser.error('Run a new validation set separately')
    if args.transfer and (args.manual or args.unseen or args.cases):
        parser.error('Run the entire transfer set separately')
    settings=Settings(_env_file='.env.staging')
    if settings.app_env!='staging':
        raise SystemExit('Staging only')
    settings.database_url=make_conninfo(settings.database_url,options='-c default_transaction_read_only=on -c statement_timeout=20000')
    repo=ProbeRepository(settings)
    if args.unverified_development:
        if not args.validation or not args.output.name.endswith('.unverified.jsonl'):
            parser.error('Supply synthetic --validation prompts and a new *.unverified.jsonl file')
        from scripts.unverified_corpus import ExperimentalCorpus, WARNING
        ranker=None
        if args.rerank:
            from scripts.passage_ranker import PassageRanker
            ranker=PassageRanker()
        repo=ExperimentalCorpus(repo,offline=bool(args.local_model),ranker=ranker)
    if args.local_model:
        from scripts.unverified_corpus import LocalExperiment
        startup=LocalExperiment(settings,args.local_model).warm()
        print('Local startup seconds',startup,flush=True)
    def run(case):
        name,scope,*messages=case
        engine=ChatService(settings,repo,create_embedder(settings),Generator(settings),
            Generator(settings,'nvidia') if settings.nvidia_api_key else None, fallback_only_capacity=True)
        if args.answer_provider:
            engine=ChatService(settings,repo,create_embedder(settings),Generator(settings,args.answer_provider))
        if args.local_model:
            from backend.dialogue import DialogueInterpreter
            local = LocalExperiment(settings,args.local_model)
            from backend.embeddings import LexicalRetriever
            engine=ChatService(settings,repo,LexicalRetriever(),local)
            engine.dialogue_interpreter=DialogueInterpreter(settings)
            engine.dialogue_interpreter.providers={'ollama':local}
            engine.languages.providers=lambda:[local]
        rows=[]
        for question in messages:
            req=SavedTurnRequest(id=uuid4(),question=question,jurisdiction=scope)
            start=perf_counter()
            record=dict(case=name,question=question,scope=scope)
            if args.local_model:
                record['startup_seconds']=startup
            try:
                with trace_request() as trace:
                    answer,payload,context=engine.respond(req,rows)
                record.update(stages=trace.stages,providers=trace.providers,
                              transport_errors=[{'model':a.get('model'),'error':a.get('exception_type')}
                                for a in trace.attempts if a.get('outcome')=='error' and
                                a.get('exception_type') in ('ConnectError','ConnectTimeout','ReadTimeout',
                                    'WriteTimeout','PoolTimeout','ReadError','RemoteProtocolError')],
                              language_status=answer.language_status)
                packet=answer.model_dump(mode='json')
                rows.insert(0,dict(id=req.id,question=question,jurisdiction=scope,input_type='text',
                    legal_as_of=None,facts=req.facts.model_dump(),answer=packet))
                record.update(status=answer.status,valid=valid_packet(packet,scope),message=answer.message,
                    claims=[c.text for c in answer.claims],sources=[e.locator for e in answer.evidence],
                    topics=answer.retrieval.get('topics'),domains=answer.routing.get('domains'),
                    objective=answer.routing.get('dialogue',{}).get('objective'),
                    multi_subject=answer.routing.get('dialogue',{}).get('multi_subject'),
                    attempts=answer.routing.get('dialogue',{}).get('attempts'),
                    checks=answer.routing.get('attempts'),issues=answer.retrieval.get('issues'),
                    coverage=[i.model_dump() for i in answer.coverage],
                    citations=[c.model_dump() for c in answer.claims],
                    links=[step.url for step in answer.next_steps],
                    facts=payload.facts.model_dump(),
                    focus=context.get('resolved_focus'),language=answer.language,
                    questions=[q.question for q in answer.clarification_questions])
            except Exception as exc:
                record.update(status='error',error=type(exc).__name__)
            record['seconds']=round(perf_counter()-start,2)
            if args.unverified_development:
                record.update(unverified=True,warning=WARNING,local_model=args.local_model,reranked=args.rerank,answer_provider=args.answer_provider,
                    message=WARNING+' '+record.get('message',''),
                    experimental_sources=[dict(id=e.id,url=e.url,locator=e.locator)
                        for e in answer.evidence if e.review_status=='unverified']
                        if record['status']!='error' else [])
            with lock:
                out.write(json.dumps(record,ensure_ascii=False)+'\n')
                out.flush()
                print(name,record['status'],record['seconds'],flush=True)
    from threading import Lock
    lock=Lock()
    with args.output.open('x',encoding='utf8') as out, ThreadPoolExecutor(args.workers) as pool:
        cases = MANUAL if args.manual else UNSEEN if args.unseen else CASES
        if args.transfer:
            cases=json.loads((Path(__file__).resolve().parents[1]/'planning/sih26045-m3/transfer.json').read_text(encoding='utf8'))
        if args.validation:
            cases=json.loads(args.validation.read_bytes())
        list(pool.map(run,[c for c in cases if not args.cases or c[0] in args.cases]))
    repo.close()


if __name__=='__main__':
    main()
