"""An independent team access gate for staging, without weakening Supabase Auth."""
import hashlib
import hmac
from time import time
from urllib.parse import parse_qs

from starlette.responses import HTMLResponse, PlainTextResponse, RedirectResponse

COOKIE = 'ipshakti_staging'
LIFETIME = 8*60*60
FORM = '''<!doctype html><html lang="en"><meta name="robots" content="noindex,nofollow">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>IPShakti staging access</title>
<body><main><h1>Private staging</h1><p>Team access only. Sign-in is still required after this gate.</p>
<form action="/staging/access" method="post"><label>Team password <input name="password" type="password" required autocomplete="current-password"></label>
<button type="submit">Continue</button></form></main></body></html>'''


def signature(secret, timestamp):
    return hmac.new(secret.encode(), str(timestamp).encode(), hashlib.sha256).hexdigest()


def valid_cookie(value, secret):
    try:
        timestamp, supplied = value.split('.', 1)
        age = time()-int(timestamp)
        return 0 <= age <= LIFETIME and hmac.compare_digest(supplied, signature(secret, timestamp))
    except (ValueError, AttributeError):
        return False


async def staging_gate(request, secret, *, local_http=False, require_access_code=True):
    path = request.scope.get('path', '/')
    if path == '/healthz' and request.method in ('GET', 'HEAD'):
        return PlainTextResponse('ok')
    if path == '/robots.txt':
        return PlainTextResponse('User-agent: *\nDisallow: /\n')
    if not require_access_code:
        if path == '/staging/access':
            return RedirectResponse('/', status_code=303)
        return None
    # Only this process-level opt-in, a loopback peer and loopback URL may use
    # HTTP cookies. Deployed staging retains Secure cookies regardless of Host.
    local = (local_http and request.url.hostname in ('localhost', '127.0.0.1', '::1')
             and request.client is not None and request.client.host in ('127.0.0.1', '::1'))
    if path == '/staging/access' and request.method == 'POST':
        body = bytearray()
        async for chunk in request.stream():
            if len(body)+len(chunk) > 2048:
                return PlainTextResponse('Request too large.', status_code=413)
            body.extend(chunk)
        try:
            password = parse_qs(body.decode('utf-8'), max_num_fields=2).get('password', [''])[0]
        except (ValueError, UnicodeError):
            password = ''
        if password and hmac.compare_digest(password.encode(), secret.encode()):
            timestamp = str(int(time()))
            response = RedirectResponse('/', status_code=303)
            response.set_cookie(COOKIE, timestamp+'.'+signature(secret, timestamp), max_age=LIFETIME,
                secure=not local, httponly=True, samesite='strict', path='/')
            return response
        return HTMLResponse(FORM, status_code=401)
    if not valid_cookie(request.cookies.get(COOKIE, ''), secret):
        return HTMLResponse(FORM, status_code=401)
    return None
