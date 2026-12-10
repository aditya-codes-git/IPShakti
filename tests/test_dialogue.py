"""Semantic conversation routing; all provider calls are fake except explicit live scripts."""
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4
import json
import pytest
from backend.config import Settings
from backend.models import ChatRequest, ChatResponse, Classification, ProductFacts
from backend.dialogue import DialogueDecision, DialogueInterpreter, compatible_history, respond
from backend.conversations import SavedTurnRequest


def history(question='Does patent or proprietary medicine imply ownership of a patent?'):
    return {'id':uuid4(),'question':question,'jurisdiction':'India','legal_as_of':None,'input_type':'text',
        'facts':ProductFacts().model_dump(),'answer':{'message':'A regulatory term is distinct from patent ownership.',
        'claims':[{'text':'Patent or proprietary is a regulatory term.'}],'evidence':[]}}


def decision(kind='legal',related='h0',question='Define patent or proprietary Ayurvedic medicine under the drug law.',message=''):
    return DialogueDecision(kind=kind,related_turn=related,standalone_question=question,response=message,language='en')


def answer():
    return ChatResponse(status='answered',message='Checked answer.',classification=Classification(category='General',rationale='Explanation'),
        jurisdiction='India',corpus_release='release',request_id='test')


def service(plan,root=None):
    interpreter=Mock();interpreter.decide.return_value=(plan,root,{'provider':'nvidia','attempts':[]})
    return SimpleNamespace(settings=Settings(_env_file=None),dialogue_interpreter=interpreter,chat=Mock(return_value=answer()),repository=Mock())


def envelope(plan):
    return {'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':plan.model_dump_json()}]}}]}


@pytest.mark.parametrize('text',['Then what does that term mean?', 'Could you unpack the distinction you just made?',
    'Explain the second idea in simpler words.', 'What does “that” refer to here?'])
def test_unlisted_paraphrases_use_semantic_reference_and_fresh_legal_pipeline(text):
    root=history();pipeline=service(decision(),root)
    request=SavedTurnRequest(id=uuid4(),question=text)
    result,payload,snapshot=respond(pipeline,request,[root])
    assert result.status=='answered' and snapshot['intent']=='followup'
    assert snapshot['root_turn_id']==str(root['id'])
    assert 'Define patent or proprietary' in payload.question and text in payload.question
    assert pipeline.chat.call_count==1
    assert 'regulatory term is distinct' not in payload.question  # Assistant answer is not RAG authority.


def test_verification_question_does_not_try_to_generate_a_new_legal_rule():
    root=history();pipeline=service(decision('verification'),root)
    result,_,_=respond(pipeline,SavedTurnRequest(id=uuid4(),question='How can I verify your explanation?'),[root])
    assert 'compare' in result.message and 'do not guarantee' in result.message
    assert result.status=='answered' and result.claims==[]
    pipeline.chat.assert_not_called()


def test_general_conversation_and_dynamic_clarification_do_not_require_product_form():
    for kind,message in [('general','Hello! What would you like to discuss?'),('clarify','Which manufacturer are you referring to?')]:
        pipeline=service(decision(kind,None,'',message))
        result,_,snapshot=respond(pipeline,ChatRequest(question='Hello'),[])
        assert result.classification.category=='Not yet classified'
        if kind=='clarify':
            assert result.status=='clarification' and result.clarification_questions[0].question==message
        else:
            assert result.message==message
        assert snapshot['root_turn_id'] is None
        pipeline.chat.assert_not_called()


def test_interpreter_has_bounded_untrusted_assistant_context_and_exact_reference_keys():
    settings=Settings(_env_file=None,nvidia_api_key='fake',groq_api_key='fake')
    interpreter=DialogueInterpreter(settings)
    primary=Mock();primary._request.return_value=envelope(decision())
    interpreter.providers={'nvidia':primary}
    rows=[history() for _ in range(12)]
    chosen,reference,_=interpreter.decide(ChatRequest(question='Then what does that term mean?'),rows)
    assert reference['id']==rows[0]['id']
    packet=primary._request.call_args.args[1]
    assert len(packet['history'])==6 and 'assistant_context_only' in packet['history'][0]
    assert 'NEVER legal evidence' in primary._request.call_args.args[0]


def test_invalid_foreign_reference_falls_over_once_without_using_it():
    interpreter=DialogueInterpreter(Settings(_env_file=None,nvidia_api_key='fake',groq_api_key='fake'))
    primary=Mock();primary._request.return_value=envelope(decision(related='another-account'))
    backup=Mock();backup._request.return_value=envelope(decision())
    interpreter.providers={'nvidia':primary,'groq':backup}
    root=history()
    _,reference,diagnostic=interpreter.decide(ChatRequest(question='What does that mean?'),[root])
    assert reference['id']==root['id'] and diagnostic['provider']=='groq'
    assert primary._request.call_count==backup._request.call_count==1


