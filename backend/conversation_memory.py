"""Bounded, extractive conversation memory stored in existing answer context JSON.

User statements resolve references; neither summaries nor prior answers establish law.
Only server-loaded, owner-checked rows may enter these helpers.
"""
import re
from .models import ProductFacts
from .followups import acknowledgement, new_product, normalized_text, is_followup

MEMORY_VERSION = 1


def compatible_rows(request, rows):
    from .conversation_context import MAX_HISTORY
    result = []
    for row in rows[:MAX_HISTORY]:
        if (row['jurisdiction'] != request.jurisdiction or row['legal_as_of'] != request.legal_as_of
                or row['input_type'] == 'label'):
            break
        result.append(row)
    return result


def memory_of(row):
    context = (row.get('answer') or {}).get('context') or {}
    memory = context.get('memory') or {}
    return memory if isinstance(memory, dict) and memory.get('version') == MEMORY_VERSION else {}


def subject_of(row):
    context = (row.get('answer') or {}).get('context') or {}
    subject = memory_of(row).get('subject') or context.get('subject_question') or row['question']
    return str(subject)[:1200]


def product_key(row):
    return str(((row.get('answer') or {}).get('context') or {}).get('product_id') or row['id'])


def latest_for(reference, rows):
    """An older reference must not resurrect facts superseded later in its thread."""
    key = product_key(reference)
    return next((row for row in rows if product_key(row) == key), reference)


def question_field(question):
    key = question.id.casefold()
    if key.startswith('review_'):
        return key.removeprefix('review_')
    text = question.question.casefold()
    if key in ('basis', 'formulation_basis') or re.search(r'recipe|formulation|authoritative.*(?:book|text)|रेसिपी|कृती|किताब|फॉर्मुलेशन', text):
        return 'formulation_basis'
    if key in ('claims', 'therapeutic_claims') or re.search(r'claims?|prevent|treat|दावा|दावे|इलाज', text):
        return 'therapeutic_claims'
    if key in ('purpose', 'use', 'intended_use') or re.search(r'intended use|purpose|mainly use|used for|kis liye|इस्तेमाल|उपयोग|वापर', text):
        return 'intended_use'
    if key in ('description', 'form', 'product_form') or re.search(r'what form|type of product|product.*(?:drink|tablet|powder)', text):
        return 'product_form'
    return None


def answered_questions(reference, rows):
    if not reference:
        return []
    latest = latest_for(reference, rows)
    remembered = [item for item in memory_of(latest).get('answered', []) if isinstance(item, dict)][:12]
    if remembered:
        return remembered
    # Older conversations already store validated replies in their context JSON.
    # Reconstruct their question fields without trusting client-written labels.
    context = (latest.get('answer') or {}).get('context') or {}
    clarification = context.get('clarification') or {}
    parent = next((row for row in rows if str(row['id']) == clarification.get('turn_id')), None)
    if not parent:
        return []
    from .models import ClarificationQuestion
    questions = {raw['id']: ClarificationQuestion.model_validate(raw)
        for raw in (parent.get('answer') or {}).get('clarification_questions', [])}
    return [{'field':question_field(questions[item['question_id']]),
        'question':questions[item['question_id']].question,'answer':item['answer'],
        'turn_id':str(parent['id'])} for item in clarification.get('answers', [])
        if item.get('question_id') in questions][:12]


def missing_questions(questions, facts, answered):
    """An explicit unknown is an answer, not an invitation to repeat intake."""
    fields = {item.get('field') for item in answered if item.get('field')}
    prior = {normalized_text(item.get('question', '')) for item in answered}
    result = []
    for question in questions:
        field = question_field(question)
        if field == 'formulation_basis' and facts.intended_use == 'cosmetic' and facts.therapeutic_claims == 'no':
            continue
        if field in ProductFacts.model_fields and getattr(facts, field) != 'unknown':
            continue
        if field in fields or normalized_text(question.question) in prior:
            continue
        result.append(question)
    return result


