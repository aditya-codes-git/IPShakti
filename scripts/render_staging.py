"""Inspect or deploy the existing staging service using a private Render API key."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

import httpx
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
SERVICE = 'srv-dcbsdb3rjlhs73ciq1lg'
WORKSPACE = 'tea-d8oei4urnols73cvh1f0'
BRANCH = 'codex/stage1-foundation'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--deploy', action='store_true', help='Deploy the verified remote staging branch commit.')
    parser.add_argument('--deploy-id', help='Inspect an existing deployment without triggering another.')
    args = parser.parse_args()
    key = dotenv_values(ROOT / '.env.render').get('RENDER_API_KEY', '')
    if not key:
        raise SystemExit('Save RENDER_API_KEY in .env.render. Never post it in chat.')
    with httpx.Client(base_url='https://api.render.com/v1', headers={
            'Authorization': 'Bearer ' + key, 'Accept': 'application/json'}, timeout=30) as client:
        service = client.get('/services/' + SERVICE)
        service.raise_for_status()
        data = service.json()
        if (data.get('id') != SERVICE or data.get('ownerId') != WORKSPACE
                or data.get('branch') != BRANCH or data.get('name') != 'ipshakti-staging'):
            raise SystemExit('Staging service identity/workspace/branch mismatch; no deployment triggered.')
        result = {'service': SERVICE, 'name': data['name'], 'branch': BRANCH}
        if args.deploy_id:
            response = client.get(f'/services/{SERVICE}/deploys/{args.deploy_id}')
        elif args.deploy:
            commit = subprocess.check_output(['git', 'rev-parse', 'origin/' + BRANCH], cwd=ROOT, text=True).strip()
            response = client.post(f'/services/{SERVICE}/deploys', json={
                'commitId': commit, 'clearCache': 'do_not_clear'})
        else:
            print(json.dumps(result))
            return
        response.raise_for_status()
        deploy = response.json()
        result.update(deploy_id=deploy.get('id'), status=deploy.get('status'),
                      commit=(deploy.get('commit') or {}).get('id'))
        print(json.dumps(result))


if __name__ == '__main__':
    try:
        main()
    except httpx.HTTPStatusError as error:
        # Never dump provider bodies, request headers or private credentials.
        sys.exit(f'Render API returned HTTP {error.response.status_code}; no credential details logged.')
    except httpx.HTTPError:
        sys.exit('Render API connection failed. Do not repeat a deploy until its status is checked.')
