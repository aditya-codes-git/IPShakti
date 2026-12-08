"""Validate chat access with Supabase Auth; never trust a browser-supplied user ID."""
from .telemetry import observed
from urllib.parse import urlparse
from uuid import UUID

import httpx
from fastapi import Header, HTTPException
from pydantic import BaseModel, ValidationError

from .config import get_settings


class AuthUser(BaseModel):
    id: UUID
    email: str | None = None


def public_auth_config():
    settings = get_settings()
    url = settings.supabase_url.rstrip('/')
    parsed = urlparse(url)
    key = settings.supabase_publishable_key
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.username
            or parsed.path or parsed.query or parsed.fragment or not key.startswith('sb_publishable_')):
        raise HTTPException(503, 'Sign-in is not configured. Please try again later.')
    return {'url': url, 'publishable_key': key}


@observed('authentication')
def require_user(authorization: str | None = Header(default=None)) -> AuthUser:
    if not authorization:
        raise HTTPException(401, 'Sign in to continue.', headers={'WWW-Authenticate': 'Bearer'})
    parts = authorization.split()
    if len(parts) != 2 or parts[0].lower() != 'bearer' or len(parts[1]) > 8192:
        raise HTTPException(401, 'Invalid sign-in session.', headers={'WWW-Authenticate': 'Bearer'})
    config = public_auth_config()
    try:
        with httpx.Client(timeout=httpx.Timeout(10, connect=5), follow_redirects=False) as client:
            response = client.get(config['url'] + '/auth/v1/user',
                                  headers={'apikey': config['publishable_key'], 'Authorization': 'Bearer ' + parts[1]})
    except httpx.RequestError:
        raise HTTPException(503, 'Sign-in verification is temporarily unavailable.') from None
    if response.status_code in (401, 403):
        raise HTTPException(401, 'Your session expired. Please sign in again.', headers={'WWW-Authenticate': 'Bearer'})
    if response.status_code != 200:
        raise HTTPException(503, 'Sign-in verification is temporarily unavailable.')
    try:
        body = response.json()
        if body.get('role') != 'authenticated' or body.get('is_anonymous', False):
            raise HTTPException(401, 'A signed-in account is required.')
        return AuthUser.model_validate(body)
    except (ValueError, ValidationError, AttributeError):
        raise HTTPException(503, 'Sign-in verification is temporarily unavailable.') from None
