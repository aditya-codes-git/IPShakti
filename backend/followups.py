"""Resolve small conversational references without another model request."""
import re
import unicodedata


def semantic_text(question):
    """Ignore pasted presentation wrappers, never change the stored user message.

    Only leading list markers and balanced outer quotation/Markdown wrappers
    are removed. Numbers, quotations and negations inside the question remain.
    """
    text = unicodedata.normalize('NFKC', question).strip()
    pairs = [('“', '”'), ('‘', '’'), ('"', '"'), ("'", "'"), ('**', '**'), ('`', '`')]
    for _ in range(5):
        before = text
        text = re.sub(r'^\s*(?:\d{1,3}[.)]\s+|[-*•]\s+|>\s*)', '', text, count=1).strip()
        for opening, closing in pairs:
            if len(text) > len(opening) + len(closing) and text.startswith(opening) and text.endswith(closing):
                text = text[len(opening):-len(closing)].strip()
                break
        if text == before:
            break
    return text


def normalized_text(question):
    return ' '.join(semantic_text(question).casefold().split()).rstrip('?!., ')


def is_followup(question):
    text = normalized_text(question)
    # Resolve pronouns after intervening noun phrases ("the significance of it")
    # and Romanized follow-ups without treating every short question as dependent.
    if len(text) <= 240 and not new_product(question) and (
            re.search(r'\b(?:significance|importance|purpose|meaning)\s+of\s+(?:it|this|that|these|those)\b', text)
            or re.search(r'\b(?:iska|iski|iske|uska|uski|uske)\b', text)
            or re.search(r'\b(?:packet|label|packaging)\b.*\b(?:check|print)\b.*\b(?:karu|karen|chahiye)\b', text)):
        return True
    # Resolve conversational references even when an auxiliary precedes the
    # demonstrative ("how does that ...", "can you explain this ...").
    reference_question = len(text) <= 240 and bool(re.match(
        r'^(?:how|why|what|where|when|can|could|does|do|is|are|would|will)\b', text)) and (
        bool(re.match(r'^\w+\s+(?:(?:do|does|did|is|are|was|were|would|will|can|could|should|you|i|we|explain|verify|check|know|prove|confirm|tell|about)\s+){0,5}(?:this|that|these|those|it)\b', text)) or
        bool(re.search(r'\b(?:your (?:answer|response)|the (?:answer|response|sources?))\b', text)))
    if reference_question and not new_product(question):
        return True
    return text in {'so now', 'now what', 'what now', 'what next', 'so what next', 'next steps',
        'what should i do next', 'what do i do now', 'and then', 'continue', 'tell me more',
        'explain more', 'why', 'how', 'so', 'then', 'what about that', 'what does that mean',
        'तो अब', 'आगे क्या', 'अब क्या', 'आता काय', 'पुढे काय'} or bool(re.fullmatch(
        r'(?:what about|and what about)\s+.{1,160}|(?:explain|why|how)\s+(?:this|that|it|these|those)(?:\s+\w+){0,5}|(?:can i do that|is that allowed)', text))


def is_correction(question):
    return bool(re.match(r'\s*(?:actually\b|correction\b|i meant\b|to clarify\b|सुधार\b|दुरुस्ती\b)', question, re.I))


def new_product(question):
    return bool(re.search(r'\b(?:another|different|new|naya|nayi|doosra|dusra|alag)\s+(?:product|formulation|tea|tonic|cream)\b', question, re.I))


def acknowledgement(question):
    return normalized_text(question) in {'thanks','thank you','okay','ok','got it','धन्यवाद','ठीक है','ठीक आहे'}


def dialogue_language(question, requested='auto'):
    if requested != 'auto':
        return requested
    if any(word in question for word in ('आता','पुढे','आहे')):
        return 'mr'
    return 'hi' if re.search(r'[\u0900-\u097f]', question) else 'en'


def reference_message(language, reason=None):
    if reason == 'authenticity_ambiguous':
        return {'hi':'यदि आपका मतलब उत्तर से है: उद्धरणों से आधिकारिक स्रोत खोलकर प्रत्येक कथन की मूल अंश, तारीख और संस्करण से तुलना कर सकते हैं। इससे उत्तर जाँचने योग्य होता है; उसकी शुद्धता या वर्तमान वैधता की गारंटी नहीं मिलती। यदि आपका मतलब उत्पाद से है: ये उद्धरण उत्पाद के असली होने या उसके अवयवों को प्रमाणित नहीं करते।',
            'mr':'उत्तराविषयी विचारत असल्यास: संदर्भांमधून अधिकृत स्रोत उघडून प्रत्येक विधानाची मूळ उतारा, तारीख आणि आवृत्तीशी तुलना करता येते. त्यामुळे उत्तर तपासता येते; ते अचूक किंवा अद्ययावत असल्याची हमी मिळत नाही. उत्पादनाविषयी विचारत असल्यास: हे संदर्भ उत्पादन अस्सल असल्याचे किंवा त्यातील घटकांचे प्रमाणपत्र देत नाहीत.'}.get(language,
            'If you mean my answer: citations let you open the official sources, compare each claim with the cited passage, and check the document’s date and version. They make the answer traceable, not guaranteed correct or current. If you mean the product: citations do not certify a product or prove its ingredients or genuineness.')
    return {'hi':'आप किस उत्पाद या कानूनी प्रश्न पर आगे बात करना चाहते हैं? कृपया उसका नाम बताएं ताकि मैं सही स्रोत जाँच सकूँ।',
        'mr':'कोणत्या उत्पादनाबद्दल किंवा कायदेशीर प्रश्नाबद्दल पुढे बोलायचे आहे? योग्य स्रोत तपासण्यासाठी कृपया ते स्पष्ट करा.'}.get(language,
        'Which product or legal question would you like to continue with? Please name it so I can check the right sources.')


def contextual_question(previous, followup):
    # Preserve the whole preceding question, including its negations and dates.
    if not previous or len(previous) > 2200:
        return None
    return (previous + '\nFollow-up request: ' + followup +
        '\nUse the preceding user question as context only. Retrieve fresh official evidence. '
        'For a next-step request, prioritize practical source-backed checks and unresolved decisions; do not imply approval.')
