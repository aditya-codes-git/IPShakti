"""Owned clarification replies are user facts, never source evidence.

Plans and replies use existing saved answer/request JSON; no schema migration.
"""
from fastapi import HTTPException
import re
from .models import ClarificationQuestion
from .languages import match_hindi_script


def reply_facts(request,parent,questions,supplied):
    """Map explicit answers conservatively; a book reference never proves eligibility."""
    from .models import ProductFacts
    if all(q.id.startswith('review_') for q in questions):
        return ProductFacts.model_validate(parent['answer']['context']['facts'])
    from .question_planning import stated_facts
    answer = parent.get('answer') or {}
    previous=(answer.get('context') or {}).get('facts') or answer.get('facts_used') or parent.get('facts') or {}
    facts=ProductFacts.model_validate(previous).model_dump()
    facts.update({key:value for key,value in request.facts.model_dump().items() if value!='unknown'})
    inferred,_=stated_facts(parent['question'],ProductFacts(**facts))
    facts=inferred.model_dump()
    from .conversation_memory import question_field
    uncertainty={'not sure','unknown','unsure',"don't know",'do not know','pata nahi','malum nahi','पता नहीं','मालूम नहीं','माहित नाही'}
    for question in questions:
        label=question.question.casefold();key=question.id.casefold()
        answer=' '.join(supplied[question.id].casefold().split())
        field=question_field(question)
        if key in ('basis','formulation_basis') or re.search(r'recipe|formulation|authoritative.*(?:book|text)',label):
            field='formulation_basis'
        elif key in ('claims','therapeutic_claims') or re.search(r'claims?|prevent|treat',label):
            field='therapeutic_claims'
        elif key in ('purpose','use','intended_use') or re.search(r'intended use|purpose|mainly use|what.*(?:use|type.*product)',label):
            field='intended_use'
        if field not in ProductFacts.model_fields:continue
        if answer in uncertainty:
            facts[field]='unknown';continue
        if field=='intended_use':
            values={'food':'food','everyday food or nutrition':'food','daily food or drink':'food',
                'medicine':'medicine','a health condition':'medicine','treatment of a health condition':'medicine',
                'cosmetic':'cosmetic','skin or hair care':'cosmetic','research':'research'}
            if answer in values:facts[field]=values[answer]
        elif field=='therapeutic_claims':
            if answer in ('no','no health claims','no disease claims','no therapeutic claims'):facts[field]='no'
            elif answer in ('yes','preventing or treating a health condition'):facts[field]='yes'
        else:
            values={'unchanged book recipe':'authoritative_unchanged','changed book recipe':'authoritative_modified',
                'new recipe':'new','new formulation':'new','purified fraction':'purified_fraction'}
            if answer in values:facts[field]=values[answer]
    return ProductFacts(**facts)


def reply_subject(parent):
    context=(parent.get('answer') or {}).get('context') or {}
    subject=context.get('subject_question')
    return subject if isinstance(subject,str) and subject.strip() else parent['question']


