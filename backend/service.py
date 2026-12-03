import logging
import uuid
from contextlib import ExitStack
from datetime import datetime, timezone
import httpx

from .classification import classify, needs_product_facts, route
from .config import Settings
from .models import ChatRequest, ChatResponse, NextStep
from .verification import verify
from .usage import UsageLimitError
from .generation import Generator

logger = logging.getLogger(__name__)

PORTALS = {
    'patent': [NextStep(label='IP India · official patent search entry point', url='https://www.ipindia.gov.in/pages/patents/learn/public-search'),
               NextStep(label='CSIR · TKDL information and access', url='https://www.csir.res.in/en/documents/tkdl')],
    'pct': [NextStep(label='WIPO · PCT legal texts and applicant guidance', url='https://www.wipo.int/en/web/pct-system/texts/index')],
    'ayush': [NextStep(label='Ministry of Ayush · official portal', url='https://ayush.gov.in/')],
    'food': [NextStep(label='FSSAI · official portal', url='https://www.fssai.gov.in/')],
    'biodiversity': [NextStep(label='NBA · official FAQs', url='https://www.nbaindia.nic.in/about-us/faqs?page=0')],
}

TOPIC_LIMITS = {
    'ayush': 'AYUSH coverage is limited to selected definitions in a compilation through December 2016. This is not a complete current-law or licensing check.',
    'food': 'FSSAI coverage is limited to the Ayurveda Aahara definition in the 1 September 2025 order. Recipes, eligibility, claims, labels and licensing requirements have not been checked.',
    'biodiversity': 'NBA coverage explains only the core objectives in FAQ 2. ABS approvals, exemptions, rates and product-specific obligations are not covered.',
}


