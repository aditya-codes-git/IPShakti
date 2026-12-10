"""Frozen scan coverage, review boundaries and eventual answer/publication wiring."""
import json
from pathlib import Path
from unittest.mock import Mock

import pytest

from backend.generation import SYSTEM
from backend.knowledge_models import StructuredTable, digest, identity
from backend.question_planning import plan_issues
from scripts.prepare_aahara import PDF_SHA, recipe_header, recipe_id
from scripts.publish_knowledge_release import embed_reviewed, publish

MANIFEST=Path(__file__).resolve().parents[1]/'planning/aahara-2025/candidates.json'


def manifest():
    return json.loads(MANIFEST.read_text(encoding='utf-8'))


def test_all_91_recipes_and_three_order_paragraphs_have_provenance_not_approval():
    data=manifest();records=data['records'];recipes=[r for r in records if r['table_based']]
    assert data['sha256']==PDF_SHA and data['pages']==172
    assert len(records)==94 and len(recipes)==91
    assert len({r['recipe_id'] for r in recipes})==91
    assert data['serving_eligible'] is False
    assert all(r['review_status']=='extracted' and 'embedding' not in r for r in records)
    assert all(digest(r['text'])==r['text_sha256'] for r in records)
    assert all(r['page_start']<=r['page_end']<=172 for r in records)
    assert len({r['id'] for r in records})==94


@pytest.mark.parametrize('ident,pages',[
    ('03.10',[31,32]),('10.1',[73,74]),('10.2',[75,76]),('14.6',[96,97]),('20.6',[139,140])])
def test_recipe_continuations_are_never_lost(ident,pages):
    record=next(r for r in manifest()['records'] if r.get('recipe_id')==ident)
    assert record['pages']==pages
    assert [t['page'] for t in record['tables']]==pages
    assert all(f'PDF page {page}' in record['text'] for page in pages)


def test_geometry_candidates_remain_compatible_and_within_review_payload_bound():
    for record in manifest()['records']:
        assert sum(len(json.dumps(t)) for t in record['tables'])<=12000
        for table in record['tables']:
            assert StructuredTable.model_validate(table).page in record['pages']
            assert 'UNREVIEWED' in table['headers'][0]
            assert table['cells']


def test_order_preserves_non_exhaustive_list_and_inclusion_conditions():
    records=manifest()['records']
    one=next(r for r in records if r['locator']=='Order paragraph 1')
    three=next(r for r in records if r['locator']=='Order paragraph 3')
    assert 'category A' in one['text'] and 'time to time' in one['text']
    assert 'not mentioned in the list' in three['text']
    assert 'shall request the Food Authority' in three['text']
    assert 'Schedule A books' in three['text']
    assert three['page_start']==2 and not three['tables']


def test_precautions_and_medical_properties_are_retained_for_review_not_promoted():
    record=next(r for r in manifest()['records'] if r.get('recipe_id')=='05.1')
    assert 'not recommended' in record['text'] and 'diabetes' in record['text']
    assert any('do not authorize label claims' in flag for flag in record['review_flags'])
    assert 'Traditional properties or benefits' in SYSTEM
    assert 'not clinical evidence' in SYSTEM


def test_known_ocr_identifier_error_has_explicit_original_page_check():
    record=next(r for r in manifest()['records'] if r.get('recipe_id')=='22.3')
    assert record['page_start']==159 and 'Nimbukaphala' in record['name']
    assert any('OCR 223' in flag for flag in record['review_flags'])
    assert recipe_id('8.1')=='08.1'


def test_official_listing_gets_own_retrieval_issue_beside_label_claim_rules():
    issues,_=plan_issues('Is Lajadi Kashaya listed as a Category A Ayurveda Aahara recipe? Can its label claim to cure diabetes?', ['food'],recipe_catalog=True)
    assert {'food_recipe','food_category','food_claims','food_labels'} <= {i.id for i in issues}
    recipe=next(i for i in issues if i.id=='food_recipe')
    assert '25 July 2025' in recipe.focus and not recipe.anchors
    issues,_=plan_issues('What dietary warning must be on an Ayurveda Aahara label?', ['food'],recipe_catalog=True)
    assert 'food_recipe' not in {i.id for i in issues}
    issues,_=plan_issues('Is my recipe listed as Ayurveda Aahara?', ['food'])
    assert 'food_recipe' not in {i.id for i in issues}


def test_publication_batches_are_four_passages_and_cache_is_content_bound(tmp_path):
    rows=[{'title':'FSSAI','original_text':f'public reviewed recipe {i}'} for i in range(9)]
    provider=Mock()
    provider.encode.side_effect=lambda texts:[[1.0]+[0.0]*1023 for _ in texts]
    result=embed_reviewed(rows,provider,tmp_path)
    assert len(result)==9
    assert [len(call.args[0]) for call in provider.encode.call_args_list]==[4,4,1]
    provider.reset_mock();assert embed_reviewed(rows,provider,tmp_path)==result
    provider.encode.assert_not_called()
    rows[0]['original_text']='A different reviewed recipe'
    embed_reviewed(rows,provider,tmp_path)
    assert len(provider.encode.call_args.args[0])==1


