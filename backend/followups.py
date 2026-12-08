"""Resolve small conversational references without another model request."""
import re
import unicodedata


def normalized_text(question):
    return ' '.join(unicodedata.normalize('NFKC', question).casefold().split()).rstrip('?!., ')


def is_followup(question):
    text = normalized_text(question)
    return text in {'so now', 'now what', 'what now', 'what next', 'so what next', 'next steps',
        'what should i do next', 'what do i do now', 'and then', 'continue', 'tell me more',
        'explain more', 'why', 'how', 'so', 'then', 'what about that', 'what does that mean',
        'तो अब', 'आगे क्या', 'अब क्या', 'आता काय', 'पुढे काय'} or bool(re.fullmatch(
        r'(?:what about|and what about)\s+.{1,160}|(?:explain|why|how)\s+(?:this|that|it|these|those)(?:\s+\w+){0,5}|(?:can i do that|is that allowed)', text))


def is_correction(question):
    return bool(re.match(r'\s*(?:actually\b|correction\b|i meant\b|to clarify\b|सुधार\b|दुरुस्ती\b)', question, re.I))


def new_product(question):
    return bool(re.search(r'\b(?:another|different|new)\s+(?:product|formulation|tea|tonic|cream)\b', question, re.I))


def acknowledgement(question):
    return normalized_text(question) in {'thanks','thank you','okay','ok','got it','धन्यवाद','ठीक है','ठीक आहे'}


def dialogue_language(question, requested='auto'):
    if requested != 'auto':
        return requested
    if any(word in question for word in ('आता','पुढे','आहे')):
        return 'mr'
    return 'hi' if re.search(r'[\u0900-\u097f]', question) else 'en'


def reference_message(language):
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
