"""Bounded, user-sourced context. Assistant explanations never become legal evidence."""
import hashlib
import json
import re
from .models import ProductFacts
from .followups import is_followup, is_correction, new_product, normalized_text, acknowledgement

CONTEXT_VERSION = 'conversation_v5'
ANSWER_VERSION = 'checked_issues_v10'
MAX_HISTORY = 16
MAX_QUESTION = 2800


def contextual_turn(question):
    return is_followup(question) or is_correction(question)


def corrections(question):
    """Only explicit correction statements override confirmed fields; never infer eligibility."""
    result = {}
    if not is_correction(question):
        return result
    text = normalized_text(question)
    if re.search(r'\b(?:no|not|never|without|don.t|do not)\b.{0,40}\b(?:disease|therapeutic|treatment|medical)\s+claims?\b', text):
        result['therapeutic_claims'] = 'no'
    elif re.search(r'\b(?:i|we)\s+(?:do\s+)?(?:make|intend|plan|want).{0,35}\b(?:disease|therapeutic|treatment)\s+claims?\b', text):
        result['therapeutic_claims'] = 'yes'
    match = re.search(r'\b(?:intended use is|intend it as|sell it as|it is a|it.s a|i meant)\s+(?:an?\s+)?(food|medicine|cosmetic|research)\b', text)
    if match:
        result['intended_use'] = match[1]
    return result


def resolve_context(request, rows, release, decision=None, reference=None, *, normalized_user_text=None):
    """Rows are owned, earlier turns only, newest first. Never accept client history."""
    from uuid import uuid4
    turn_id = str(getattr(request, 'id', None) or uuid4())
    rows = rows[:MAX_HISTORY]
    compatible = []
    for row in rows:
        if (row['jurisdiction'] != request.jurisdiction or row['legal_as_of'] != request.legal_as_of
                or row['input_type'] == 'label'):
            break
        compatible.append(row)
    dependent = (reference is not None) if decision is not None else contextual_turn(request.question) and not new_product(request.question)
    meaningful = [row for row in compatible if not acknowledgement(row['question'])]
    root = next((row for row in meaningful if not contextual_turn(row['question'])), None) if dependent else None
    if decision is not None and reference is not None:
        root = next((row for row in meaningful if row['id'] == reference['id']), None)
    from .conversation_memory import latest_for, memory_of, subject_of
    if dependent and root is None and decision is None and meaningful and memory_of(meaningful[0]):
        root = meaningful[0]
    previous = latest_for(root, meaningful) if root else meaningful[0] if meaningful else None
    empty = ProductFacts().model_dump()
    selected = request.facts.model_dump()
    facts = dict(empty)
    provenance = {}
    changes = []
    product_id = turn_id
    root_id = None
    sources = []
    question = request.question
    reason = None
    if dependent:
        if not root:
            reason = 'needs_reference'
        else:
            root_id = str(root['id'])
            prior_context = (previous.get('answer') or {}).get('context', {})
            product_id = prior_context.get('product_id') or root_id
            facts.update(prior_context.get('facts') or (previous.get('answer') or {}).get('facts_used') or previous.get('facts') or empty)
            provenance.update(prior_context.get('fact_provenance', {}))
            changes = list(prior_context.get('corrections', []))[-15:]
            sources = [root_id]
            # Preserve a few explicit user follow-ups, not assistant answers or unbounded summaries.
            middle = [row for row in reversed(compatible) if row['id'] != root['id'] and contextual_turn(row['question'])][-3:]
            sources += [str(row['id']) for row in middle]
            question = (subject_of(root) if memory_of(root) else root['question']) + ''.join('\nPrevious user follow-up: '+row['question'] for row in middle)
            question += '\nCurrent user follow-up: ' + request.question
            question += '\nRetrieve fresh official evidence for the current request. Previous assistant answers are not authority.'
            question += '\nUse the supplied product facts as current user statements; older conflicting product details no longer apply.'
            if is_correction(request.question):
                question += '\nThe current explicit correction supersedes contradictory earlier product details. Do not assume the old details still apply.'
            if len(question) > MAX_QUESTION:
                reason = 'context_too_long'
            elif re.search(r'\b(?:authenticity|authentic|genuine)\b', request.question, re.I) and not re.search(
                    r'\b(?:answer|response|source|document|citation|product|ingredient|certificate)\b', request.question, re.I):
                # A demonstrative alone does not identify which kind of authenticity
                # the user means. Do not silently turn it into product certification.
                reason = 'authenticity_ambiguous'
    else:
        # A fresh product question cannot silently reuse the preceding product's form values.
        old = (previous or {}).get('facts') or empty
        facts.update({key:value for key,value in selected.items() if not previous or value != old.get(key)})
        if not previous:
            facts.update(selected)
    if dependent and root:
        old = previous.get('facts') or empty
        for key, value in selected.items():
            if value != 'unknown' and value != old.get(key):
                if facts[key] != value:
                    changes.append({'field':key,'before':facts[key],'after':value,'turn_id':turn_id})
                    provenance[key] = {'turn_id':turn_id, 'source':'confirmed_form', 'uncertainty':'user_supplied'}
                facts[key] = value
    for key, value in facts.items():
        if value != 'unknown' and key not in provenance:
            provenance[key] = {'turn_id':root_id or turn_id, 'source':'confirmed_form', 'uncertainty':'user_supplied'}
    for key, value in corrections(request.question).items():
        if facts[key] != value:
            changes.append({'field':key,'before':facts[key],'after':value,'turn_id':turn_id})
        facts[key] = value
        provenance[key] = {'turn_id':turn_id,'source':'explicit_user_correction','uncertainty':'user_supplied'}
    if request.clarification_reply is None:
        from .question_planning import stated_facts
        user_text = (subject_of(root) + '\n' if dependent and root else '') + (normalized_user_text or request.question)
        interpreted, _ = stated_facts(user_text, ProductFacts(**facts))
        for key, value in interpreted.model_dump().items():
            if facts[key] == 'unknown' and value != 'unknown':
                provenance[key] = {'turn_id':turn_id,'source':'normalized_user_statement' if normalized_user_text else 'explicit_question','uncertainty':'interpreted_not_confirmed'}
        facts = interpreted.model_dump()
        from .conversation_memory import explicit_unknown_fields
        for key in explicit_unknown_fields(normalized_user_text or request.question):
            if facts[key] != 'unknown':
                changes.append({'field':key,'before':facts[key],'after':'unknown','turn_id':turn_id})
            facts[key] = 'unknown'
            provenance[key] = {'turn_id':turn_id,'source':'normalized_user_uncertainty' if normalized_user_text else 'explicit_user_uncertainty','uncertainty':'explicitly_unknown'}
        if decision is not None and not re.search(r'\b(?:what if|suppose|hypothetical)\b',request.question,re.I):
            from .verification import source_quote
            for update in getattr(decision,'fact_updates',[]):
                quote = source_quote(update.source_quote,request.question)
                if quote is None or (facts[update.field]!='unknown' and not is_correction(request.question)):
                    continue
                if facts[update.field] != update.value:
                    changes.append({'field':update.field,'before':facts[update.field],'after':update.value,'turn_id':turn_id})
                facts[update.field] = update.value
                provenance[update.field] = {'turn_id':turn_id,'source':'quoted_user_statement',
                    'source_quote':quote,'uncertainty':'explicitly_unknown' if update.value=='unknown' else 'interpreted_not_confirmed'}
    if decision is not None:
        # Keep the actual current wording for scope/safety checks. A rewritten
        # question is a retrieval aid, never permission to erase user intent.
        question = decision.standalone_question + '\nCurrent user message (verbatim): ' + request.question
        if dependent and root and request.clarification_reply is None:
            subject = subject_of(root)
            context = '\nUser-supplied subject (not legal evidence; current facts supersede older details): ' + subject
            if subject not in question and len(question) + len(context) <= MAX_QUESTION:
                question += context
        sources = [str(root['id'])] if root else []
        reason = 'needs_reference' if dependent and root is None else None
        if len(question) > MAX_QUESTION:
            if dependent:
                reason = 'context_too_long'
            else:
                question = request.question
    snapshot = {'version':CONTEXT_VERSION,'answer_version':ANSWER_VERSION,'product_id':product_id,
        'root_turn_id':root_id,'source_turn_ids':sources,'fact_provenance':provenance,'corrections':changes[-16:],
        'facts':facts,'jurisdiction':request.jurisdiction,'legal_as_of':str(request.legal_as_of) if request.legal_as_of else None,
        'source_release':release,'intent':'followup' if dependent else 'independent_question',
        'resolution':reason or ('resolved' if dependent else 'standalone')}
    snapshot['basis_hash'] = hashlib.sha256(json.dumps({**snapshot,'question':question},sort_keys=True).encode()).hexdigest()
    return request.model_copy(update={'question':question,'facts':ProductFacts(**facts)}), snapshot, reason


