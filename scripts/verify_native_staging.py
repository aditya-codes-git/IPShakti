"""Read-only deployed staging checks. Never prints tokens or provider bodies."""
from pathlib import Path
import json
import re
import httpx
from dotenv import dotenv_values

ROOT=Path(__file__).resolve().parents[1]
BASE='https://ipshakti-staging.onrender.com'
values=dotenv_values(ROOT/'.env.staging')
assert values.get('APP_ENV')=='staging' and 'raduqtmoskgtedxikbgp' in values.get('SUPABASE_URL','')
with httpx.Client(base_url=BASE,timeout=45,follow_redirects=True) as client:
    health=client.get('/healthz');assert health.status_code==200
    access=client.post('/staging/access',data={'password':values['STAGING_ACCESS_TOKEN']});assert access.status_code==200
    page=client.get('/');assert page.status_code==200
    scripts=re.findall(r'<script[^>]+src="([^"]+)"',page.text)
    bodies=[client.get(path).text for path in scripts]
    assert any('Give your ideas' in body and '/api/research/workspaces' in body for body in bodies)
    for path in ['/api/research/workspaces','/api/research/findings','/api/research/sources/unknown']:
        assert client.get(path).status_code==401
    sources=client.get('/api/sources');assert sources.status_code==200
    config=client.get('/api/auth/config')
    if config.status_code==200:
        assert 'raduqtmoskgtedxikbgp' in config.text
    result={'url':BASE,'health':'ok','native_frontend_assets':scripts,'private_routes':'401 without a user session','source_inventory':'available','scope':'Health, deployed assets, staging project and unauthenticated boundaries. No signed-in live browser or provider request.'}
    (ROOT/'planning/native-rebuild/deployed-checks.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result))
