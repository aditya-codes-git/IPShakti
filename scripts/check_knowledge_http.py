"""Local API contract proof with a simulated identity, never a remote sign-in.

Uses real staging registry data read-only. Rejected writes prove that source
management does not confer legal approval. Reports contain no identity/token.
"""
import hashlib
import json
from pathlib import Path
import sys
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.auth import AuthUser,require_user
from backend.config import Settings
from backend.knowledge import role_ids
from backend import main


def run():
    settings=Settings(_env_file=ROOT/'.env.staging')
    if settings.app_env!='staging' or not settings.knowledge_enabled:raise ValueError('Enabled isolated staging required.')
    admins=role_ids(settings.knowledge_admin_user_ids)
    if len(admins)!=1:raise ValueError('Select the intended local simulated admin explicitly before running.')
    admin=next(iter(admins));checks={}
    with patch.object(main,'get_settings',lambda:settings):
        app=main.create_app()
    with TestClient(app,base_url='https://staging.test') as client:
        checks['team_gate']=client.get('/api/knowledge/snapshots').status_code==401
        client.post('/staging/access',data={'password':settings.staging_access_token},follow_redirects=False)
        checks['bearer_required']=client.get('/api/knowledge/snapshots').status_code==401
        app.dependency_overrides[require_user]=lambda:AuthUser(id=admin)
        access=client.get('/api/knowledge/access').json()
        checks['admin_not_legal_reviewer']=access['admin'] and not access['legal_reviewer']
        response=client.get('/api/knowledge/snapshots')
        rows=response.json()['snapshots']
        checks['source_list']=len(rows)>=13 and response.headers.get('cache-control')=='private, no-store'
        source=next(s for s in rows if s['source_id']=='phase1-5f5de99bea8321a5f45a-screened-v1')
        detail=client.get('/api/knowledge/snapshots/'+source['id']).json()
        checks['extraction_review_data']=bool(detail['versions']) and len(detail['tables'])>=3
        original=client.get('/api/knowledge/snapshots/'+source['id']+'/original')
        checks['archived_pdf_integrity']=original.status_code==200 and hashlib.sha256(original.content).hexdigest()==detail['body_sha256']
        checks['original_private_nosniff']=original.headers.get('cache-control')=='private, no-store' and original.headers.get('x-content-type-options')=='nosniff'
        version=detail['versions'][0]
        denied=client.post('/api/knowledge/versions/'+version['id']+'/decision',json={
            'action':'legal_approve','revision':version['revision'],'notes':'Local API role-boundary test; must not be saved.',
            'effective_from':'2020-01-01','dates_verified':True})
        checks['legal_approval_denied_to_admin']=denied.status_code==403
        manifest=client.get('/api/knowledge/candidate-manifest').json()
        checks['candidate_not_activated']=manifest['status']=='candidate_not_activated' and manifest['embedding_profile']['dimensions']==1024
        app.dependency_overrides[require_user]=lambda:AuthUser(id=uuid4())
        checks['non_admin_denied']=client.get('/api/knowledge/snapshots').status_code==403
    report={'passed':all(checks.values()),'checks':checks,
        'scope':'Local ASGI endpoints with simulated identities and real staging reads. Not a remote user OAuth or browser UI test. No successful review writes performed.'}
    (ROOT/'planning/stage2/admin-api.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'passed':report['passed'],'failed':[name for name,passed in checks.items() if not passed]}))
    return 0 if report['passed'] else 1


if __name__=='__main__':
    try:raise SystemExit(run())
    except Exception as error:
        print('Registry HTTP check failed:',type(error).__name__)
        raise SystemExit(1) from None