def finalize_snapshot(snapshot, answer, question):
    snapshot['facts_used'] = answer.facts_used.model_dump() if answer.facts_used else snapshot['facts']
    snapshot['evidence_basis'] = [{'id':source.id,'version':source.version,'locator':source.locator,
        'provenance':source.provenance} for source in answer.evidence]
    snapshot['resolved_question_sha256'] = hashlib.sha256(question.encode()).hexdigest()
    snapshot.pop('basis_hash', None)
    snapshot['basis_hash'] = hashlib.sha256(json.dumps(snapshot,sort_keys=True,default=str).encode()).hexdigest()


def history_notices(turns, current_release, *, legacy_release=None, active_pipeline=None):
    """Return read-time warnings without rewriting the historical answer or its facts."""
    latest = {}
    for turn in reversed(turns):
        answer = turn.get('answer')
        if not answer:
            continue
        snapshot = answer.get('context') or {}
        pipeline = (answer.get('routing') or {}).get('pipeline')
        legacy_turn = (turn.get('legal_as_of') or turn.get('input_type') == 'label') and pipeline != active_pipeline
        expected_release = (legacy_release or current_release) if legacy_turn else current_release
        product = snapshot.get('product_id')
        later = latest.get(product) if product else None
        if later and (later.get('facts') != snapshot.get('facts') or
                      later.get('assessment_v2',{}).get('facts') != snapshot.get('assessment_v2',{}).get('facts') or
                      any((later.get('user_statements') or {}).get(key, {}).get('quote') != value.get('quote')
                          for key, value in (snapshot.get('user_statements') or {}).items())):
            turn['context_notice'] = 'Product facts changed later in this chat. This answer reflects the earlier facts; ask again before relying on it.'
        elif expected_release and answer.get('corpus_release') != expected_release:
            turn['context_notice'] = 'The source release has changed. This saved answer has not been rechecked against the new release.'
        if product and product not in latest:
            latest[product] = snapshot
    return turns
