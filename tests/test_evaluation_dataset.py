from pathlib import Path
import pytest
from pydantic import ValidationError

from evaluation.schema import Dataset, Scenario
from scripts.stage1_baseline import inventory


def test_candidate_dataset_is_explicitly_unreviewed_and_split():
    data = Dataset.model_validate_json(Path('evaluation/stage1-candidates.json').read_text(encoding='utf-8'))
    assert len(data.cases) == 70
    assert all(case.review_status == 'unreviewed' for case in data.cases)
    assert sum(case.split == 'holdout' for case in data.cases) == 10
    assert any(case.execution == 'manual' for case in data.cases)


def test_expert_review_requires_provenance():
    with pytest.raises(ValidationError):
        Scenario(id='test',question='Explain Section 3(p)',category='reference',
            expected_disposition='answer_rule',review_status='expert_reviewed')


def test_duplicate_ids_are_not_silently_counted():
    case = dict(id='duplicate',question='Explain Section 3(p)',category='reference',expected_disposition='answer_rule')
    with pytest.raises(ValidationError):
        Dataset(version='test',source_release='test',note='synthetic',cases=[case,case])


def test_inventory_detects_current_routes_without_opening_a_database():
    endpoints = inventory()['endpoints']
    assert any(row['path']=='/api/media/speak' and row['method']=='POST' for row in endpoints)
    assert any(row['path']=='/api/conversations/{conversation_id}/turns' for row in endpoints)