def test_invalid_embedding_never_enters_the_cache(tmp_path):
    provider=Mock();provider.encode.return_value=[[0.0]*1024]
    with pytest.raises(ValueError):embed_reviewed([{'title':'FSSAI','original_text':'recipe'}],provider,tmp_path)
    assert not list(tmp_path.glob('*.json'))


def test_recipe_import_cannot_be_published_by_source_manager():
    from backend.config import Settings
    from backend.embeddings import CF_MODEL,CF_REVISION
    from uuid import uuid4
    settings=Settings(_env_file=None,embedding_backend='cloudflare',embedding_model=CF_MODEL,embedding_revision=CF_REVISION)
    provider=Mock();store=Mock()
    with pytest.raises(ValueError,match='reviewer'):
        publish(store,settings,'knowledge-aahara-2025',[manifest()['records'][0]['id']],uuid4(),provider,Mock())
    provider.encode.assert_not_called();store.repository.pool.connection.assert_not_called()


def test_owner_review_operation_never_grants_production_or_unidentified_access(monkeypatch):
    from backend.config import Settings
    from scripts.release_aahara import record_review
    import psycopg
    connect=Mock();monkeypatch.setattr(psycopg,'connect',connect)
    with pytest.raises(ValueError,match='staging'):
        record_review(manifest(),Settings(_env_file=None))
    connect.assert_not_called()


def test_sources_endpoint_reports_actual_eligible_supplement_without_vectors(monkeypatch):
    from backend import main
    from backend.config import Settings
    from fastapi.testclient import TestClient
    repository=Mock()
    repository.source_inventory.return_value=[{
        'id':'knowledge-synthetic','title':'FSSAI · Recipe list','url':'https://www.fssai.gov.in/example.pdf',
        'version':'dated snapshot','topic':'food','eligible_passages':94,'indexed_passages':94}]
    settings=Settings(_env_file=None,knowledge_enabled=True,knowledge_extra_release='knowledge-aahara-2025-v1')
    monkeypatch.setattr(main,'get_settings',lambda:settings)
    monkeypatch.setattr(main,'Repository',lambda s:repository)
    app=main.create_app(Mock())
    with TestClient(app) as client:
        response=client.get('/api/sources')
    assert response.status_code==200
    data=response.json()
    assert data['indexed_passages']==94 and data['sources'][0]['authority']=='FSSAI'
    assert 'embedding' not in response.text


def test_recipe_name_ranking_is_scoped_parameterized_and_keeps_rrf_formula():
    from unittest.mock import MagicMock
    from backend.repository import Repository
    from backend.config import Settings
    settings=Settings(_env_file=None,knowledge_enabled=True,knowledge_extra_release='knowledge-aahara-2025-v1')
    repository=Repository(settings);pool=MagicMock();repository._pool=pool
    connection=pool.connection.return_value.__enter__.return_value
    connection.execute.return_value.fetchall.return_value=[]
    hostile="Gulkand'; DROP TABLE chunks; --"
    repository.search_lexical(hostile,'India','food')
    query,values=connection.execute.call_args.args
    assert hostile not in query and values['q']==hostile
    assert values['recipe_release']=='knowledge-aahara-2025-v1'
    assert 'recipe_query' in query and "locator like 'Recipe %%'" in query
    repository.search('Gulkand',[1.0]+[0.0]*1023,'India','food')
    query,_=connection.execute.call_args.args
    assert '1.0/(60+k.rank)' in query and '1.0/(60+d.rank)' in query


def test_pdf_page_citations_come_from_archived_version_not_printed_page_guesses():
    from backend.repository import evidence_from_row
    row={'id':'recipe','title':'FSSAI','locator':'Recipe 05.1 · Gulkand','text':'Source text',
        'url':'https://www.fssai.gov.in/example.pdf','jurisdiction':'India','version':'snapshot',
        'checked_on':'2026-12-10','provenance':{'page_start':54,'page_end':54}}
    result=evidence_from_row(row)
    assert result.locator.endswith('PDF page 54')
    assert result.url==row['url'] and row['locator']=='Recipe 05.1 · Gulkand'
    assert evidence_from_row(result.model_dump()).locator==result.locator


def test_prompt_preserves_all_recipe_text_without_duplicate_ocr_geometry():
    from backend.models import Evidence
    from backend.quote_spans import prompt_source
    record=next(r for r in manifest()['records'] if r.get('recipe_id')=='05.1')
    source=Evidence(id='recipe',title='FSSAI',locator=record['locator'],text=record['text'],
        url='https://www.fssai.gov.in/example.pdf',jurisdiction='India',version='snapshot',checked_on='2026-12-10',
        provenance={'tables':[{'review_state':'legal_reviewed','artifact':t} for t in record['tables']]})
    packet=prompt_source(source,'e1')
    assert packet['text']==record['text']
    assert packet['provenance']['reviewed_ocr_pages']==[54]
    assert 'reviewed_tables' not in packet['provenance']
    source.provenance['tables'][0]['artifact']['cells'][0]['text']='A distinct condition absent from the source text.'
    assert prompt_source(source,'e1')['provenance']['reviewed_tables']
