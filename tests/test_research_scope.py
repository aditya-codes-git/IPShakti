from unittest.mock import patch
import pytest
from backend.dialogue import TurnIntent
from backend.models import PlannedGeneratedAnswer, PlannedGeneratedClaim
from backend.question_planning import plan_issues, select_issue_evidence
from backend.verification import independent_groups, verify
from tests.test_milestone_acceptance import row


@pytest.mark.parametrize('scope,count',[('comparison',2),('options',2),('multiple',2),('single',1)])
def test_request_structure_controls_breadth(scope,count):
    plan=TurnIntent(search='research',domains=['design','copyright'],scope=scope,
        action='research',reference='none',language='en',fact_updates=[],clarification='',
        use_is_decisive_and_missing=True)
    decision=plan.decision('research')
    assert decision.kind=='legal' and len(decision.domains)==count


def test_inferred_objective_can_rank_but_never_hide_another_provision():
    from backend.question_planning import issue_query
    issues,_=plan_issues('research question',['patent'],objective='rights')
    assert 'Section 48' in issue_query(issues[0],'research question')
    alternative=row('Section 72')
    assert select_issue_evidence(issues,[[alternative]])[0]==[alternative]


def test_resource_name_survives_rewrite_and_needs_direct_evidence():
    with patch('backend.research_scope.resources',return_value={('Public Record System','PRS'):'patent'}):
        issues,_=plan_issues('traditional knowledge', ['patent'], original='How do I use PRS?')
        assert issues[0].source_terms==('Public Record System','PRS')
        assert not select_issue_evidence(issues,[[row('Section 3(p)')]])[0]
        issues,_=plan_issues('Section 9',['patent'],objective='rights',original='PRS Section 9')
        assert issues[0].anchors==('Section 9',)


def test_failed_citation_invalidates_whole_issue_and_never_split_shared_claim():
    a,b=row('A'),row('B')
    def point(source,issues,quote=None):
        return PlannedGeneratedClaim(text=source.text,evidence_ids=[source.id],
            supporting_quote=quote or source.text,issue_ids=issues)
    packet=PlannedGeneratedAnswer(claims=[point(a,['first']),point(b,['second']),
        point(b,['second'],'This quote is invented.')])
    meta=[dict(id='first',evidence_ids=['A']),dict(id='second',evidence_ids=['B'])]
    assert not verify(packet,[a,b])[0]
    assert [c.evidence_ids for c in independent_groups(packet,[a,b],meta)]==[['A']]
    packet.claims[0].issue_ids.append('second')
    assert not independent_groups(packet,[a,b],meta)
    packet.abstain=True
    assert not independent_groups(packet,[a,b],meta)
