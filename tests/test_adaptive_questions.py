"""Clarifications use owned plans, preserve uncertainty and never establish law."""
from unittest.mock import Mock
from uuid import uuid4
import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from backend.clarifications import resolve_reply
from backend.dialogue import DialogueDecision, DialogueInterpreter, respond
from backend.models import ChatRequest, ClarificationQuestion, ClarificationReply, ProductFacts
from backend.config import Settings
from tests.test_dialogue import history, service, decision, envelope


def question(ident='purpose'):
    return ClarificationQuestion(id=ident,question='What will you use this product for?',
        options=['Daily food or drink','Treatment of a health condition'])


def pending():
    row=history('Which regulatory category does my Ayurvedic product fall under, and can I sell it as a medicine?')
    row['answer'].update(status='clarification',language='en',clarification_questions=[question().model_dump()])
    return row


def reply(row, text='Not sure'):
    return ChatRequest(question='Client display text is not a server question label.',
        clarification_reply=ClarificationReply(turn_id=row['id'],answers=[{'question_id':'purpose','answer':text}]))


def test_vague_product_question_asks_dynamic_questions_before_any_source_or_answer_generation():
    plan=decision('clarify',None,'','')
    plan.questions=[question()]
    pipeline=service(plan)
    result,_,_=respond(pipeline,ChatRequest(question='Which regulatory category does my Ayurvedic product fall under?'),[])
    assert result.status=='clarification' and result.clarification_questions==plan.questions
    assert not result.evidence and not result.claims
    pipeline.chat.assert_not_called()


@pytest.mark.parametrize('failure',[ValueError('invalid planner JSON'),TimeoutError('planner timeout')])
def test_product_request_cannot_fall_into_definition_retrieval_when_planning_fails(failure):
    pipeline=service(decision())
    # Timeout transports are handled as HTTP errors by the actual interpreter.
    import httpx
    pipeline.dialogue_interpreter.decide.side_effect=(httpx.ReadTimeout('timeout') if isinstance(failure,TimeoutError) else failure)
    result,_,_=respond(pipeline,ChatRequest(question='Which regulatory category does my Ayurvedic product fall under, and can I sell it as a medicine?'),[])
    assert result.status=='clarification' and len(result.clarification_questions)==4
    assert result.routing['dialogue_fallback']=='missing_product_details'
    pipeline.chat.assert_not_called()


def test_incorrect_successful_legal_plan_cannot_skip_product_context_gate():
    pipeline=service(decision('legal',None,'Explain Ayurvedic medicine definitions.',''))
    result,_,_=respond(pipeline,ChatRequest(question='Which regulatory category does my Ayurvedic product fall under, and can I sell it as a medicine?'),[])
    assert result.status=='clarification' and len(result.clarification_questions)==4
    pipeline.chat.assert_not_called()


def test_http_chat_returns_question_payload_during_planner_failure(monkeypatch):
    from fastapi.testclient import TestClient
    from backend import main
    from backend.auth import require_user,AuthUser
    from backend.service import ChatService
    settings=Settings(_env_file=None)
    monkeypatch.setattr(main,'get_settings',lambda:settings)
    repository,embedder,generator=Mock(),Mock(),Mock()
    pipeline=ChatService(settings,repository,embedder,generator)
    pipeline.dialogue_interpreter=Mock()
    pipeline.dialogue_interpreter.decide.side_effect=ValueError('malformed provider JSON')
    app=main.create_app(pipeline)
    app.dependency_overrides[require_user]=lambda:AuthUser(id=uuid4())
    with TestClient(app) as client:
        response=client.post('/api/chat',json={'question':'Which regulatory category does my Ayurvedic product fall under, and can I sell it as a medicine?'})
    assert response.status_code==200
    assert response.json()['status']=='clarification' and len(response.json()['clarification_questions'])==4
    embedder.encode.assert_not_called()
    generator.generate.assert_not_called()


def test_product_gate_preserves_supplied_details_and_does_not_question_definitions():
    from backend.clarifications import product_questions
    assert not product_questions(ChatRequest(question='What does Ayurveda Aahara mean?'))
    request=ChatRequest(question='Which category does my herbal tea fall under? It is intended for daily food use, without disease claims. The recipe is unknown.')
    assert not product_questions(request)
    partial=ChatRequest(question='Which category does my syrup fall under?',facts=ProductFacts(intended_use='medicine',therapeutic_claims='no'))
    assert [q.id for q in product_questions(partial)]==['basis']


def test_semantic_legal_decision_does_not_reopen_the_legacy_three_field_form():
    pipeline=service(decision('legal',None,'Explain the definition of Ayurveda Aahara.',''))
    respond(pipeline,ChatRequest(question='What does Ayurveda Aahara mean?'),[])
    assert pipeline.chat.call_args.kwargs['skip_fact_form'] is True


def test_legal_signal_does_not_override_missing_fact_questions():
    interpreter=DialogueInterpreter(Settings(_env_file=None,nvidia_api_key='fake'))
    plan=decision('clarify',None,'','');plan.questions=[question()]
    provider=Mock();provider._request.return_value=envelope(plan);interpreter.providers={'nvidia':provider}
    result,_,_=interpreter.decide(ChatRequest(question='Can I sell my Ayurvedic product as a medicine?'),[])
    assert result.kind=='clarify' and len(result.questions)==1