def explanatory_followup(question):
    text = normalized_text(question)
    if simplification_request(question):
        return not new_product(question)
    if re.search(r'\b(?:classif\w*|categor\w*|eligib\w*|qualif\w*|can i|can we|may i)\b', text):
        return False
    return not new_product(question) and bool(re.search(
        r'\b(?:significance|importance|purpose|meaning|mean|explain|simpler|simple words|why|samjha\w*|matlab|mahatva|important|fayda)\b', text)) and (
        bool(re.search(r'\b(?:it|this|that|these|those|its|iska|iski|iske|uska|uski|iske|yeh|ye|woh)\b', text))
        or text in ('why', 'explain more', 'tell me more'))


def product_followup(question):
    """An explicit demonstrative or definite product artifact can refer backward."""
    text = normalized_text(question)
    from .languages import needs_normalization
    native_packaging_action = (len(text)<=240 and needs_normalization(text,include_language_request=False)
        and bool(re.search(r'\b(?:packet|label|packaging)\b',text))
        and bool(re.search(r'\b(?:print|check)\b',text)))
    return not new_product(text) and bool(re.search(
        r'\b(?:it|this product|that product|the packet|the label|the packaging)\b', text) or native_packaging_action) and bool(re.search(
        r'\b(?:categor(?:y|ies)|classif\w*|label|packag\w*|packet|sell|print)\b', text))


def evidence_gap_followup(question):
    """An inquiry about missing research support is not new product intake."""
    text = normalized_text(question)
    return not new_product(text) and bool(re.search(r'\b(?:evidence|sources?|criteria|requirements?|documents?)\b',text)) and bool(
        re.search(r'\b(?:missing|unresolved|not checked|not verified|still needed)\b',text))


def obvious_reference(request, rows):
    """Outage/invalid-plan fallback only for a single, explicit recent subject."""
    from .classification import route_topics
    comparison=general_comparison(request.question) and is_followup(request.question)
    if not (explanatory_followup(request.question) or product_followup(request.question) or evidence_gap_followup(request.question) or comparison):
        return None
    row = next((item for item in compatible_rows(request, rows) if not acknowledgement(item['question'])), None)
    if not row:
        return None
    subject = subject_of(row)
    if re.search(r'\b(?:compare|versus|vs\.?|difference between|distinguish between)\b', subject, re.I):
        return None
    topics = route_topics(subject, request.jurisdiction, True)
    if len(topics) != 1:
        return None
    explicit = route_topics(request.question, request.jurisdiction, True)
    if explicit and not set(explicit).intersection(topics) and not comparison:
        return None
    return row


def retrieval_question(question, reference):
    """Retain the actual request while giving search an explicit owned subject."""
    focus = memory_of(reference).get('focus') or subject_of(reference)
    return str(focus)[:1000] + '\nCurrent request: ' + question


def general_comparison(question):
    """General distinctions do not require a product intake questionnaire."""
    text = normalized_text(question)
    return bool(re.search(r'\b(?:different from|difference between|compare|distinguish|versus)\b\s+\S', text)) and not re.search(
        r'\b(?:my|our|can i|can we|qualif\w*|classif\w*|eligib\w*)\b', text)


def simplification_request(question):
    """Politeness and trailing words must not change an anaphoric style request."""
    text=normalized_text(question)
    return bool(re.search(r'\b(?:explain|say|put|summari[sz]e)\s+(?:that|it|this|(?:your|the|previous|last)\s+(?:answer|response|explanation))\s+(?:in|using)\s+(?:simple|simpler|plain)\s+(?:words|terms|language)\b',text)
        or re.search(r'\b(?:simplify\s+(?:that|it|this)(?:\s+(?:answer|explanation|comparison))?(?=$|[.!?,]|\s+(?:please|for me)\b)|make\s+(?:that|it|this)\s+(?:simpler|easier)\b)',text))