def product_questions(request, reference=None):
    """A workflow gate independent of the planner's proposed response kind.

    This recognizes requests to decide an individual product's category/market
    route, not definitions or general relationships between legal regimes.
    Questions only collect missing user facts; they never establish eligibility.
    """
    from .classification import needs_product_facts, asks_legal_relationship
    q = request.question
    original = reference['question'] if reference else ''
    individual = needs_product_facts(q) or bool(reference and needs_product_facts(original))
    decision = re.search(r'\b(?:categor(?:y|ies)|classif\w*|regulatory route|sell\b.{0,60}\bas\b|market\b.{0,60}\bas\b)\b', q, re.I)
    if not individual or not decision or asks_legal_relationship(q):
        return []
    text = q + '\n' + original
    facts = request.facts
    # Explicit descriptive statements are usable even when the client has not
    # populated structured facts. Never derive statements from assistant claims.
    described = bool(re.search(r'\b(?:tea|juice|syrup|tablet|capsule|powder|cream|oil|tonic|drink|ointment|gumm(?:y|ies)|soap)\b', text, re.I))
    use_known = facts.intended_use != 'unknown' or bool(re.search(r'\b(?:food use|daily food|daily consumption|therapeutic use|cosmetic use|used for|intended for|designed for)\b', text, re.I))
    claims_known = facts.therapeutic_claims != 'unknown' or bool(re.search(r'\b(?:no|without|not making)\s+(?:any\s+)?(?:disease|therapeutic|health)\s+claims?\b|\b(?:label|packaging|advertising)\s+(?:says|claims|will say|will claim)\b', text, re.I))
    basis_known = (facts.intended_use == 'cosmetic' and facts.therapeutic_claims == 'no') or facts.formulation_basis != 'unknown' or bool(re.search(r'\b(?:recipe|formul\w*)\b.{0,90}\b(?:unknown|not know|don.t know|unsure|unchanged|modified|changed|new|book|text)\b|\b(?:unchanged|modified|new|unknown)\s+(?:recipe|formulation)\b', text, re.I))
    language = match_hindi_script(q, 'en', request.language)
    copy = {
        'en': [
            ('What form does your product take?', ['Drink or syrup','Tablet or capsule','Powder','Skin cream or oil']),
            ('What will people mainly use your product for?', ['Everyday food or nutrition','A health condition','Skin or hair care','Research']),
            ('What claims do you plan to make on the label or in advertising?', ['No health claims','General wellness','Preventing or treating a health condition']),
            ('Is your recipe based on a recognised Ayurvedic book?', ['Unchanged book recipe','Changed book recipe','New recipe']),
        ],
        'hi-Latn': [
            ('Aapka product kis form mein hai?', ['Drink ya syrup','Tablet ya capsule','Powder','Skin cream ya oil']),
            ('Log aapka product mainly kis liye use karenge?', ['Roz ke food ya nutrition ke liye','Health condition ke liye','Skin ya hair care','Research']),
            ('Label ya advertisement par aap kya claim karna chahte hain?', ['Koi health claim nahi','General wellness','Health condition ko rokna ya treat karna']),
            ('Kya recipe kisi maani hui Ayurvedic kitaab se li gayi hai?', ['Kitaab ki recipe bina badle','Kitaab ki recipe badal kar','Nayi recipe']),
        ],
        'hi': [
            ('आपका उत्पाद किस रूप में है?', ['पेय या सिरप','टैबलेट या कैप्सूल','पाउडर','त्वचा की क्रीम या तेल']),
            ('लोग आपके उत्पाद का मुख्य इस्तेमाल किस लिए करेंगे?', ['रोज के खाने या पोषण के लिए','किसी स्वास्थ्य समस्या के लिए','त्वचा या बालों की देखभाल','रिसर्च']),
            ('लेबल या विज्ञापन पर आप क्या दावा करना चाहते हैं?', ['स्वास्थ्य का कोई दावा नहीं','सामान्य सेहत','स्वास्थ्य समस्या को रोकना या उसका इलाज']),
            ('क्या आपकी रेसिपी किसी मान्य आयुर्वेदिक किताब पर आधारित है?', ['किताब की रेसिपी बिना बदले','किताब की रेसिपी में बदलाव','नई रेसिपी']),
        ],
        'mr': [
            ('तुमचे उत्पादन कोणत्या स्वरूपात आहे?', ['पेय किंवा सिरप','गोळी किंवा कॅप्सूल','पावडर','त्वचेची क्रीम किंवा तेल']),
            ('लोक तुमचे उत्पादन मुख्यतः कशासाठी वापरतील?', ['रोजचे अन्न किंवा पोषण','आरोग्याची समस्या','त्वचा किंवा केसांची काळजी','संशोधन']),
            ('लेबल किंवा जाहिरातीवर कोणता दावा करायचा आहे?', ['आरोग्याचा दावा नाही','सामान्य आरोग्य','आरोग्याची समस्या टाळणे किंवा उपचार']),
            ('कृती मान्य आयुर्वेदिक पुस्तकावर आधारित आहे का?', ['पुस्तकातील कृती न बदलता','पुस्तकातील कृती बदलून','नवीन कृती']),
        ],
    }.get(language)
    if copy is None:
        return []
    # Form helps resolve an unspecified product, but is not an extra intake
    # requirement once the user has explicitly supplied its intended use.
    fields = [('description', described or facts.intended_use != 'unknown'), ('purpose', use_known), ('claims', claims_known), ('basis', basis_known)]
    return [ClarificationQuestion(id=field, question=prompt, options=options)
            for (field, known), (prompt, options) in zip(fields, copy) if not known]


def resolve_reply(request, rows):
    if request.clarification_reply is None:
        return request, None
    from .conversation_memory import compatible_rows
    reply = request.clarification_reply
    compatible = compatible_rows(request, rows)
    parent = next((row for row in compatible
                   if str(row['id']) == str(reply.turn_id)), None)
    answer = (parent or {}).get('answer') or {}
    if not parent or answer.get('status') != 'clarification':
        raise HTTPException(409, 'These questions are no longer available in this conversation. Ask your question again.')
    for row in compatible:
        if str(row['id']) == str(parent['id']):
            break
        later = row.get('answer') or {}
        consumed = (later.get('context') or {}).get('clarification') or {}
        if str(consumed.get('turn_id')) == str(parent['id']) and later.get('status') in ('answered', 'abstained'):
            same_turn = str(row['id']) == str(getattr(request, 'id', None))
            same_answers = ({item.get('question_id'):item.get('answer') for item in consumed.get('answers', [])}
                            == {item.question_id:item.answer for item in reply.answers})
            if not (same_turn and same_answers):
                raise HTTPException(409, 'These questions have already been answered. Send a new message to correct your product details.')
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
    return request.model_copy(update={'question': text, 'language': language,
        'facts':reply_facts(request,parent,questions,supplied)}), parent