def test_one_to_four_questions_and_unique_ids_are_enforced():
    for count in range(1,5):
        assert len(DialogueDecision(kind='clarify',related_turn=None,standalone_question='',response='',language='en',
            questions=[question(str(i)).model_dump() for i in range(count)]).questions)==count
    with pytest.raises(ValidationError):
        DialogueDecision(kind='clarify',related_turn=None,standalone_question='',response='',language='en',questions=[question()]*5)
    with pytest.raises(ValidationError):
        DialogueDecision(kind='clarify',related_turn=None,standalone_question='',response='',language='en',questions=[question(),question()])


def test_owned_reply_uses_server_question_and_keeps_uncertainty_literal():
    row=pending();resolved,parent=resolve_reply(reply(row),[row])
    assert parent is row and question().question in resolved.question and 'Not sure' in resolved.question
    assert 'Client display' not in resolved.question and resolved.facts==ProductFacts()


@pytest.mark.parametrize('change',[{'jurisdiction':'International'},{'input_type':'label'}])
def test_reply_cannot_cross_context_boundaries(change):
    row=pending()
    with pytest.raises(HTTPException) as error:resolve_reply(reply(row),[{**row,**change}])
    assert error.value.status_code==409


def test_foreign_or_stale_plan_and_missing_answers_are_rejected():
    row=pending()
    with pytest.raises(HTTPException):resolve_reply(reply(row),[])
    row['answer']['clarification_questions'].append(question('basis').model_dump())
    with pytest.raises(HTTPException) as error:resolve_reply(reply(row),[row])
    assert error.value.status_code==422


def test_unknown_reply_proceeds_to_checked_pipeline_without_repeating_question_round():
    row=pending();pipeline=service(decision('clarify','h0','Explain Ayurvedic medicine categories when product use is unknown.',''),row)
    pipeline.dialogue_interpreter.decide.return_value[0].questions=[question()]
    result,_,snapshot=respond(pipeline,reply(row),[row])
    assert result.status=='answered' and snapshot['clarification']['answers'][0]['answer']=='Not sure'
    assert pipeline.chat.call_args.kwargs['skip_fact_form'] is True
    pipeline.dialogue_interpreter.decide.assert_not_called()
    assert row['question'] in pipeline.chat.call_args.args[0].question


def test_reply_survives_private_storage_without_becoming_a_label():
    from backend.conversations import input_context
    row=pending();request=reply(row,'Daily drink')
    stored=input_context(request)
    assert stored['clarification_reply']['turn_id']==str(row['id'])
    assert stored['clarification_reply']['answers'][0]['answer']=='Daily drink'


def test_full_question_batch_stays_within_existing_turn_and_context_bounds():
    row=pending();row['answer']['clarification_questions']=[ClarificationQuestion(id=str(i),question='q'*160).model_dump() for i in range(4)]
    request=ChatRequest(question='Details supplied',clarification_reply={'turn_id':row['id'],
        'answers':[{'question_id':str(i),'answer':'a'*250} for i in range(4)]})
    resolved,_=resolve_reply(request,[row])
    assert len(resolved.question)+1000+40<2800


def test_blank_and_duplicate_answers_fail_validation():
    with pytest.raises(ValidationError):ClarificationReply(turn_id=uuid4(),answers=[{'question_id':'x','answer':' '}])
    with pytest.raises(ValidationError):ClarificationReply(turn_id=uuid4(),answers=[{'question_id':'x','answer':'yes'}]*2)


def test_definition_is_not_turned_into_product_questions_by_a_bad_plan():
    interpreter=DialogueInterpreter(Settings(_env_file=None,nvidia_api_key='fake'))
    plan=decision('clarify',None,'','');plan.questions=[question()]
    provider=Mock();provider._request.return_value=envelope(plan);interpreter.providers={'nvidia':provider}
    result,_,_=interpreter.decide(ChatRequest(question='What does Ayurveda Aahara mean?'),[])
    assert result.kind=='legal' and not result.questions


def test_english_plans_use_dedicated_structured_model_without_changing_answer_credentials(monkeypatch):
    import backend.dialogue as module
    provider=Mock();provider._request.return_value=envelope(decision('legal',None,'Explain Ayurveda Aahara.',''))
    make=Mock(return_value=provider);monkeypatch.setattr(module,'language_generator',make)
    settings=Settings(_env_file=None,groq_api_key='answer-key',groq_language_api_key='plan-key',nvidia_api_key='fake')
    interpreter=DialogueInterpreter(settings)
    interpreter.providers={'groq':Mock(),'nvidia':Mock()}
    interpreter.decide(ChatRequest(question='Explain Ayurveda Aahara.'),[])
    make.assert_called_once_with(settings)
    assert settings.groq_api_key=='answer-key'
    interpreter.providers['groq']._request.assert_not_called()
    interpreter.providers['nvidia']._request.assert_not_called()