def planner_state(request, rows):
    recent = next((row for row in compatible_rows(request, rows) if not acknowledgement(row['question'])), None)
    if not recent or new_product(request.question):
        return {}
    memory = memory_of(recent)
    context = (recent.get('answer') or {}).get('context') or {}
    state = {'subject': subject_of(recent), 'user_statements': memory.get('user_statements', [])[-3:],
        'latest_request': str(memory.get('focus') or subject_of(recent))[:1200],
        'facts': context.get('facts') or (recent.get('answer') or {}).get('facts_used') or recent['facts'],
        'answered': answered_questions(recent, rows),
        'usage': 'Reference context only. Reuse facts only for this product; explicit changes supersede them. Never legal evidence.'}
    import json
    while len(json.dumps(state, ensure_ascii=False)) > 5000 and state['user_statements']:
        state['user_statements'].pop(0)
    while len(json.dumps(state, ensure_ascii=False)) > 5000 and state['answered']:
        state['answered'].pop(0)
    return state


def explicit_unknown_fields(question):
    """Recognize a user's uncertainty statement, not a hypothetical or a question."""
    text = normalized_text(question)
    if re.search(r'\b(?:what if|suppose|someone|a manufacturer)\b', text):
        return []
    unknown = r"(?:not sure|don.t know|do not know|unknown|unsure|pata nahi|malum nahi|मालूम नहीं|पता नहीं|माहित नाही)"
    asserted = bool(re.search(r'\b(?:i|we)\b.{0,35}' + unknown, text) or re.search(
        r'\b(?:my|our|the)\s+(?:recipe|formulation)\s+(?:basis\s+)?(?:is|remains)\s+' + unknown, text))
    if asserted and re.search(r'recipe|formulation|book|text|रेसिपी|किताब|कृती', text):
        return ['formulation_basis']
    return []


def save_memory(snapshot, request, rows, reference=None, clarification_parent=None):
    if reference is not None and not any(str(row['id']) == str(reference['id']) for row in rows):
        reference = None
    previous = latest_for(reference, rows) if reference else None
    prior = memory_of(previous) if previous else {}
    statements = list(prior.get('user_statements', []))[-2:]
    if not acknowledgement(request.question):
        statements.append(request.question[:360])
    answered = answered_questions(reference, rows)
    # An uncertainty stated in ordinary chat also counts as supplied information.
    if request.clarification_reply is None:
        for field in explicit_unknown_fields(request.question):
            answered.append({'field':field,'question':'Recipe basis',
                'answer':request.question[:250],'turn_id':str(getattr(request,'id','') or snapshot['product_id'])})
        for field, item in snapshot.get('fact_provenance',{}).items():
            if item.get('uncertainty')=='explicitly_unknown' and item.get('source')=='quoted_user_statement':
                answered.append({'field':field,'question':'User supplied uncertainty',
                    'answer':item['source_quote'],'turn_id':item['turn_id']})
            elif item.get('source')=='normalized_user_uncertainty':
                answered.append({'field':field,'question':'User supplied uncertainty',
                    'answer':request.question[:250],'turn_id':item['turn_id']})
    if clarification_parent and request.clarification_reply:
        supplied = {item.question_id: item.answer for item in request.clarification_reply.answers}
        from .models import ClarificationQuestion
        for raw in (clarification_parent.get('answer') or {}).get('clarification_questions', []):
            question = ClarificationQuestion.model_validate(raw)
            if question.id in supplied:
                answered.append({'field': question_field(question), 'question': question.question,
                    'answer': supplied[question.id], 'turn_id': str(clarification_parent['id'])})
    # Keep the newest answer for each field/question, including an explicit unknown.
    unique = {}
    for item in answered:
        unique[item.get('field') or normalized_text(item['question'])] = item
    snapshot['memory'] = {'version': MEMORY_VERSION,
        'subject': str(snapshot.get('subject_question') or (subject_of(reference) if reference else request.question))[:1200],
        'focus': str(snapshot.get('resolved_focus') or prior.get('focus') or request.question)[:1200],
        'user_statements': statements[-3:], 'answered': list(unique.values())[-12:],
        'facts': snapshot['facts'], 'basis': 'user_statements_only_not_legal_evidence'}