def test_legal_answers_cannot_be_published_through_general_mode():
    interpreter=DialogueInterpreter(Settings(_env_file=None,nvidia_api_key='fake'))
    provider=Mock();provider._request.return_value=envelope(decision('general',None,'','Your patent is approved.'))
    interpreter.providers={'nvidia':provider}
    with pytest.raises(ValueError):interpreter.decide(ChatRequest(question='Can I patent this?'),[])


def test_date_jurisdiction_and_label_boundaries_are_applied_before_model_receives_history():
    req=ChatRequest(question='What does that mean?')
    assert compatible_history(req,[{**history(),'jurisdiction':'International'},history()])==[]
    assert compatible_history(req,[{**history(),'input_type':'label'},history()])==[]


def test_failed_planning_does_not_report_a_false_coverage_gap():
    pipeline=service(decision());pipeline.dialogue_interpreter.decide.side_effect=ValueError('Bad plan')
    result,_,_=respond(pipeline,ChatRequest(question='Then what does that term mean?'),[])
    assert result.status=='unavailable' and 'conversation processing' in result.message
    assert 'coverage' not in result.message.lower()
    pipeline.chat.assert_not_called()


def test_explicit_legal_question_is_not_bounced_back_as_a_confirmation_question():
    interpreter=DialogueInterpreter(Settings(_env_file=None,nvidia_api_key='fake'))
    provider=Mock();provider._request.return_value=envelope(decision('clarify',None,'','Are you asking whether a patent is owned?'))
    interpreter.providers={'nvidia':provider}
    request=ChatRequest(question='Does patent or proprietary Ayurvedic medicine mean its maker owns a patent?')
    plan,_,_=interpreter.decide(request,[])
    assert plan.kind=='legal' and plan.standalone_question==request.question and plan.response==''


def test_resolved_subject_is_not_rejected_because_model_mislabels_it_as_clarify():
    interpreter=DialogueInterpreter(Settings(_env_file=None,nvidia_api_key='fake'))
    provider=Mock();provider._request.return_value=envelope(decision('clarify','h0',
        'Define patent or proprietary medicine in the regulatory context.',''))
    interpreter.providers={'nvidia':provider}
    plan,reference,_=interpreter.decide(ChatRequest(question='Then what does that term mean?'),[history()])
    assert plan.kind=='legal' and reference is not None and not plan.response


def test_standalone_http_route_uses_the_same_semantic_dispatcher(monkeypatch):
    from fastapi.testclient import TestClient
    from backend import main
    from backend.service import ChatService
    from backend.auth import require_user,AuthUser
    settings=Settings(_env_file=None,app_env='development')
    monkeypatch.setattr(main,'get_settings',lambda:settings)
    pipeline=ChatService(settings,Mock(),Mock(),Mock())
    pipeline.dialogue_interpreter=Mock()
    pipeline.dialogue_interpreter.decide.return_value=(decision('general',None,'','102'),None,{'provider':'fake'})
    app=main.create_app(pipeline)
    app.dependency_overrides[require_user]=lambda:AuthUser(id=uuid4())
    with TestClient(app) as client:
        response=client.post('/api/chat',json={'question':'What is 17 multiplied by 6?'})
        assert response.status_code==200
        assert response.json()['message']=='102'
        assert response.json()['routing']['dialogue']['kind']=='general'
        assert response.json()['context']['version']=='conversation_v4'
        pipeline.embedder.encode.assert_not_called()


def test_confirmed_label_keeps_dedicated_review_flow_without_reinterpreting_it():
    from backend.models import ConfirmedLabel
    pipeline=service(decision())
    request=ChatRequest(question='Review this label',input_type='label',label=ConfirmedLabel(label_text='For dietary use only.',confirmed=True))
    result,_,_=respond(pipeline,request,[])
    assert result.status=='answered'
    pipeline.dialogue_interpreter.decide.assert_not_called()
    pipeline.chat.assert_called_once_with(request)


def test_history_payload_has_a_total_budget_not_just_a_per_turn_limit():
    interpreter=DialogueInterpreter(Settings(_env_file=None,nvidia_api_key='fake'))
    provider=Mock();provider._request.return_value=envelope(decision())
    interpreter.providers={'nvidia':provider}
    rows=[{**history('x'*2000),'answer':{'message':'m'*1000,'claims':[{'text':'c'*1500} for _ in range(8)]}} for _ in range(6)]
    interpreter.decide(ChatRequest(question='Explain that term.'),rows)
    packet=provider._request.call_args.args[1]
    assert sum(len(json.dumps(item,ensure_ascii=False)) for item in packet['history'])<=6000
    assert len(packet['history'])<6 and packet['history'][-1]['key']=='h0'


def test_resolved_packaging_followup_keeps_food_search_subject_without_reusing_claims():
    from backend.corpus_profiles import PHASE1_RELEASE
    root=history('What labelling restrictions apply to Ayurveda Aahara?')
    pipeline=service(decision(question='What should I check before printing the packet?'),root)
    pipeline.settings=Settings(_env_file=None,corpus_release=PHASE1_RELEASE)
    respond(pipeline,ChatRequest(question='packet print karne se pehle mujhe kya check karna chahiye?'),[root])
    assert pipeline.chat.call_args.kwargs['context_topics']==['food']
    assert 'regulatory term is distinct' not in pipeline.chat.call_args.args[0].question


