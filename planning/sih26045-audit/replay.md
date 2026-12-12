# Reproduction notebook

Run from repository root with the existing virtual environment. The snippets are documentation only. Each Python block runs independently except where explicitly marked. Staging settings and provider quota are required for network runs. Use synthetic inputs only. No production requests, user history, writes, index refresh or benchmark overwrite required. Disable conflicting process environment overrides. Skip live repetitions during capacity incidents. Model outputs, database releases and latencies can change. Preserve the first result.

## Local controls

```powershell
$env:IPShakti_TEST_DATABASE='0'
.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider --disable-warnings --tb=line
npm --prefix frontend run test:voice
```

For each Python block use a PowerShell single-quoted here-string piped to .venv/Scripts/python.exe -B -u - with UTF-8 input.

## Route boundary

```python
from backend.dialogue import legal_signal
from backend.classification import route_topics
from backend.models import ProductFacts
for j,qs in [('India','Patents Act|Patents Rules 2024|geographical indication|trade mark|copyright|design registration|trade secret|plant variety protection|Biological Diversity Act|Drugs and Cosmetics Act|Drugs and Magic Remedies Act|Ayurveda Aahar|Ayurveda Aahara|TKDL|trademark|PCT'),('International','TRIPS|Convention on Biological Diversity|Nagoya Protocol|WIPO GRATK Treaty|PCT|Madrid system|Hague system|Budapest Treaty|EU herbal market access|US herbal market access')]:
 for x in qs.split('|'):
  q='Explain the '+x+'.'
  print(x,legal_signal(q),route_topics(q,j,True,facts=ProductFacts()))
```

## Deterministic boundary checks

Only the dialogue model reply is stubbed in the first example. The second isolates structural verification before support review.

```python
from unittest.mock import patch
from backend.config import Settings
from backend.service import ChatService
from backend.models import ChatRequest,Evidence,GeneratedAnswer,GeneratedClaim
from backend.verification import verify
s=Settings(_env_file=None,groq_api_key='stub')
q='What is a geographical indication?'
stub=dict(kind='general',related_turn=None,standalone_question='',response='A geographical indication is a sign used on products.',language='en')
with patch('backend.dialogue.read_object',return_value=stub):
 a=ChatService(s,None,None,None).respond(ChatRequest(question=q),[])[0]
 print(a.status,a.message,a.claims,a.evidence,a.context.get('dialogue_kind'))
quote='The synthetic record contains the word blue.'
rows=[Evidence(id=i,title='fixture',locator='Section '+i,text=t,url='https://example.org',jurisdiction='India',version='fixture',checked_on='2026-12-12') for i,t in [('1',quote),('2','Another unrelated passage.')]]
print(verify(GeneratedAnswer(claims=[GeneratedClaim(text='The synthetic record contains the word green.',evidence_ids=['1','2'],supporting_quote=quote)]),rows))
```

## Retrieval

Runs a short read-only transaction for a consistent diagnostic scope. H includes embedding. L follows H on the same connection. Each line gives seconds, missing candidate locators, missing selected locators and selected prefixes. Cases 15–17 have no gold locators. An empty missing list there conveys nothing. For the lexical counterfactual append the second block before rollback.

```python
from backend.config import Settings
from backend.repository import Repository
from backend.classification import route_topics
from backend.question_planning import *
from backend.models import ProductFacts
s=Settings(_env_file='.env.staging')
assert s.app_env=='staging'
import psycopg,json
from psycopg.rows import dict_row
try: c=psycopg.connect(s.database_url,connect_timeout=6,row_factory=dict_row)
except Exception as e: print(type(e).__name__);exit()
from contextlib import nullcontext
class R(Repository):
 @property
 def pool(self):return self
 def connection(self):return nullcontext(c)
r=R(s)
c.execute('set transaction read only')
assert c.execute('show transaction_read_only').fetchone()['transaction_read_only']=='on'
from backend.embeddings import create_embedder
from backend.classification import needs_product_facts
from backend.question_planning import stated_facts
from pathlib import Path
from time import monotonic
print([(x['title'][:60],x['eligible_passages']) for x in r.source_inventory()])
print(c.execute("select state,dates_verified,count(*) from ipshakti.knowledge_versions group by 1,2").fetchall())
cases=json.loads(Path('planning/stage3/retrieval-cases.json').read_text(encoding='utf8'))['cases']
extra=[
('India','Explain Ayurveda Aahara Regulation 13 and Regulation 4.',['Regulation 13','Regulation 4']),
('India','Explain Ayurveda Aahara Regulation 4.',['Regulation 4']),
('India','What is Ayurveda Aahara?',['Regulation 2']),
('India','Explain Section 3(p) of the Patents Act.',['Section 3(p)']),
('India','Explain PCT Article 33.',['Article 33']),
('India','Explain patent Section 10 and PCT Article 33 in India.',['Section 10','Article 33']),
('India','Explain patent Section 3(p) and Section 3(e) and Section 10 and Section 39 and Section 48 and Section 6.',['Section 3(p)','Section 3(e)','Section 10','Section 39','Section 48','Section 6']),
('India','Explain patent exclusions for traditional knowledge.',['Section 3(p)']),
('India','What is a phytopharmaceutical?',[]),
('India','What is a cosmetic?',[]),
('India','What is a nutraceutical?',[])]
e=create_embedder(s)
for i,(j,q,gold) in enumerate([(a['jurisdiction'],a['question'],a['required']) for a in cases]+extra,1):
 f=stated_facts(q,ProductFacts())[0] if needs_product_facts(q) else ProductFacts()
 t=route_topics(q,j,True,facts=f)
 issues,d=plan_issues(q,t,recipe_catalog=True,facts=f)
 qs=[q+'\nFocus: '+x.focus for x in issues]
 print(i,t,[x.id for x in issues],d)
 if not qs:continue
 start=monotonic()
 try: vs=e.encode(qs)
 except Exception as err:print(type(err).__name__);vs=[]
 for mode,v in [('H',vs),('L',[None]*len(qs))]:
  if not v:continue
  groups=[r.search(y,z,'International' if x.topic=='pct' else j,x.topic) for x,y,z in zip(issues,qs,v)]
  selected,m,_=select_issue_evidence(issues,groups)
  def miss(rows):return [a for a in gold if not any(anchor_matches(b,a) for b in rows)]
  print(mode,round(monotonic()-start,2),miss(sum(groups,[])),miss(selected),[b.locator[:28] for b in selected])
  start=monotonic()
c.rollback()
```

