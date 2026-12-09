"""Owned clarification replies are user facts, never source evidence.

Plans and replies use existing saved answer/request JSON; no schema migration.
"""
from fastapi import HTTPException
from .models import ClarificationQuestion
from .languages import match_hindi_script


def resolve_reply(request, rows):
    if request.clarification_reply is None:
        return request, None
    from .dialogue import compatible_history
    reply = request.clarification_reply
    parent = next((row for row in compatible_history(request, rows)
                   if str(row['id']) == str(reply.turn_id)), None)
    answer = (parent or {}).get('answer') or {}
    if not parent or answer.get('status') != 'clarification':
        raise HTTPException(409, 'These questions are no longer available in this conversation. Ask your question again.')
    questions = [ClarificationQuestion.model_validate(item) for item in answer.get('clarification_questions', [])]
    supplied = {item.question_id: item.answer for item in reply.answers}
    if not questions or set(supplied) != {item.id for item in questions}:
        raise HTTPException(422, 'Answer the displayed questions, including “Not sure” where needed.')
    # Ignore client-written question labels. Answers remain untrusted user statements.
    text = 'Product details supplied:\n' + '\n'.join(
        f'{index + 1}. {item.question}\nAnswer: {supplied[item.id]}' for index, item in enumerate(questions))
    language = request.language
    if language == 'auto':
        language = match_hindi_script(text, answer.get('language', 'en'), 'auto')
    return request.model_copy(update={'question': text, 'language': language}), parent
