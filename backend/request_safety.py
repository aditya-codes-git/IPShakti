"""Bound HTTP input before Starlette URL construction, JSON parsing or file ranges.

This mitigates the reviewed request/StaticFiles issues while a compatible patched
FastAPI/Starlette upgrade is prepared. It is not a replacement for that upgrade.
"""
import ipaddress
import re
from threading import BoundedSemaphore

from starlette.responses import JSONResponse


JSON_LIMIT = 512 * 1024
LIMITS = {'/api/media/transcribe': 5 * 1024 * 1024,
          '/api/media/extract-label': 6 * 1024 * 1024,
          '/staging/access': 2048}


def valid_host(value):
    try:
        host = value.decode('ascii')
        if any(char in host for char in '/\\?#@%') or any(ord(char) < 33 for char in host):
            return False
        if host.startswith('['):
            address, separator, tail = host[1:].partition(']')
            if not separator:
                return False
            ipaddress.IPv6Address(address)
            return not tail or (tail.startswith(':') and tail[1:].isdigit() and 0 < int(tail[1:]) <= 65535)
        hostname, separator, port = host.partition(':')
        return (bool(re.fullmatch(r'[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.?', hostname))
                and (not separator or port.isdigit() and len(port) <= 5 and 0 < int(port) <= 65535))
    except (UnicodeError, ValueError):
        return False


class RequestSafetyMiddleware:
    def __init__(self, app, max_active_bodies=8):
        self.app = app
        self.slots = BoundedSemaphore(max_active_bodies)

    async def reject(self, scope, receive, send, status, message, retry=False):
        headers = {'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff'}
        if retry:
            headers['Retry-After'] = '2'
        await JSONResponse({'detail': message}, status_code=status, headers=headers)(scope, receive, send)

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)
        headers = scope.get('headers', [])
        if sum(len(key) + len(value) for key, value in headers) > 16384:
            return await self.reject(scope, receive, send, 431, 'Request headers are too large.')
        hosts = [value for key, value in headers if key.lower() == b'host']
        path = scope.get('path', '/')
        # Backslash/UNC paths are never application routes, including local Windows.
        if (len(hosts) > 1 or hosts and not valid_host(hosts[0]) or '\\' in path
                or path.startswith('//') or any(ord(char) < 32 or ord(char) == 127 for char in path)):
            return await self.reject(scope, receive, send, 400, 'Invalid request authority or path.')
        ranges = [value for key, value in headers if key.lower() == b'range']
        # The app serves static JS/fonts/images, not multipart byte-range media.
        # A single small range remains available; expensive multi-range merging does not.
        if len(ranges) > 1 or ranges and not re.fullmatch(br'bytes=(?:\d{1,20}-\d{0,20}|-\d{1,20})', ranges[0].strip(), re.I):
            return await self.reject(scope, receive, send, 416, 'Multiple or oversized byte ranges are not supported.')
        lengths = [value for key, value in headers if key.lower() == b'content-length']
        transfer = any(key.lower() == b'transfer-encoding' for key, _ in headers)
        if len(lengths) > 1 or lengths and (not lengths[0].isdigit() or transfer):
            return await self.reject(scope, receive, send, 400, 'Invalid request framing.')
        maximum = LIMITS.get(path, JSON_LIMIT)
        if lengths and (len(lengths[0]) > 12 or int(lengths[0]) > maximum):
            return await self.reject(scope, receive, send, 413, 'Request body is too large.')
        has_body = scope.get('method') in ('POST', 'PUT', 'PATCH', 'DELETE') or bool(lengths or transfer)
        if not has_body:
            return await self.app(scope, receive, send)
        if not self.slots.acquire(blocking=False):
            return await self.reject(scope, receive, send, 503, 'Request processing is busy. Retry shortly.', retry=True)
        try:
            body = bytearray()
            while True:
                message = await receive()
                if message['type'] == 'http.disconnect':
                    return
                chunk = message.get('body', b'')
                if len(body) + len(chunk) > maximum:
                    return await self.reject(scope, receive, send, 413, 'Request body is too large.')
                body.extend(chunk)
                if not message.get('more_body', False):
                    break
            if lengths and len(body) != int(lengths[0]):
                return await self.reject(scope, receive, send, 400, 'Request body length does not match its framing.')
            buffered = bytes(body)
            delivered = False

            async def replay():
                nonlocal delivered
                if not delivered:
                    delivered = True
                    return {'type': 'http.request', 'body': buffered, 'more_body': False}
                return await receive()

            return await self.app(scope, replay, send)
        finally:
            self.slots.release()