class ChatService:
    def __init__(self, settings: Settings, repository, embedder, generator, fallback_generator=None):
        self.settings, self.repository, self.embedder, self.generator = settings, repository, embedder, generator
        self.fallback_generator = fallback_generator
        self.last_successful_answer_at = None

    def chat(self, request: ChatRequest) -> ChatResponse:
        classification = classify(request.facts)
        base = dict(jurisdiction=request.jurisdiction, classification=classification,
                    corpus_release=self.settings.corpus_release, request_id=str(uuid.uuid4()))
        topic = route(request.question, request.jurisdiction)
        if topic == 'unsupported':
            return ChatResponse(**base, status='abstained', message='This question is outside the checked POC coverage.',
                                limitations=['Current coverage: selected Indian patent and PCT provisions, AYUSH drug definitions, FSSAI Ayurveda Aahara definition and NBA biodiversity objectives. Licensing, ABS decisions, fees, export approvals and medical advice are not enabled.'])
        if needs_product_facts(request.question) and classification.missing_fields:
            return ChatResponse(**base, status='clarification', message='A little more product context is needed before product-specific guidance.',
                                limitations=['Select the requested product facts below. Do not disclose a confidential formula.'])
        if not self.settings.database_url or not (self.settings.groq_api_key or self.settings.gemini_api_key) or not self.settings.embedding_revision:
            return ChatResponse(**base, status='unavailable', message='The live answer pipeline is not configured yet.',
                                limitations=['The database, pinned embedding model and an answer provider must be connected before source-backed answers are available.'])
        evidence = []
        reservation = ExitStack()
        try:
            query = request.question + ' ' + classification.category if needs_product_facts(request.question) else request.question
            vector = self.embedder.encode([query])[0]
            evidence = self.repository.search(query, vector, request.jurisdiction, topic)
            if not evidence:
                return ChatResponse(**base, status='abstained', message='No suitable evidence was retrieved for this question.',
                                    limitations=['The limited corpus cannot support an answer. Try a covered question or consult an IP facilitator.'])
            providers = [self.generator] + ([self.fallback_generator] if self.fallback_generator is not None else [])
            trimmed_evidence = False
            if isinstance(self.generator, Generator):
                while len(evidence) > 1 and self.generator.answer_estimate(request.question, request.facts, request.jurisdiction, evidence) > self.settings.groq_tokens_per_minute:
                    evidence = evidence[:-1]
                    trimmed_evidence = True
            if isinstance(self.generator, Generator):
                reservation.enter_context(self.generator.answer_budget(request.question, request.facts, request.jurisdiction, evidence))
            for index, generator in enumerate(providers):
                has_fallback = index + 1 < len(providers)
                try:
                    generated = generator.generate(request.question, request.facts, request.jurisdiction, evidence)
                    if trimmed_evidence:
                        generated.limitations.append('Only the highest-ranked retrieved passages were included to fit the shared API budget.')
                    if topic in TOPIC_LIMITS:
                        generated.limitations.append(TOPIC_LIMITS[topic])
                    claims, errors = verify(generated, evidence)
                    if claims and not generator.check_support(claims, evidence):
                        claims = []
                        errors.append('A separate model-assisted check could not establish support for every claim.')
                    if claims or not has_fallback:
                        break
                    logger.info('answer_fallback request_id=%s reason=verification_or_abstention', base['request_id'])
                except Exception as exc:
                    if isinstance(exc, UsageLimitError):
                        raise
                    if not has_fallback:
                        raise
                    logger.info('answer_fallback request_id=%s reason=provider_failure exception_type=%s',
                                base['request_id'], type(exc).__name__)
            if not claims:
                return ChatResponse(**base, status='abstained', message='An adequately supported answer could not be produced.',
                                    evidence=evidence, limitations=errors + generated.limitations)
            used = {i for c in claims for i in c.evidence_ids}
            self.last_successful_answer_at = datetime.now(timezone.utc).isoformat()
            return ChatResponse(**base, status='answered', message='Source-backed orientation for your selected jurisdiction.',
                                claims=claims, evidence=[e for e in evidence if e.id in used],
                                limitations=generated.limitations + ['Citation IDs and quoted passages were checked automatically, followed by a fallible model-assisted support check. Legal interpretation and completeness still require independent review.'],
                                next_steps=PORTALS[topic], evidence_status='Partial · limited source snapshot')
        except Exception as exc:
            if isinstance(exc, UsageLimitError):
                return ChatResponse(**base, status='unavailable', evidence=evidence,
                                    message=str(exc),
                                    limitations=['No generated answer is shown. The shared provider budget limits requests across all users.'])
            # Never log query text, API response bodies, DSNs, or exception messages containing secrets.
            status = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None
            provider_code = None
            provider_reason = None
            if isinstance(exc, httpx.HTTPStatusError):
                try:
                    provider_error = exc.response.json().get('error', {})
                    provider_code = provider_error.get('status')
                    provider_message = str(provider_error.get('message', '')).lower()
                    if 'location' in provider_message or 'region' in provider_message or 'country' in provider_message:
                        provider_reason = 'location'
                    elif 'billing' in provider_message or 'payment' in provider_message:
                        provider_reason = 'billing'
                    elif 'quota' in provider_message or 'rate limit' in provider_message:
                        provider_reason = 'quota'
                    elif 'api key' in provider_message or 'permission' in provider_message:
                        provider_reason = 'credentials'
                except ValueError:
                    pass
            logger.warning('answer_pipeline_failed request_id=%s exception_type=%s http_status=%s provider_code=%s provider_reason=%s',
                           base['request_id'], type(exc).__name__, status, provider_code, provider_reason)
            message = ('The answer model is temporarily unavailable. You can inspect the retrieved source passages below; no generated explanation is being shown.'
                       if evidence else 'The evidence service could not complete this request.')
            return ChatResponse(**base, status='unavailable', message=message, evidence=evidence,
                                limitations=['No generated legal answer is being shown. Retrieved passages alone do not establish how the law applies to your product. Retry shortly; use the request ID when reporting a problem.'])
        finally:
            reservation.close()
