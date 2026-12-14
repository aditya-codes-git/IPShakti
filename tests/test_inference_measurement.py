import json
from unittest.mock import Mock
import httpx
import pytest

from backend.config import Settings
from backend.generation import Generator
from backend.telemetry import trace_request,quota_details
from backend.legal_glossary import source_terms
from backend.question_planning import Issue,issue_query
from backend.languages import LanguageSupport,NormalizedQuestion
from scripts.inference_summary import rows


@pytest.mark.parametrize('kind',['TPM','TPD','RPD','RPM','ITPM','OTPM'])
def test_only_numeric_rate_limit_details_survive(kind):
    raw=f'private org and data ({kind}): Limit 5000, Used 4800.5, Requested 330.'
    response=httpx.Response(429,json={'error':{'message':raw}})
    assert quota_details(response)==dict(limit_kind=kind,limit=5000,used=4800.5,requested=330)
    assert quota_details(httpx.Response(429,text='private html'))=={}


def test_trace_counts_one_wire_response_and_never_doubles_reasoning(tmp_path):
    generator=Generator(Settings(_env_file=None))
    response=httpx.Response(200,json={'usage':dict(prompt_tokens=90, completion_tokens=12,
        completion_tokens_details=dict(reasoning_tokens=8)), 'text':'private response'})
    with trace_request() as trace:
        generator._record(response,{'current_message':'private prompt'},1000,0)
        from backend.telemetry import provider_usage
        provider_usage('groq','generation',response.json()['usage'])
    assert 'private' not in json.dumps(trace.providers)
    path=tmp_path/'run.jsonl'
    path.write_text(json.dumps(dict(providers=trace.providers,case='a',status='answered',seconds=1)))
    record,=rows(path)
    assert record[5:12]==[1,'',0,90,12,8,0]
    assert generator.settings.groq_model in record[-1]


def test_glossary_normalization_keeps_formal_name_and_negation(monkeypatch):
    text='आयुर्वेद आहाराच्या विक्रीस परवानगी नाही का?'
    assert 'Ayurveda Aahara' in source_terms(text)
    assert not source_terms('उत्पादनाची किंमत किती आहे?')
    lang=LanguageSupport(Settings(_env_file=None))
    monkeypatch.setattr(lang,'providers',lambda:[Mock(),Mock()])
    def translation(question):
        return NormalizedQuestion(english_question=question,language='mr',response_language='mr').model_dump()
    responses=iter([translation('Are herbal foods not allowed for sale?'),
                    translation('Is Ayurveda Aahara not allowed for sale?')])
    monkeypatch.setattr('backend.languages.read_object',lambda *a:next(responses))
    assert lang.normalize(text,'auto')==('Is Ayurveda Aahara not allowed for sale?','mr','mr')


def test_retrieval_does_not_repeat_whole_user_query():
    question='What documents should our association submit?'
    issue=Issue('gi','Geographical indications','gi',question)
    query=issue_query(issue,question)
    assert query.count(question)==1 and issue.title in query
    assert issue_query(Issue('gi','GI','gi',question,anchors=('Rule 23',),requested=True),question)=='Rule 23'


def test_remedy_cannot_establish_individual_protection():
    from backend.verification import unsupported_entitlement
    remedy='infringement occurs if a person performs an exclusive right without authority.'
    assert unsupported_entitlement('our diagram is protected by copyright',remedy)
    assert not unsupported_entitlement('infringement requires unauthorized use',remedy)


def test_multi_asset_plan_keeps_each_scope_and_avoids_global_search_hint():
    from backend.dialogue import TurnIntent
    intent=TurnIntent(search='Compare these rights',scope='comparison',objective='prior_art',
                      action='research',domains=['design','patent'],reference='none',
                      language='en',fact_updates=[],clarification='')
    decision=intent.decision('Compare rights over a tool and its appearance')
    assert decision.domains==['design','patent'] and decision.objective=='rights'


def test_usage_malformed_never_leaks():
    generator=Generator(Settings(_env_file=None))
    response=httpx.Response(200,json={'usage':dict(prompt_tokens='private',completion_tokens=True,
        completion_tokens_details={'reasoning_tokens':'private'})})
    with trace_request() as trace:
        generator._record(response,{'claims':[]},900,0)
    assert 'private' not in json.dumps(trace.providers)
    assert trace.providers[0]['phase']=='audit'


def test_sibling_actions_and_negative_preconditions_do_not_transfer():
    from backend.verification import conflicting_branches
    text='(a) if the applicant is a seller, advertising and selling; (b) if the applicant is a buyer, importing.'
    assert conflicting_branches('the buyer can start selling.',text)
    assert not conflicting_branches('the buyer can start importing.',text)
    assert conflicting_branches('if it is renewed or pending','where it has not been renewed')
    assert not conflicting_branches('if it has not been renewed','where it has not been renewed')


