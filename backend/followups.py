"""Resolve small conversational references without another model request."""
import re


def is_followup(question):
    text = re.sub(r'[?!.,]+$', '', question.strip().casefold()).strip()
    return text in {'so now', 'now what', 'what now', 'what next', 'so what next', 'next steps',
        'what should i do next', 'what do i do now', 'and then', 'continue', 'tell me more',
        'explain more', 'why', 'how', 'तो अब', 'आगे क्या', 'अब क्या', 'आता काय', 'पुढे काय'}


def contextual_question(previous, followup):
    # Preserve the whole preceding question, including its negations and dates.
    if not previous or len(previous) > 2200:
        return None
    return (previous + '\nFollow-up request: ' + followup +
        '\nUse the preceding user question as context only. Retrieve fresh official evidence. '
        'For a next-step request, prioritize practical source-backed checks and unresolved decisions; do not imply approval.')
