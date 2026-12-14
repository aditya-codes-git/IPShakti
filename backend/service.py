from .telemetry import observed
import logging
import json
import uuid
import time
from datetime import datetime, timezone
import httpx
from psycopg import OperationalError
from psycopg_pool import PoolTimeout, TooManyRequests

from .classification import classify, needs_product_facts, route_topics, asks_legal_relationship
from .corpus_profiles import PHASE1_RELEASE, PHASE1_LIMITS
from .config import Settings
from .models import ChatRequest, ChatResponse, NextStep, ProductFacts
from .verification import verify
from .languages import LanguageSupport, static_message
from .model_routing import question_difficulty, select_providers
from .generation_recovery import bounded_answer, ProviderRefusal, PresentationError, GenerationBudgetExceeded, AuditUnavailable, pause_for_retry, failure_kind, retry_delay
from .generation import Generator
from .question_planning import plan_issues, stated_facts, select_issue_evidence, issue_query
from .answer_coverage import claim_key, issue_coverage, ordered_claims
from .answer_policy import Scope, enforce_packet

logger = logging.getLogger(__name__)
retrieval_logger = logging.getLogger('uvicorn.error')


def is_capacity_error(exc):
    return isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code in (429, 503, 529)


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
    def __init__(self, settings: Settings, repository, embedder, generator, fallback_generator=None, fallback_only_capacity=False):
        self.settings, self.repository, self.embedder, self.generator = settings, repository, embedder, generator
        self.fallback_only_capacity = fallback_only_capacity
        self.fallback_generator = fallback_generator
        self.last_successful_answer_at = None
        self.languages = LanguageSupport(settings)

    def _audit(self, generator, providers, claims, evidence, routing, *, feedback=None, report=None, stage='support_check', question=None):
        """Recover an unavailable audit without throwing away its verified draft.

        A valid rejection is final for that draft. Only transport/schema failures
        may try a different verifier; a safety refusal never switches providers.
        """
        if not isinstance(generator, Generator):
            return generator.check_support(claims, evidence)
        others = [p for p in providers if p is not generator and isinstance(p, Generator)]
        # Keep Groq for complex drafting; use NVIDIA for atomic source audits
        # first, avoiding a second large Groq request against the same TPM quota.
        candidates = others + [generator] if generator.provider == 'groq' else [generator] + others
        failures = []

        def check(provider, retry=False):
            diagnostic = {'provider': provider.provider, 'stage': stage, 'attempt': 2 if retry else 1}
            routing['attempts'].append(diagnostic)
            try:
                local_feedback, local_report = [], {}
                supported = provider.check_support(claims, evidence, feedback=local_feedback, report=local_report, question=question)
                # A malformed partition is an invalid audit, not a semantic veto.
                if not local_report:
                    raise ValueError('Support audit did not partition the claims.')
                if feedback is not None:
                    feedback.extend(local_feedback)
                if report is not None:
                    report.update(local_report)
                diagnostic['outcome'] = 'accepted' if supported else 'verification_failed'
                for field in ('relevance_errors','scope_errors'):
                    if local_report.get(field):
                        diagnostic[field]=local_report[field]
                routing['verification_provider'] = provider.provider
                return supported
            except (ProviderRefusal, GenerationBudgetExceeded) as error:
                diagnostic['outcome'] = 'provider_refusal' if isinstance(error, ProviderRefusal) else 'request_budget_exhausted'
                raise
            except (httpx.HTTPError, ValueError) as error:
                diagnostic['outcome'] = failure_kind(error)
                if isinstance(error, httpx.HTTPStatusError):
                    diagnostic['http_status'] = error.response.status_code
                raise

        for provider in candidates:
            try:
                return check(provider)
            except (ProviderRefusal, GenerationBudgetExceeded):
                raise
            except (httpx.HTTPError, ValueError) as error:
                failures.append((provider, error))
        # One short transient retry after both verifiers failed, respecting
        # Retry-After and the shared request deadline/call/wait budget.
        for provider, error in failures:
            if pause_for_retry(error):
                try:
                    return check(provider, retry=True)
                except (ProviderRefusal, GenerationBudgetExceeded):
                    raise
                except (httpx.HTTPError, ValueError) as final_error:
                    raise AuditUnavailable(final_error) from final_error
        raise AuditUnavailable(failures[-1][1]) from failures[-1][1]

    @bounded_answer
    def respond(self, request, rows):
        from .dialogue import respond
        return respond(self, request, rows)

    def _recheck_package(self, result, request):
        if self.settings.knowledge_channel and result.evidence:
            manifest = result.retrieval.get('manifest')
            try:
                eligible = manifest and self.repository.evidence_still_eligible(
                    {e.id for e in result.evidence},request.legal_as_of,manifest=manifest)
            except Exception:
                retrieval_logger.warning('reviewed_package_recheck_failed request_id=%s',result.request_id)
                eligible = False
            if not eligible:
                return ChatResponse(status='abstained', jurisdiction=request.jurisdiction,
                    classification=classify(ProductFacts()), request_id=result.request_id,
                    corpus_release=self.settings.corpus_release, message='The reviewed package changed. Please retry.')
        return result

    @observed('answer_pipeline')
    @bounded_answer
    def chat(self, request: ChatRequest, *, resolved=False, context_topics=(), skip_fact_form=False, subject_question=None, planned_topics=(), user_query=None, objective='other', uncovered=()) -> ChatResponse:
        from .followups import is_followup, acknowledgement, reference_message, dialogue_language
        if not resolved and acknowledgement(request.question):
            return ChatResponse(status='answered', message='You’re welcome. Ask a follow-up whenever you’re ready.',
                jurisdiction=request.jurisdiction, classification=classify(ProductFacts()),
                corpus_release=self.settings.corpus_release, request_id=str(uuid.uuid4()), routing={'question_intent':'acknowledgement'})
        if not resolved and is_followup(request.question):
            # The standalone endpoint has no trusted conversation history. Never send
            # an unresolved conversational reference through the legal scope classifier.
            language = dialogue_language(request.question, request.language)
            return ChatResponse(status='abstained', message=reference_message(language), language=language,
                jurisdiction=request.jurisdiction, classification=classify(request.facts),
                corpus_release=self.settings.corpus_release, request_id=str(uuid.uuid4()),
                routing={'context_policy':'conversation_v2','followup_status':'needs_reference'})
        if request.legal_as_of and request.label is not None:
            return ChatResponse(status='abstained',message='Date-specific packaging review is not enabled. Ask a direct legal-date question instead.',
                jurisdiction=request.jurisdiction,classification=classify(request.facts),
                corpus_release=self.settings.corpus_release,request_id=str(uuid.uuid4()))
        if request.legal_as_of and not self.settings.knowledge_enabled:
            return ChatResponse(status='abstained',message='Date-reviewed retrieval is not enabled for this environment.',
                jurisdiction=request.jurisdiction,classification=classify(request.facts),
                corpus_release=self.settings.corpus_release,request_id=str(uuid.uuid4()))
        if request.label is not None and not getattr(self.settings, 'feature_label_review', True):
            return ChatResponse(status='unavailable', message='Packaging review is temporarily disabled.',
                jurisdiction=request.jurisdiction, classification=classify(request.facts),
                corpus_release=self.settings.corpus_release, request_id=str(uuid.uuid4()))
        if request.label is not None:
            from .label_review import review_label
            return self._recheck_package(enforce_packet(review_label(self, request), request.jurisdiction), request)
        try:
            question, input_language, output_language = self.languages.normalize(request.question, request.language)
            normalized_subject=self.languages.normalize(subject_question,request.language)[0] if subject_question is not None else None
        except Exception as exc:
            target = request.language if request.language != 'auto' else 'en'
            logger.warning('question_normalization_failed exception_type=%s', type(exc).__name__)
            return ChatResponse(status='unavailable', message=static_message('unavailable', target) or 'The question could not be translated safely. Please retry or ask in English.',
                language=target, language_status='normalization_unavailable', jurisdiction=request.jurisdiction,
                classification=classify(ProductFacts()), corpus_release=self.settings.corpus_release, request_id=str(uuid.uuid4()))
        normalized = request.model_copy(update={'question': question})
        answer = self._chat(normalized, semantic_question=request.question if input_language != 'en' else None,
                            context_topics=context_topics if resolved else (), skip_fact_form=skip_fact_form if resolved else False,
                            subject_question=normalized_subject if resolved else None,
                            planned_topics=planned_topics if resolved else (),
                            user_query=user_query if resolved else None,
                            objective=objective if resolved else 'other', uncovered=uncovered if resolved else ())
        answer.routing.update({'input_language': input_language, 'requested_language': output_language})
        if answer.routing.get('question_intent') == 'scope_switch':
            return Scope(request.jurisdiction).switch(self.settings.corpus_release,output_language)
        result = self.languages.localize(answer, output_language)
        result = self._recheck_package(result, request)
        retrieval_logger.info('answer_recovery_complete request_id=%s status=%s attempts=%s',
            result.request_id, result.status, json.dumps(result.routing.get('attempts', []), separators=(',', ':')))
        retrieval_logger.info('answer_routing_complete request_id=%s difficulty=%s preferred=%s used=%s language=%s language_status=%s',
            result.request_id, result.routing.get('difficulty'), result.routing.get('preferred_provider'), result.routing.get('used_provider'), result.language, result.language_status)
        return enforce_packet(result, request.jurisdiction)

    def _chat(self, request: ChatRequest, semantic_question: str | None = None, context_topics=(), skip_fact_form=False, subject_question=None, planned_topics=(), user_query=None, objective='other', uncovered=()) -> ChatResponse:
        expanded = self.settings.corpus_release == PHASE1_RELEASE
        planned = expanded and self.settings.retrieval_policy == 'issues_v1'
        intent_question=subject_question if subject_question is not None else request.question
        scope = Scope(request.jurisdiction)
        if scope.conflict(intent_question):
            return scope.switch(self.settings.corpus_release)
        if subject_question is not None:
            semantic_question=subject_question
        from .assessment import category_request, assessment_brief
        personal = (needs_product_facts(intent_question) or category_request(intent_question)
                    and any(value != 'unknown' for value in request.facts.model_dump().values())) and not (expanded and asks_legal_relationship(intent_question))
        facts = request.facts if personal or not expanded else ProductFacts()
        fact_notes = []
        if planned and personal and subject_question is None:
            facts, fact_notes = stated_facts(request.question, facts)
            if fact_notes and semantic_question:
                fact_notes.append('These details were interpreted from the translated question; correct them if the translation changed your intent.')
        classification = classify(facts)
        base = dict(jurisdiction=request.jurisdiction, classification=classification,
                    corpus_release=self.settings.corpus_release, request_id=str(uuid.uuid4()),
                    retrieval={'mode': 'not_run'})
        topics = route_topics(intent_question, request.jurisdiction, expanded, context_topics=context_topics, facts=facts)
        if planned and planned_topics:
            from .classification import excluded_request
            allowed = not excluded_request(user_query or request.question) and not excluded_request(intent_question)
            if scope.conflict(request.question):
                return scope.switch(self.settings.corpus_release)
            topics = list(dict.fromkeys(planned_topics)) if allowed else []
        if any(not scope.permits(topic) for topic in topics):
            return scope.switch(self.settings.corpus_release)
        recipe_catalog = self.settings.knowledge_enabled and self.settings.knowledge_extra_release.startswith('knowledge-aahara-')
        issues, deferred = plan_issues(intent_question, topics, recipe_catalog=recipe_catalog, facts=facts,
                                       objective=objective, original=user_query) if planned else ([], [])
        if planned:
            base.update(facts_used=facts, fact_notes=fact_notes)
            base['retrieval']['policy'] = 'issues_v1'
            if deferred and not issues:
                return ChatResponse(**base, status='abstained',
                    message='Please name the instrument for the requested provision so I can check the correct source.',
                    coverage=issue_coverage([], [], [], {}, deferred))
        base['routing'] = {**question_difficulty(intent_question, topics, personal), 'used_provider': None, 'capacity_fallback': False}
        brief = assessment_brief(intent_question, facts)
        if brief is not None:
            base['routing']['assessment'] = brief
        if base['routing']['difficulty'] == 'complex':
            from .progress import publish
            publish('complex_research')
        # Patent-rule explanations do not require a marketed-product classification.
        # Only explicit route/classification requests need the corresponding form.
        from re import search, I
        classification_requested = bool(search(r'\b(?:classify|classification|which category|what category|which regulatory route|what regulatory route)\b', intent_question, I))
        base['routing']['question_intent'] = 'product_classification' if classification_requested else 'legal_explanation'
        if not topics:
            return ChatResponse(**base, status='abstained', message='I couldn’t establish a verified answer for that specific point from the available sources. Please narrow the question or identify the rule or decision you want to check.',
                                limitations=([*PHASE1_LIMITS.values(), 'Individual approval, exemption and eligibility decisions, current fees, export approvals and medical advice are not enabled.'] if expanded else
                                ['Current coverage: selected Indian patent and PCT provisions, AYUSH drug definitions, FSSAI Ayurveda Aahara definition and NBA biodiversity objectives. Licensing, ABS decisions, fees, export approvals and medical advice are not enabled.']))
        if not skip_fact_form and personal and classification.missing_fields and not (planned and ('food' in topics or not classification_requested)):
            return ChatResponse(**base, status='clarification', message='A little more product context is needed before product-specific guidance.',
                                limitations=['Select the requested product facts below. Do not disclose a confidential formula.'])
        if not self.settings.database_url or not (self.settings.groq_api_key or self.settings.nvidia_api_key or self.settings.gemini_api_key) or not self.settings.embedding_revision:
            return ChatResponse(**base, status='unavailable', message='The live answer pipeline is not configured yet.',
                                limitations=['The database, pinned embedding model and an answer provider must be connected before source-backed answers are available.'])
        evidence = []
        try:
            query = intent_question + ' ' + classification.category if personal else intent_question
            started = time.monotonic()
            fallback_reason = None
            queries = [issue_query(issue, intent_question) for issue in issues] if planned else [query]
            from .question_planning import requested_references
            if planned and user_query and user_query!=intent_question:
                # Preserve user vocabulary alongside planner expansions. Never
                # append to exact provision lookups or introduce new locators.
                if not requested_references(user_query):
                    queries=[q if issue.requested else q+'\n'+user_query
                             for q,issue in zip(queries,issues)]
            semantic_queries = [(semantic_question + '\n' + issue.focus) if semantic_question else text
                                for issue, text in zip(issues, queries)] if planned else [semantic_question or query]
            # Keep one independent search lane per open topic. A predicted legal
            # objective must not replace the user's semantic query with a locator.
            direct = {}
            if planned and user_query and not requested_references(user_query):
                for issue in issues:
                    if not issue.requested and not issue.anchors and issue.focus != user_query:
                        direct.setdefault(issue.topic, user_query)
            try:
                from .question_planning import REFERENCE
                exact_only = (self.settings.exact_lookup_without_embedding and planned
                              and bool(queries) and all(REFERENCE.fullmatch(q) for q in queries))
                vectors = [None] * len(queries) if exact_only else self.embedder.encode(
                    semantic_queries + ([user_query] if direct else []))
                raw_vector = vectors.pop() if direct else None
                if len(vectors) != len(semantic_queries):
                    raise ValueError('Embedding batch did not match planned queries.')
                vector = vectors[0]
            except Exception as exc:
                if self.settings.embedding_backend != 'cloudflare':
                    raise
                vector = None
                raw_vector = None
                vectors = [None] * len(queries)
                status = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None
                fallback_reason = ('rate_limit_or_quota' if status == 429 else
                                   'timeout' if isinstance(exc, httpx.TimeoutException) else
                                   'authentication' if status in (401, 403) else 'embedding_unavailable')
                retrieval_logger.warning('retrieval_fallback request_id=%s provider=cloudflare model=%s reason=%s http_status=%s',
                                         base['request_id'], self.settings.embedding_model, fallback_reason, status)
            date_options={'legal_as_of':request.legal_as_of} if request.legal_as_of else {}
            groups = [self.repository.search(text, embedding, scope.jurisdiction, issue.topic, **date_options)
                      for issue, text, embedding in zip(issues, queries, vectors)] if planned else [self.repository.search(query, vector,
                      scope.jurisdiction, topic,**date_options)
                      for topic in topics]
            if direct:
                from .question_planning import merge_rankings
                raw = {topic:self.repository.search(text, raw_vector, scope.jurisdiction, topic, **date_options)
                       for topic,text in direct.items()}
                groups = [(merge_rankings(group,raw[issue.topic]) if len(set(topics))>1
                           else merge_rankings(raw[issue.topic],group))
                          if issue.topic in raw and not issue.requested and not issue.anchors else group
                          for issue,group in zip(issues,groups)]
            if any(source.jurisdiction != scope.jurisdiction for group in groups for source in group):
                return ChatResponse(**base, status='abstained', message='The returned sources did not match the selected jurisdiction.')
            if recipe_catalog:
                from .question_planning import recipe_requested
                groups = [[row for row in group if recipe_requested(row, intent_question)] for group in groups]
            # Reserve evidence space for each requested topic. SQL RRF ranks within each topic.
            evidence = []
            seen = set()
            for rank in range(0 if planned else 6):
                for group in groups:
                    if rank < len(group) and group[rank].id not in seen:
                        evidence.append(group[rank])
                        seen.add(group[rank].id)
                    if len(evidence) == 6:
                        break
                if len(evidence) == 6:
                    break
            issue_metadata, context_characters = [], 0
            if planned:
                # Retain complete passages. Never prune requested provisions or
                # cross-topic comparisons to fit the ordinary one-issue budget.
                if len(issues)==1 or len(set(topics))>1:
                    # Reserve each subject and keep the top distinct complete
                    # provisions. Do not truncate explicit or constrained lookups.
                    groups=[group if issue.anchors or issue.source_terms or issue.source_kinds
                            or issue.definition_term else group[:3] for issue,group in zip(issues,groups)]
                evidence, issue_metadata, context_characters = select_issue_evidence(issues, groups)
                base['coverage'] = issue_coverage(issues, issue_metadata, [], {}, deferred)
                primary = [i for i, issue in enumerate(issues) if issue.primary]
                if not any(issue_metadata[i]['evidence_ids'] for i in primary):
                    evidence = []
                    context_characters = 0
            mode = ('text_only' if vector is None else
                    'cloudflare_hybrid' if self.settings.embedding_backend == 'cloudflare' else 'local_hybrid')
            base['retrieval'] = {'mode': mode, 'embedding_model': self.settings.embedding_model if vector is not None else None,
                                 'dimensions': len(vector) if vector is not None else None,
                                 'passages': len(evidence), 'fallback_reason': fallback_reason,
                                 'latency_ms': round((time.monotonic() - started) * 1000), 'topics': topics,
                                 'keyword_language': 'en', 'cross_language_query': semantic_question is not None,
                                 'knowledge_scope':'date_reviewed' if request.legal_as_of else 'dated_snapshot',
                                 'legal_as_of':request.legal_as_of.isoformat() if request.legal_as_of else None}
            if planned:
                base['retrieval'].update(policy='issues_v1', scope_policy='single_layer_v1',
                                         exact_lookups=sum(issue.requested for issue in issues), embedding_skipped_for_exact=exact_only,
                                         issues=issue_metadata, context_characters=context_characters,
                                         context_limit=18000, passage_limit=8, deferred_issues=len(deferred))
            if self.settings.knowledge_channel and evidence:
                manifests = {e.provenance.get('manifest') for e in evidence}
                if len(manifests) != 1 or None in manifests:
                    return ChatResponse(**base,status='abstained',message='The reviewed package changed during retrieval.')
                base['retrieval'].update(manifest=manifests.pop(),knowledge_scope='reviewed_package')
            retrieval_logger.info('retrieval_complete request_id=%s mode=%s model=%s dimensions=%s passages=%s latency_ms=%s',
                                  base['request_id'], mode, base['retrieval']['embedding_model'],
                                  base['retrieval']['dimensions'], len(evidence), base['retrieval']['latency_ms'])
            if not evidence:
                missing_titles=[issue.title for issue in issues if issue.source_terms or issue.definition_term]
                gap_message=('The active search did not supply eligible source criteria for: '+', '.join(missing_titles)+'. This is an evidence-coverage gap; more product intake alone will not resolve it.'
                    if missing_titles else 'No suitable evidence was retrieved for this question.')
                return ChatResponse(**base, status='abstained',
                                    message=('No independently reviewed evidence is available for the requested legal date.' if request.legal_as_of else gap_message),
                                    limitations=['The limited corpus cannot support an answer. A missing reviewed version does not mean no legal rule exists.'])
            providers = select_providers(self.generator, self.fallback_generator, base['routing'], self.settings)
            if not providers:
                raise RuntimeError('No configured answer provider')
            fallback_reason = None
            base['routing']['attempts'] = []
            partial = False
            # Verify against the user's request. Only the saved conversation
            # wrapper can clarify its subject. Search expansions are not intent.
            audit_question = request.question if user_query else intent_question
            partial_candidate = []
            claim_assignments = {}
            for index, generator in enumerate(providers):
                provider = getattr(generator, 'provider', None)
                base['routing']['used_provider'] = provider if isinstance(provider, str) else 'custom'
                base['routing']['model'] = (self.settings.groq_model if provider == 'groq' else self.settings.nvidia_model if provider == 'nvidia' else None)
                base['routing']['capacity_fallback'] = fallback_reason == 'capacity'
                base['routing']['quality_escalation'] = fallback_reason == 'quality'
                has_fallback = index + 1 < len(providers)
                quality_escalation = (has_fallback and provider == 'nvidia' and getattr(providers[index + 1], 'provider', None) == 'groq')
                # Capacity-only is a legacy custom-adapter policy. Both production
                # providers recover from transport, configuration and invalid output.
                recovery = provider in ('groq', 'nvidia')
                try:
                    feedback = None
                    for attempt in range(2 if expanded else 1):
                        # A repair includes at least the last prompt. Preserve the
                        # verification contract and try the other configured writer
                        # when the advertised minute budget cannot fit that prompt.
                        from .generation_recovery import current_budget
                        budget=current_budget.get()
                        if (attempt and has_fallback and budget and provider=='groq'
                                and diagnostic.get('citation_errors') and not budget.fits_repeat(provider)):
                            base['routing']['repair_skipped']='insufficient_reported_tokens'
                            break
                        diagnostic = {'provider': base['routing']['used_provider'], 'attempt': attempt + 1, 'stage': 'generation'}
                        base['routing']['attempts'].append(diagnostic)
                        try:
                            options = {}
                            if feedback:
                                options['repair_feedback'] = feedback
                            if planned:
                                options['question_plan'] = issue_metadata
                                if uncovered:
                                    options['question_plan'] = [dict(item, unavailable_domains=list(uncovered))
                                                                for item in issue_metadata]
                            generated = generator.generate(request.question, facts, request.jurisdiction, evidence, **options)
                        except ProviderRefusal:
                            raise
                        except httpx.HTTPError as error:
                            diagnostic['outcome'] = failure_kind(error)
                            if isinstance(error, httpx.HTTPStatusError):
                                diagnostic['http_status'] = error.response.status_code
                            if recovery and not has_fallback and attempt == 0 and pause_for_retry(error):
                                continue
                            raise
                        except ValueError as error:
                            diagnostic['outcome'] = 'presentation_failed' if isinstance(error,PresentationError) else 'invalid_output'
                            if expanded and attempt == 0:
                                feedback = (error.feedback if isinstance(error,PresentationError) else
                                    ['The response did not match the required schema or source-span IDs. Return the required structure and only supplied IDs.'])
                                continue
                            raise
                        diagnostic['outcome'] = 'generated'
                        if planned:
                            for claim in generated.claims:
                                claim_assignments[claim_key(claim)] = getattr(claim, 'issue_ids', [])
                        claims, errors = verify(generated, evidence)
                        if errors and planned and not generated.abstain and isinstance(generator,Generator):
                            diagnostic['citation_errors']=len(errors)
                            # Independent issues may survive a failed sibling. Never
                            # detach caveats or conditions within the same issue.
                            if len(issues)>1:
                                from .verification import independent_groups
                                subset=independent_groups(generated,evidence,issue_metadata)
                                if len(subset)>len(partial_candidate):
                                    partial_candidate=subset
                        if planned and claims and attempt == 0:
                            # Use the existing single repair slot only when the omitted authority is in hand.
                            omitted = [item['requested_locator'] for item in issue_metadata
                                       if item['requested_locator'] and item['evidence_ids'] and not any(
                                           item['id'] in claim_assignments.get(claim_key(claim), ())
                                           and set(item['evidence_ids']).intersection(claim.evidence_ids)
                                           for claim in claims)]
                            missing_topics=[item['title'] for item in issue_metadata
                                            if item['evidence_ids'] and not any(
                                                item['id'] in claim_assignments.get(claim_key(claim), ())
                                                and set(item['evidence_ids']).intersection(claim.evidence_ids)
                                                for claim in claims)]
                            if missing_topics and not omitted and len(issues)>1:
                                # Keep the original for a fresh support check if repair fails.
                                if isinstance(generator,Generator) and not has_fallback and not partial_candidate:
                                    partial_candidate=claims
                                    diagnostic['outcome']='missing_issue'
                                    feedback=['Address these issues if supported, keeping the other points: '+', '.join(missing_topics)]
                                    claims=[]
                                    continue
                            if omitted:
                                diagnostic['outcome'] = 'missing_requested_provision'
                                feedback = ['Address each supported named provision before adding details. '
                                            'Check the supplied evidence for ' + ', '.join(omitted)
                                            + '. Keep the other supported points. Omit anything unsupported.']
                                claims = []
                                continue
                        support_rejected = False
                        support_feedback = []
                        support_report = {}
                        if claims:
                            supported = (self._audit(generator, providers, claims, evidence, base['routing'], feedback=support_feedback, report=support_report, question=audit_question)
                                         if isinstance(generator, Generator) else generator.check_support(claims, evidence))
                            if not supported:
                                subset = [claims[i] for i in support_report.get('supported', [])]
                                if len(subset) > len(partial_candidate):
                                    partial_candidate = subset
                                claims = []
                                support_rejected = True
                                errors.append('A separate model-assisted check could not establish support for every claim.')
                        diagnostic['outcome'] = 'accepted' if claims else 'abstained' if generated.abstain else 'verification_failed'
                        if claims or generated.abstain or (support_rejected and (has_fallback or not support_feedback)):
                            break
                        if not errors:
                            errors = ['The model returned no explanatory claims.']
                        feedback = support_feedback or errors
                        if expanded and attempt == 0:
                            logger.info('answer_citation_repair request_id=%s reason=quote_or_pinpoint_or_empty', base['request_id'])
                    if not claims and not has_fallback and partial_candidate:
                        if self._audit(generator, providers, partial_candidate, evidence, base['routing'], stage='partial_support_check', question=audit_question):
                            claims = partial_candidate
                            partial = True
                            # Do not re-display rejected legal assertions through
                            # model-written limitations attached to the full draft.
                            generated.limitations = []
                            base['routing']['attempts'][-1]['outcome'] = 'accepted_partial'
                    limits = PHASE1_LIMITS if expanded else TOPIC_LIMITS
                    # Model-written "limitations" can themselves invent law or
                    # misstate what was retrieved. Only checked claims and fixed
                    # application scope messages reach the user.
                    generated.limitations = []
                    for topic in topics:
                        if topic in limits:
                            generated.limitations.append(limits[topic])
                    if claims or not has_fallback or (self.fallback_only_capacity and not (recovery or quality_escalation)):
                        break
                    fallback_reason = 'quality'
                    logger.info('answer_fallback request_id=%s reason=verification_or_abstention', base['request_id'])
                except ProviderRefusal:
                    diagnostic['outcome'] = 'provider_refusal'
                    return ChatResponse(**base, status='abstained', evidence=evidence,
                        message='The answer provider declined this request. No generated explanation is shown.')
                except GenerationBudgetExceeded:
                    diagnostic['outcome'] = 'request_budget_exhausted'
                    raise
                except AuditUnavailable:
                    diagnostic['outcome'] = 'draft_not_verified'
                    raise
                except Exception as exc:
                    diagnostic['outcome'] = ('presentation_failed' if isinstance(exc,PresentationError) else 'capacity' if is_capacity_error(exc) else 'invalid_output' if isinstance(exc, ValueError) else 'provider_error')
                    if isinstance(exc, httpx.HTTPStatusError):
                        diagnostic['http_status'] = exc.response.status_code
                    quality_error = quality_escalation and isinstance(exc, ValueError)
                    recoverable = recovery and isinstance(exc, (httpx.HTTPError, ValueError))
                    if not has_fallback or (self.fallback_only_capacity and not (recoverable or is_capacity_error(exc) or quality_error)):
                        raise
                    fallback_reason = 'capacity' if is_capacity_error(exc) else 'quality' if isinstance(exc, ValueError) else 'provider_error'
                    logger.info('answer_fallback request_id=%s reason=provider_failure exception_type=%s',
                                base['request_id'], type(exc).__name__)
            if not claims:
                return ChatResponse(**base, status='abstained', message='An adequately supported answer could not be produced.',
                                    evidence=evidence, limitations=errors + generated.limitations)
            if planned:
                claims=ordered_claims(issues,claims,claim_assignments)
            from .verification import addresses_request
            if planned_topics and not addresses_request(user_query or intent_question,claims,evidence):
                return ChatResponse(**base,status='abstained',
                    message='The passages I found do not address the specific point you asked about.')
            used = {i for c in claims for i in c.evidence_ids}
            # Reviews may change while the model is generating. Never show a
            # successful explanation backed by evidence that was just revoked.
            pin = {'manifest':base['retrieval']['manifest']} if self.settings.knowledge_channel else {}
            if self.settings.knowledge_enabled and not self.repository.evidence_still_eligible(used,request.legal_as_of,**pin):
                return ChatResponse(**base,status='abstained',message='Source review status changed while this answer was being prepared. Please retry.',
                    limitations=['No generated explanation is shown because its evidence is no longer eligible.'])
            support_partial = partial
            if planned:
                base['coverage'] = issue_coverage(issues, issue_metadata, claims, claim_assignments, deferred, evidence=evidence)
                if not any(base['coverage'][i].claim_indices for i in primary):
                    return ChatResponse(**base, status='abstained',
                        message='No verified explanation addressed the main question.', evidence=evidence)
                partial = partial or any(issue.status != 'supported_points' for issue in base['coverage'])
            self.last_successful_answer_at = datetime.now(timezone.utc).isoformat()
            base['routing']['answer_completeness'] = 'partial_verified' if partial else 'not_independently_assessed'
            from .languages import PARTIAL_NOTICE
            return ChatResponse(**base, status='answered', message=(PARTIAL_NOTICE if partial else 'Source-backed orientation for your selected jurisdiction.'),
                                claims=claims, evidence=[e for e in evidence if e.id in used],
                                limitations=(['Unverified portions were omitted after bounded recovery. This response does not answer every part of the question.'] if support_partial else ['Issue coverage notes identify unresolved product decisions or checks. This is not a complete compliance clearance.'] if partial else []) + generated.limitations + ['Citation IDs and quoted passages were checked automatically, followed by a fallible model-assisted support check. Legal interpretation and completeness still require independent review.'],
                                next_steps=list({step.url: step for topic in topics for step in PORTALS.get(topic,())}.values()),
                                evidence_status='Partial · dated source snapshots' if expanded else 'Partial · limited source snapshot')
        except Exception as exc:
            if isinstance(exc,(OperationalError,PoolTimeout,TooManyRequests)):
                base['routing'].update(failure_stage='database',failure_reason='database_unavailable')
                logger.warning('database_retrieval_unavailable request_id=%s exception_type=%s',base['request_id'],type(exc).__name__)
                return ChatResponse(**base,status='unavailable',message='The source database is temporarily unavailable. Please retry shortly.',
                    evidence=evidence,limitations=['No generated legal answer is shown because source retrieval could not complete.'])
            if evidence and (isinstance(exc, (httpx.HTTPError, ValueError, GenerationBudgetExceeded, AuditUnavailable))):
                reason = failure_kind(exc)
                base['routing']['failure_reason'] = reason
                reasons = {failure_kind(exc)}
                for attempt in base['routing'].get('attempts', []):
                    code = attempt.get('http_status')
                    if code == 429:
                        reasons.add('rate_limited')
                    elif isinstance(code, int) and code >= 500:
                        reasons.add('provider_unavailable')
                base['routing']['failure_reasons'] = sorted(reasons)
                if isinstance(exc, AuditUnavailable):
                    base['routing']['failure_stage'] = 'support_check'
                    exc = exc.error
                if isinstance(exc,PresentationError):
                    base['routing']['failure_stage']='presentation'
                if isinstance(exc, httpx.HTTPStatusError):
                    base['routing']['retry_after_seconds'] = retry_delay(exc) if exc.response.headers.get('retry-after') else None
                messages = {
                    'rate_limited': 'Answer providers are rate limited. Please retry shortly.',
                    'provider_unavailable': 'An answer provider is temporarily unavailable. A verified answer could not be completed. Please retry shortly.',
                    'provider_timeout': 'Answer generation or verification timed out. Please retry.',
                    'provider_configuration': 'An answer provider rejected its configuration. Please report this request ID.',
                    'invalid_output': 'The models could not produce a valid, verified answer after recovery. Please retry or narrow the question.',
                    'request_deadline': 'The request reached its recovery deadline. Please retry.',
                    'presentation_unavailable': 'I could not produce a simpler source-checked explanation within this request. The earlier answer remains available; please retry. This is not a finding that evidence is missing.',
                }
                message = messages.get(reason, 'The answer pipeline could not complete this request. Please retry.')
                if reason in ('rate_limited', 'provider_unavailable') and {'rate_limited', 'provider_unavailable'} <= reasons:
                    message = 'Rate limits and an answer-provider outage prevented a verified response. Please retry shortly.'
                for issue in base.get('coverage', []):
                    if issue.status == 'not_answered':
                        issue.status = 'service_failure'
                        issue.note = 'Sources were retrieved, but generation or verification was unavailable. This is not a finding about the legal merits.'
                return ChatResponse(**base, status='unavailable', evidence=evidence,
                                    message=message,
                                    limitations=['No generated answer is shown because the answer providers could not complete the request.'])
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