def test_repair_budget_uses_observed_prompt_and_recovers(monkeypatch):
    from backend.generation_recovery import Budget,current_budget
    gen=Generator(Settings(_env_file=None))
    budget=Budget(200)
    token=current_budget.set(budget)
    clock=[10.]
    monkeypatch.setattr('backend.generation.time.monotonic',lambda:clock[0])
    try:
        response=httpx.Response(200,json={'usage':{'prompt_tokens':4000}},headers={
            'x-ratelimit-remaining-tokens':'2000','x-ratelimit-limit-tokens':'6000'})
        gen._record(response,{'evidence':[]},1000,9.)
        assert not budget.fits_repeat('groq')
        assert budget.fits_repeat('nvidia')
        clock[0]+=21
        assert budget.fits_repeat('groq')
    finally:
        current_budget.reset(token)


def test_named_treaty_rules_route_to_their_own_regulations():
    from backend.question_planning import plan_issues
    issues,deferred=plan_issues('Explain PCT Rule 34',['pct'])
    assert not deferred and issues[0].anchors==('Rule 34',)
    assert issues[0].topic=='pct' and issues[0].requested


def test_negative_grounds_do_not_prove_eligibility():
    from backend.verification import unsupported_entitlement
    quote='grounds for refusal. applications without sufficient detail shall not be registered.'
    assert unsupported_entitlement('a detailed application can be registered.',quote)
    assert not unsupported_entitlement('lack of detail is a ground for refusal.',quote)


def test_retained_reference_is_user_owned_and_unambiguous():
    from backend.dialogue import retained_provision
    ref={'question':'Explain Article 7 of the Nagoya Protocol.'}
    assert retained_provision('What does that mean?',ref,'Article 7 obligations',['nagoya'])
    assert not retained_provision('What does that mean?',ref,'Article 8 obligations',['nagoya'])
    assert not retained_provision('What does that mean?',ref,'Article 7 obligations',['pct'])
    assert not retained_provision('What does that mean?',{'question':'Explain the Nagoya Protocol.'},
                                  'Article 7 obligations',['nagoya'])
    assert not retained_provision('What about Article 10?',ref,'Article 7 obligations',['nagoya'])


def test_translation_transport_failure_reuses_draft_but_never_overrules_rejection():
    from backend.languages import audit_translation
    from backend.generation_recovery import ProviderRefusal
    first,second=Mock(),Mock()
    pairs=[dict(original='Example',translated='उदाहरण')]
    first.check_support.side_effect=httpx.ReadTimeout('timeout')
    second.check_support.return_value=True
    assert audit_translation([first,second],[],[],'mr',pairs,{})
    assert second.check_support.call_args.kwargs['translation_pairs'] is pairs
    second.reset_mock()
    first.check_support.side_effect=None
    first.check_support.return_value=False
    assert not audit_translation([first,second],[],[],'mr',pairs,{})
    first.check_support.side_effect=ProviderRefusal()
    with pytest.raises(ProviderRefusal):
        audit_translation([first,second],[],[],'mr',pairs,{})
    second.check_support.assert_not_called()


def test_embedded_enumeration_remains_one_verbatim_quote():
    from backend.quote_spans import source_spans
    sentence='The following forms of evidence may be considered: (a) letters; (b) receipts; and (c) invoices.'
    text=sentence+' '+('Other records may require additional checks. '*55)
    spans=source_spans(text)
    assert any(sentence in s for s in spans)
    assert all(s in text and len(s)<=1400 for s in spans)


def test_cross_reference_must_be_attached_to_selected_clause():
    from backend.models import GeneratedAnswer, Evidence
    from backend.verification import verify
    quote='Applicants may deliver the notice by hand.'
    source=Evidence(id='a',title='Example',locator='Rule 7',text=quote+' Section 14 covers amendments.',
                    url='https://example.org',jurisdiction='India',version='1',checked_on='2026-01-01')
    def check(reference):
        answer=GeneratedAnswer(claims=[dict(text=reference+' permits delivery by hand.',
                               supporting_quote=quote,evidence_ids=['a'])])
        return verify(answer,[source])
    assert check('Rule 7')[0]
    assert not check('Section 14')[0]


def test_dependent_turn_can_recover_user_anchor_without_generated_locator():
    from backend.dialogue import confirmed_subject
    ref={'question':'Explain PCT Article 12.', 'answer':{'status':'answered',
        'evidence':[{'locator':'Article 12 · PDF pages 8–9'}]}}
    assert confirmed_subject('How does that work?',ref,['pct'])=='Article 12'
    assert confirmed_subject('What about Article 9?',ref,['pct']) is None
    assert confirmed_subject('How does that work?',ref,['trips']) is None
    ref['answer']['evidence'].append({'locator':'Article 2'})
    assert confirmed_subject('How does that work?',ref,['pct']) is None
