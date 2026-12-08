"""Verify the private staging HTTP surface without signing in or consuming LLM quota.

--local starts a temporary loopback process and always stops it. Otherwise checks
the fixed staging preview. Reports contain no passwords, cookies or bearer tokens.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic, sleep

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.config import Settings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--local',action='store_true')
    args = parser.parse_args()
    settings = Settings(_env_file=ROOT/'.env.staging')
    if settings.app_env != 'staging':
        parser.error('Isolated staging configuration required.')
    server = None
    base = 'http://127.0.0.1:18081' if args.local else 'https://ipshakti-staging.onrender.com'
    output = ROOT/'planning/stage1'/('local-http.json' if args.local else 'preview-http.json')
    checks = {}
    log = None
    try:
        if args.local:
            (ROOT/'tmp').mkdir(exist_ok=True)
            log = (ROOT/'tmp/staging-http.log').open('w',encoding='utf-8')
            env = {**os.environ,'IPShakti_ENV_FILE':str(ROOT/'.env.staging'),
                   'APP_ENV':'staging','STAGING_LOCAL_HTTP':'true'}
            server = subprocess.Popen([sys.executable,'-m','uvicorn','backend.main:app',
                '--host','127.0.0.1','--port','18081'],cwd=ROOT,env=env,stdout=log,stderr=log,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        with httpx.Client(base_url=base,timeout=25,follow_redirects=False) as client:
            deadline = monotonic()+25
            while True:
                try:
                    health = client.get('/healthz')
                    break
                except httpx.ConnectError:
                    if not args.local or monotonic()>=deadline or server.poll() is not None:
                        raise
                    sleep(.2)
            checks['process_probe'] = health.status_code==200 and health.text=='ok'
            denied = client.get('/')
            checks['html_gate'] = denied.status_code==401 and 'Private staging' in denied.text
            checks['api_gate'] = client.get('/api/auth/config').status_code==401
            checks['docs_gate'] = client.get('/docs').status_code==401
            checks['noindex'] = 'noindex' in denied.headers.get('x-robots-tag','')
            checks['no_store'] = denied.headers.get('cache-control')=='private, no-store'
            checks['robots'] = 'Disallow: /' in client.get('/robots.txt').text
            checks['wrong_password'] = client.post('/staging/access',data={'password':'not-the-team-password'}).status_code==401
            granted = client.post('/staging/access',data={'password':settings.staging_access_token})
            checks['gate_login'] = granted.status_code==303
            cookie = granted.headers.get('set-cookie','').lower()
            checks['cookie_boundary'] = ('httponly' in cookie and 'samesite=strict' in cookie
                and (('secure' not in cookie) if args.local else ('secure' in cookie)))
            config = client.get('/api/auth/config')
            checks['separate_auth_project'] = config.status_code==200 and config.json().get('url')==settings.supabase_url
            page = client.get('/')
            checks['built_frontend_served'] = page.status_code==200 and 'id="root"' in page.text
            metadata = client.get('/api/health').json()
            checks['staging_profile'] = (metadata.get('environment')=='staging'
                and metadata.get('embedding_backend')=='cloudflare'
                and metadata.get('corpus_release')==settings.corpus_release)
            checks['bearer_required'] = client.post('/api/chat',json={'question':'What is the PCT?'}).status_code==401
            checks['history_bearer_required'] = client.get('/api/conversations').status_code==401
            readiness = client.get('/api/readiness').json()
            checks['indexed_passages'] = readiness.get('indexed_chunks')==342
        report = {'target':base,'checks':checks,'passed':all(checks.values()),
            'limits':'No real account sign-in, inference or browser interaction tested by this HTTP check.'}
        output.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
        print(json.dumps({'report':str(output),'passed':report['passed'],'failed':[k for k,v in checks.items() if not v]}))
        return 0 if report['passed'] else 1
    except Exception as error:
        print(json.dumps({'target':base,'error_type':type(error).__name__,'details':'Withheld to avoid credential or cookie disclosure.'}))
        return 1
    finally:
        if server is not None:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait(timeout=5)
        if log is not None:
            log.close()


if __name__=='__main__':
    raise SystemExit(main())