def test_missing_subject_can_use_source_title_as_search_hint_only():
    from backend.corpus_profiles import PHASE1_RELEASE
    root=history('Before printing the packet, what should I check?')
    root['answer']['evidence']=[{'title':'FSSAI Ayurveda Aahara Regulations, 2022'}]
    pipeline=service(decision(question='Which checks should I do before printing?'),root)
    pipeline.settings=Settings(_env_file=None,corpus_release=PHASE1_RELEASE)
    respond(pipeline,ChatRequest(question='Aur kya check karu?'),[root])
    assert pipeline.chat.call_args.kwargs['context_topics']==['food']


def test_topic_context_does_not_cross_new_subject_safety_or_jurisdiction():
    from backend.classification import route_topics
    assert route_topics('What should I check before printing herbal tea packaging?','India',True)==['food']
    assert route_topics('What should I check before printing the packet?','India',True,['food'])==['food']
    assert route_topics('Explain patent novelty','India',True,['food'])==['patent']
    assert route_topics('What dose should a pregnant patient take?','India',True,['food'])==[]
    assert route_topics('What is the latest current law?','India',True,['food'])==[]
    assert route_topics('What happens next?','International',True,['food'])==[]
    assert route_topics('What happens next?','International',True,['pct'])==['pct']


def test_invalid_conversational_compliance_draft_gets_one_checked_plan_repair():
    interpreter=DialogueInterpreter(Settings(_env_file=None,nvidia_api_key='fake'))
    provider=Mock()
    provider._request.side_effect=[envelope(decision('general','h0','','The label must show dietary warnings.')),
                                  envelope(decision(question='What Ayurveda Aahara labelling checks apply before printing?'))]
    interpreter.providers={'nvidia':provider}
    plan,reference,_=interpreter.decide(ChatRequest(question='Before printing the packet, what should I check?'),[history()])
    assert plan.kind=='legal' and not plan.response and reference
    assert provider._request.call_count==2


@pytest.mark.parametrize('question',[
    'what is ayurveda aahara?', 'What is a patent?', "What's Ayurveda Aahara?",
    'What are intellectual property rights?', 'Explain Ayurveda Aahara.',
    'What does Ayurveda Aahara mean?', 'Define patent or proprietary Ayurvedic medicine.',
])
def test_general_definitions_override_invented_product_questions(question):
    from backend.dialogue import PlannedQuestion
    interpreter=DialogueInterpreter(Settings(_env_file=None,nvidia_api_key='fake'))
    wrong=decision('clarify',None,'','')
    wrong.questions=[PlannedQuestion(id='use',question='Is it food or medicine?',options=['Food','Medicine','Not sure'])]
    provider=Mock();provider._request.return_value=envelope(wrong);interpreter.providers={'nvidia':provider}
    plan,reference,_=interpreter.decide(ChatRequest(question=question),[])
    assert plan.kind=='legal' and plan.questions==[] and plan.response==''
    assert plan.standalone_question==question and reference is None


@pytest.mark.parametrize('question',[
    'What is the regulatory category of my Ayurvedic product?',
    'What is the regulatory category of Gulkand under FSSAI?',
    'Explain whether my formulation qualifies as Ayurveda Aahara.',
    'What is this Ayurvedic product?', 'Explain this Ayurveda Aahara claim.',
])
def test_individual_assessments_still_allow_product_clarification(question):
    from backend.dialogue import PlannedQuestion
    interpreter=DialogueInterpreter(Settings(_env_file=None,nvidia_api_key='fake'))
    wrong=decision('clarify',None,'','')
    wrong.questions=[PlannedQuestion(id='use',question='How will your product be used?',options=['Food','Medicine','Not sure'])]
    provider=Mock();provider._request.return_value=envelope(wrong);interpreter.providers={'nvidia':provider}
    plan,_,_=interpreter.decide(ChatRequest(question=question),[])
    assert plan.kind=='clarify' and plan.questions


def test_named_definition_uses_checked_answers_without_inheriting_an_old_product():
    from backend.dialogue import PlannedQuestion
    interpreter=DialogueInterpreter(Settings(_env_file=None,nvidia_api_key='fake'))
    wrong=decision('clarify','h0','','')
    wrong.questions=[PlannedQuestion(id='use',question='Is Ayurveda Aahara food or medicine?',options=['Food','Medicine'])]
    provider=Mock();provider._request.return_value=envelope(wrong);interpreter.providers={'nvidia':provider}
    pipeline=service(wrong);pipeline.dialogue_interpreter=interpreter
    request=ChatRequest(question='what is ayurveda aahara?')
    result,payload,_=respond(pipeline,request,[history('Which category does my herbal product fall under?')])
    assert result.status=='answered' and result.clarification_questions==[]
    pipeline.chat.assert_called_once()
    assert payload.question.startswith(request.question)
    assert 'my herbal product' not in payload.question
