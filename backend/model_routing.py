"""Small, auditable routing rules: no extra model call just to pick a model."""
import re


def question_difficulty(question: str, topics: list[str], personal: bool = False):
    q = question.casefold()
    reasons = []
    if len(topics) > 1:
        reasons.append('multiple_legal_topics')
    if personal:
        reasons.append('product_specific_application')
    if re.search(r'\b(compare|contrast|distinguish|difference|reconcile|interplay|automatically|necessarily|despite|even though|unless)\b', q):
        reasons.append('comparison_or_conditions')
    if re.search(r'\b(if|assuming|provided that|in that case)\b', q):
        reasons.append('conditional_reasoning')
    references = set(re.findall(r'\b(?:section|article|rule|regulation)\s+\d+[a-z]*(?:\s*\([a-z0-9]+\))*', q))
    if len(references) > 1:
        reasons.append('multiple_statutory_provisions')
    if q.count('?') > 1 or len(q.split()) > 70:
        reasons.append('multi_part_or_long_question')
    if len(re.findall(r'\b(who|which|when|why|how|what)\b', q)) >= 3:
        reasons.append('multi_part_question')
    return {'difficulty': 'complex' if reasons else 'normal',
            'preferred_provider': 'groq' if reasons else 'nvidia',
            'reasons': reasons or ['single_topic_explanation'], 'policy': 'difficulty_rules_v1'}


def select_providers(primary, secondary, decision, settings):
    original = [provider for provider in (primary, secondary) if provider is not None]
    # Test doubles and historical custom providers keep their explicit order.
    known = {provider.provider: provider for provider in original
             if isinstance(getattr(provider, 'provider', None), str) and provider.provider in ('groq', 'nvidia')}
    if not known:
        return original
    order = [decision['preferred_provider'], 'nvidia' if decision['preferred_provider'] == 'groq' else 'groq']
    return [known[name] for name in order if name in known and getattr(settings, name + '_api_key')]
