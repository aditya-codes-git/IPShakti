"""Independent Milestone 2 requirements. No reviewer assertion or live law in these fixtures."""
from datetime import date
from pathlib import Path
import json

import pytest


def test_all_served_urls_watched():
    rows = json.loads(Path('planning/sih26045-m1/source-inventory.json').read_text(encoding='utf8'))['staging']
    watch = json.loads(Path('deployment/knowledge-watch.json').read_text(encoding='utf8'))['sources']
    assert {x['url'] for x in rows} <= {x['url'] for x in watch}
    assert all(x['cadence_days'] in (1,7) and x['owner'] for x in watch)


def test_gate_requires_enabled_knowledge():
    from backend.config import Settings
    with pytest.raises(ValueError):
        Settings(_env_file=None,knowledge_channel='pilot',knowledge_enabled=False)


def test_monitor_fails_closed():
    from backend.monitor import classify
    assert classify(None,'a') == 'missing_baseline'
    assert classify('a',None) == 'fetch_failed'
    assert classify('a','b') == 'changed'
    assert classify('a','a') == 'unchanged'


def test_release_plan_order_and_content_identity():
    from backend.release_gate import manifest_id
    one = dict(members=['old','new'], links=['edge'], revision='test')
    two = dict(members=['new','old'], links=['edge'], revision='test')
    assert manifest_id(one) == manifest_id(two)
    for key,value in [('members',['old']), ('links',[]), ('revision','other')]:
        assert manifest_id(one) != manifest_id({**one,key:value})


def test_original_not_just_metadata():
    from backend.release_gate import check_unit
    with pytest.raises(ValueError):
        check_unit(dict(body=None, dates_verified=True, state='active'))


def test_discovery_never_accepts_untrusted_links():
    from backend.monitor import discover
    html = b'<a href="/new.pdf">Notice</a><a href="https://example.org/new.pdf">Another</a>'
    assert discover('https://ipindia.gov.in/rules', html) == ['https://ipindia.gov.in/new.pdf']


def test_eligibility_is_structural():
    from backend.repository import Repository
    assert not hasattr(Repository,'knowledge_query'), 'Replace mutation of complete SQL statements with shared eligibility construction.'
