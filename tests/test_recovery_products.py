"""Offline integration contracts, not a live-provider or legal-quality benchmark.

Uses committed public-source text, real dialogue/context/retrieval-selection/
verification code, and deterministic planner/generator adapters. No network or DB.
"""
import json
from pathlib import Path
import re

import pytest

from backend.clarifications import product_questions
from backend.config import Settings
from backend.conversation_memory import retrieval_question
from backend.corpus_profiles import PHASE1_RELEASE
from backend.dialogue import DialogueDecision, PlannedQuestion
from backend.models import PlannedGeneratedAnswer, PlannedGeneratedClaim
from backend.service import ChatService
from scripts.check_chat_memory import PublicSources, TextOnlyQueries
from scripts.evaluate_recovery_batch import run_case, run_turn, selected_cases, POOL, SEED


class RepeatingPlanner:
    """Deliberately repeats intake so server-side suppression gets exercised."""
    def decide(self, request, rows):
        reference = rows[0] if rows else None
        questions = product_questions(request, reference)
        if reference:
            questions = [PlannedQuestion(id='basis',
                question='Is your recipe based on an Ayurvedic book?', options=['Book recipe','New recipe'])]
        plan = DialogueDecision(kind='clarify' if questions else 'legal', related_turn=None,
            standalone_question=retrieval_question(request.question, reference) if reference else request.question,
            response='', language='en', questions=[PlannedQuestion(**q.model_dump()) for q in questions])
        return plan, reference, {'provider':'offline-regression-adapter'}


class ExcerptGenerator:
    """Return source excerpts only; this cannot measure generative reasoning quality."""
    def generate(self, question, facts, jurisdiction, evidence, **options):
        claims = []
        used = set()
        for issue in options.get('question_plan', []):
            source = next((e for e in evidence if e.id in issue['evidence_ids'] and e.id not in used), None)
            if source is None:
                continue
            from backend.quote_spans import source_spans
            paragraphs = [p for p in source_spans(source.text) if 15 <= len(p) <= 1400]
            if not paragraphs:
                continue
            quote = paragraphs[0]
            claims.append(PlannedGeneratedClaim(text=quote, evidence_ids=[source.id],
                supporting_quote=quote, issue_ids=[issue['id']]))
            used.add(source.id)
        return PlannedGeneratedAnswer(claims=claims[:8], abstain=not claims)

    def check_support(self, claims, evidence):
        by_id = {source.id:source for source in evidence}
        return all(claim.text == claim.supporting_quote and
            all(claim.supporting_quote in by_id[eid].text for eid in claim.evidence_ids) for claim in claims)


def pipeline():
    settings = Settings(_env_file=None, corpus_release=PHASE1_RELEASE, retrieval_policy='issues_v1',
        database_url='offline-no-database', embedding_backend='lexical', embedding_revision='offline-public-text',
        groq_api_key='offline-placeholder', nvidia_api_key='', groq_language_api_key='', knowledge_enabled=False)
    engine = ChatService(settings, PublicSources(), TextOnlyQueries(), ExcerptGenerator())
    engine.dialogue_interpreter = RepeatingPlanner()
    return engine


@pytest.mark.parametrize('case', selected_cases(), ids=lambda case:case['id'])
def test_stratified_product_workflow_keeps_context_through_intake_and_followup(case):
    result = run_case(pipeline(), case)
    assert result['passed'], result['checks']
    assert result['turns'][-1]['facts']['formulation_basis'] == {
        'Not sure':'unknown', 'New recipe':'new', 'Unchanged book recipe':'authoritative_unchanged',
        'Changed book recipe':'authoritative_modified', 'Purified fraction':'purified_fraction'}[case['basis']]
    # Every surfaced claim must still reference an available original passage.
    for turn in result['turns']:
        sources = {e['id']:e for e in turn['answer']['evidence']}
        for claim in turn['answer']['claims']:
            assert all(eid in sources and claim['supporting_quote'] in sources[eid]['text'] for eid in claim['evidence_ids'])


def test_sample_is_frozen_reproducible_and_covers_all_planned_strata():
    cases = selected_cases()
    assert len(cases) == len({c['id'] for c in cases}) == 10
    assert cases == selected_cases()
    assert cases[0]['id'] == 'gulkand'
    assert set(c['stratum'] for c in cases) == set(POOL)


def test_food_warning_is_not_mistaken_for_an_unrelated_medicine_definition():
    from scripts.evaluate_recovery_batch import unrelated_medicine_definition
    assert not unrelated_medicine_definition('The label must say oral consumption only, not for parenteral use.')
    assert unrelated_medicine_definition('Patent or proprietary Ayurvedic medicine means a formulation containing listed ingredients.')


def reported_chain():
    engine, rows, results = pipeline(), [], []
    for question in ['1. “What is Ayurveda Aahara?”', 'What is the significance of it?',
                     'How is it different from Ayurvedic medicine?', 'Explain that in simple words.']:
        turn, answer, _ = run_turn(engine, question, rows)
        turn['passed'] = answer.status == 'answered' and bool(answer.claims) and not answer.clarification_questions
        results.append(turn)
    return results


def test_reported_four_turn_chain_retrieves_both_sides_of_the_comparison():
    turns = reported_chain()
    assert all(t['passed'] for t in turns)
    for turn in turns[2:]:
        assert set(turn['answer']['retrieval']['topics']) == {'food', 'ayush'}
        assert 'Ayurveda Aahara' in turn['resolved_question']
        assert 'Ayurvedic medicine' in turn['resolved_question']


def write_report(destination):
    """Persist reproducible synthetic outcomes only when explicitly invoked."""
    destination = Path(destination)
    destination.mkdir(exist_ok=True, parents=True)
    cases = selected_cases()
    (destination/'sample.json').write_text(json.dumps({'seed':SEED, 'pool':POOL, 'selected':cases,
        'basis':'Synthetic product descriptions, not verified legal categories.'}, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    results = [run_case(pipeline(), case) for case in cases]
    report = {'seed':SEED, 'environment':'Offline deterministic adapters and committed public-source text',
        'scope':'Context, intake and citation integration only. No live models, staging retrieval, independent legal review or answer-quality claim.',
        'passed':sum(r['passed'] for r in results), 'total':len(results), 'results':results,
        'reported_chain':reported_chain()}
    (destination/'offline-products.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    return report