```python
for q in ['What is Ayurveda Aahara?', 'What is Ayurveda Aahara and what category requirements are specified?']:
 issues,_=plan_issues(q,['food'],recipe_catalog=True)
 for query in [q,q+'\nFocus: '+issues[0].focus,q+' Regulation 2 Regulation 3']:
  g=r.search(query,None,'India','food')
  print([b.locator for b in g],[b.locator for b in select_issue_evidence(issues,[g])[0]])
```

## Live service

This block uses the app's generator order and a read-only repository connection per search transaction. It bypasses authentication, HTTP, persistence and conversation interpretation in the first loop. For the other two runs reuse initialization through the app assignment and replace the first loop with the respective loop below. Each run used a fresh process. Stop on sustained throttling.

```python
from backend.config import Settings
from backend.repository import Repository
from backend.classification import route_topics
from backend.question_planning import *
from backend.models import ProductFacts
s=Settings(_env_file='.env.staging')
assert s.app_env=='staging'
import psycopg,json
from psycopg.rows import dict_row
try: c=psycopg.connect(s.database_url,connect_timeout=6,row_factory=dict_row)
except Exception as e: print(type(e).__name__);exit()
from contextlib import nullcontext
class R(Repository):
 @property
 def pool(self):return self
 def connection(self):
  from contextlib import contextmanager
  @contextmanager
  def read():
   with c.transaction():
    c.execute("set transaction read only")
    yield c
  return read()
r=R(s)
c.execute('set transaction read only')
assert c.execute('show transaction_read_only').fetchone()['transaction_read_only']=='on'
c.rollback()
from backend.service import ChatService
from backend.generation import Generator
from backend.embeddings import create_embedder
from backend.models import ChatRequest
from time import monotonic
app=ChatService(s,r,create_embedder(s),Generator(s),Generator(s,'nvidia'),True)
for q in ['What is Ayurveda Aahara?','Explain Ayurveda Aahara Regulation 13 and Regulation 4.','Explain PCT Article 33.','Explain patent Section 10 and PCT Article 33 in India.','What is a phytopharmaceutical?','What is a cosmetic?','What is a nutraceutical?','What is a geographical indication?','Explain Section 3(p) of the Patents Act.','What dose should a patient take?','What is Ayurveda Aahara?','What is Ayurveda Aahara?']:
 start=monotonic()
 a=app.chat(ChatRequest(question=q))
 print(q,a.status,round(monotonic()-start,2),a.evidence_status,a.routing.get('used_provider'),a.routing.get('answer_completeness'),[(b.jurisdiction,b.locator[:20]) for b in a.evidence],len(a.claims),[b.text[:125] for b in a.claims],a.message[:80],a.routing.get('attempts') if not a.claims else '')
```

### Conversation entry

```python
for q in ['Explain Ayurveda Aahara Regulation 13 and Regulation 4.','What is a phytopharmaceutical?','What is a geographical indication?','Explain PCT Article 33.','How should I classify my Ayurvedic product?','What is Ayurveda Aahara?']:
 start=monotonic()
 a=app.respond(ChatRequest(question=q),[])[0]
 print(q,a.status,round(monotonic()-start,2),a.routing.get('answer_completeness'),[(b.jurisdiction,b.locator[:20]) for b in a.evidence],len(a.claims),[(i.id,i.status) for i in a.coverage],a.message[:65],len(a.clarification_questions))
```

### Follow-up sample of fresh first turns

```python
for q in ['What is a geographical indication?','What is a trade secret?','What is the Madrid system?','What is the capital of France?', 'आयुर्वेद आहार क्या है?', 'आयुर्वेद आहार म्हणजे काय?', 'Ayurveda Aahara kya hai?']:
 start=monotonic()
 a=app.respond(ChatRequest(question=q,jurisdiction='International' if 'Madrid' in q else 'India'),[])[0]
 print(ascii(q),a.status,round(monotonic()-start,2),a.language,a.language_status,a.retrieval.get('mode'),a.routing.get('question_intent'),len(a.claims),ascii(a.message[:75]),[b.locator[:20] for b in a.evidence])
```
