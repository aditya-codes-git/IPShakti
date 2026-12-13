"""Explain dated definitions during short intake without deciding eligibility."""
from hashlib import sha256
import logging
import re

from .corpus_profiles import PHASE1_RELEASE
from .models import VerifiedClaim
from .verification import verify
from .generation_recovery import ProviderRefusal, GenerationBudgetExceeded

FSSAI = 'https://stg-old.fssai.gov.in/upload/notifications/2022/05/62789a20b54bdGazette_Notification_Ayurveda_Aahara_09_05_2022.pdf'
AYUSH = 'https://ayush.gov.in/assets/pdf/quality_standards/Drugs-and-Cosmetics-Act-Rules.pdf'

# Pin full source passages and excerpt boundaries for the extractive fallback.
# These references never supply a generated answer or determine eligibility.
READINGS = {
    'Regulation 2': (FSSAI, '4abdb41ceccdd40457c37ee013a268fc1ff6bca600ae5ad31a2285cdf09772da',
        '(b)', ' Explanation 1.'),
    'Regulation 3': (FSSAI, 'd298a534925066f990d50ced9a21501ac8007d1a06f4b37b489b2345a55d7cff',
        '(1)', ' (2)'),
    'Regulation 8': (FSSAI, '79dc40b04f45847df24b9d9ac4c16b94aa48bd970715c87c7ec2230272258976',
        '', None),
    'Section 3(a)': (AYUSH, '364dd0a4ff47e89fb32064c324a43cb74be43b165b597a288572f7680811dd21',
        '', None),
    'Section 3(h)(i)': (AYUSH, 'f1187673707df789cd8536639f982044324475a4b2febda385d7aa259b720901',
        '', None),
}


def food_reply(text, state):
    if not (state.get('compact') and state.get('focus') == 'product' and state.get('route') == 'food'):
        return
    clean = ' '.join(text.lower().replace('’', "'").split()).rstrip('.!')
    for value, pattern in (
        ('cooking', r"(?:(?:i|we) use it for |it's for |for )?(?:everyday )?cooking(?: oil)?"),
        ('supplement', r"(?:(?:i|we) (?:sell|take) it as |it's |as )?(?:a )?(?:dietary |food |health )?supplement"),
        ('recipe', r"(?:it follows |based on )?(?:a |an )?(?:traditional|ayurvedic|book) recipe"),
    ):
        if re.fullmatch(pattern, clean):
            return {'food_type': value}


def overview(plan):
    facts = plan['facts']
    use = facts.get('intended_use')
    if use == 'food':
        if facts.get('therapeutic_claims') == 'yes':
            return ('You described a food with a disease claim. That combination needs review. '
                    'What exact words would you use on the label?', ['Regulation 8'])
        if plan['route'] == 'food':
            next_step = {
                'cooking':'For cooking, the ingredients are the next clue. What is the base ingredient, and which herbs are added?',
                'supplement':'You described a supplement. What serving size and purpose will the label give?',
                'recipe':'Which book and recipe did you follow, and did you change the preparation method?',
            }.get(facts.get('food_type'), 'How will people use it — for everyday cooking, as a supplement, or as part of a traditional recipe?')
            return ('Food is the best starting point because you intend it for consumption without disease claims. '
                    'I can’t yet tell whether it qualifies as Ayurveda Aahara. '+next_step,
                    ['Regulation 2','Regulation 3'])
        return ('You described a food. The label wording is still unclear. What will the label say?', [])
    if use == 'medicine' and plan['route'] in ('classical','proprietary','new_drug'):
        prompt = {'classical':'Which book and edition give the formula and preparation method?',
                  'proprietary':'What changed from the published recipe — the ingredients, method or intended use?',
                  'new_drug':'A new recipe alone does not settle the drug category. Are all ingredients listed in the source books?'}
        return ('You described a medicinal use. '+prompt[plan['route']], ['Section 3(a)','Section 3(h)(i)'])
    if use == 'cosmetic':
        return ('You described a cosmetic use. I need the intended effect to narrow that down. '
                'What will you tell customers the product does?', [])
    if use == 'research':
        return ('You described research use. What are you studying, and do you intend to sell the product later?', [])
    return ('I need more detail to narrow the category. How would someone use the product in daily life?', [])


def explain(service, request, answer, plan, subject):
    """Snapshot orientation only. Strict channels use sealed clauses exclusively."""
    if service.settings.knowledge_channel or request.jurisdiction != 'India':
        return
    message, refs = overview(plan)
    answer.message = message + ' I could not verify the applicable rules from the available sources.'
    if not refs or service.settings.corpus_release != PHASE1_RELEASE or not service.settings.knowledge_enabled:
        return
    topic = 'food' if refs[0].startswith('Regulation') else 'ayush'
    answer.retrieval.update(mode='lexical', requested=refs)
    try:
        rows = service.repository.search_lexical(' '.join(refs), 'India', topic, request.legal_as_of)
        matches = {}
        for row in rows:
            key = row.locator.split(' · ')[0]
            if key not in refs or row.jurisdiction != 'India':
                continue
            url, digest, start, stop = READINGS[key]
            if row.url != url or sha256(row.text.encode()).hexdigest() != digest:
                continue
            quote = row.text[row.text.index(start):row.text.index(stop) if stop else None]
            matches[key] = (row, VerifiedClaim(text=quote, evidence_ids=[row.id], supporting_quote=quote))
        if not matches or not service.repository.evidence_still_eligible(
                {e.id for e, _ in matches.values()}, request.legal_as_of):
            return
    except Exception:
        logging.getLogger(__name__).warning('Product reference lookup unavailable')
        answer.retrieval['failure_stage'] = 'product_reference'
        return
    evidence = [matches[k][0] for k in refs if k in matches]
    question = (subject[:1100] + '\nUser-reported details: ' + str(answer.facts_used.model_dump())
                + '\nPresentation: ' + str(plan['facts'].get('food_type','unknown'))
                + '\nExplain the relevant distinction in plain language. Address only the supplied evidence. '
                  'Do not decide eligibility. Preserve exclusions, dates and uncertainty.')
    answer.routing['attempts'] = []
    generator = service.generator
    try:
        draft = generator.generate(question, answer.facts_used, request.jurisdiction, evidence)
        claims, _ = verify(draft, evidence)
        if claims and service._audit(generator, [generator, service.fallback_generator], claims, evidence,
                                     answer.routing, question=question):
            answer.claims = claims
    except (ProviderRefusal, GenerationBudgetExceeded):
        return
    except Exception as exc:
        logging.getLogger(__name__).warning('Product synthesis unavailable: %s', type(exc).__name__)
    if not answer.claims:
        # The source text stays verbatim if no verified explanation is available.
        answer.claims = [matches[k][1] for k in refs if k in matches]
        answer.routing['extractive'] = True
        message += ' I could only verify the following original excerpts.'
    used = {key for claim in answer.claims for key in claim.evidence_ids}
    try:
        if not service.repository.evidence_still_eligible(used,request.legal_as_of):
            answer.claims.clear()
            return
    except Exception:
        answer.claims.clear()
        answer.retrieval['failure_stage'] = 'eligibility_recheck'
        return
    answer.evidence = [item for item in evidence if item.id in used]
    answer.status = 'answered'
    answer.message = message
    answer.evidence_status = 'Dated source excerpts. Product eligibility remains unconfirmed.'
    answer.limitations = ['Later amendments and individual eligibility have not been verified.']
