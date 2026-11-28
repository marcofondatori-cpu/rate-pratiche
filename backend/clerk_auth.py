"""Emergent-managed Clerk auth, inert until CLERK_PUBLISHABLE_KEY/CLERK_SECRET_KEY
are set: /api/clerk/config for the frontend, the /api/__clerk production relay
(zero DNS per app), and the require_user dependency for protected routes."""

import base64
import os
from functools import lru_cache
from typing import Optional
from urllib.parse import urlparse

import jwt
import requests
from fastapi import APIRouter, HTTPException, Request, Response
from requests.adapters import HTTPAdapter
from starlette.concurrency import run_in_threadpool
from urllib3.util.retry import Retry

CLERK_FRONTEND_API = "https://frontend-api.clerk.dev"
CLERK_BACKEND_API = "https://api.clerk.com/v1"
PROXY_PATH = "/api/__clerk"

# Per-hop headers are never relayed; requests decodes the body, so its encoding goes too.
_HOP_HEADERS = {
    "host", "connection", "keep-alive", "content-length", "transfer-encoding",
    "te", "trailer", "upgrade", "proxy-authorization", "proxy-authenticate",
    "content-encoding",
}

clerk_router = APIRouter(prefix="/api")
_http = requests.Session()
# Clerk's edge closes idle keep-alive connections; retry idempotent calls on a dropped one.
_retry = Retry(total=2, connect=2, read=2, status=0, backoff_factor=0.1,
               allowed_methods=frozenset({"GET", "HEAD", "OPTIONS"}))
_http.mount("https://", HTTPAdapter(pool_maxsize=40, max_retries=_retry))  # matches the threadpool size


def _publishable_key() -> str:
    return os.environ.get("CLERK_PUBLISHABLE_KEY", "")


def _secret_key() -> str:
    return os.environ.get("CLERK_SECRET_KEY", "")


def _is_production() -> bool:
    # Only production instances are served through the /api/__clerk proxy.
    return _publishable_key().startswith("pk_live_")


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else ""


@clerk_router.get("/clerk/config")
def clerk_config():
    """What the frontend needs to start Clerk (the publishable key is public)."""
    key = _publishable_key()
    return {
        "enabled": bool(key and _secret_key()),
        "publishable_key": key,
        "proxy_url": PROXY_PATH if _is_production() else "",
    }


@clerk_router.api_route("/__clerk/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def clerk_proxy(path: str, request: Request):
    """Relay Clerk's Frontend API through this app's own domain."""
    if not _is_production():
        raise HTTPException(status_code=404)
    host = request.headers.get("x-forwarded-host") or request.headers.get("host", "")
    headers = {k: v for k, v in request.headers.items() if k.lower() not in _HOP_HEADERS}
    headers["Clerk-Proxy-Url"] = f"https://{host.split(',')[0].strip()}{PROXY_PATH}"
    headers["Clerk-Secret-Key"] = _secret_key()
    headers["X-Forwarded-For"] = _client_ip(request)
    headers["Accept-Encoding"] = "gzip"  # requests cannot decode brotli

    try:
        upstream = await run_in_threadpool(
            _http.request,
            request.method,
            f"{CLERK_FRONTEND_API}/{path}",
            params=list(request.query_params.multi_items()),
            headers=headers,
            data=await request.body(),
            allow_redirects=False,
            timeout=30,
        )
    except requests.RequestException:
        # Clerk's frontend retries a 502; an unhandled error would be a bare 500.
        return Response(status_code=502)
    response = Response(content=upstream.content, status_code=upstream.status_code)
    raw = upstream.raw.headers
    for name in {n.lower() for n in raw.keys()} - _HOP_HEADERS:
        # getlist keeps every Set-Cookie separate; joining them breaks sessions.
        for value in raw.getlist(name):
            response.raw_headers.append((name.encode(), value.encode()))
    return response


@lru_cache(maxsize=1)
def _jwks_client(secret_key: str) -> jwt.PyJWKClient:
    # Caches Clerk's signing keys and refetches when it meets a new key id.
    return jwt.PyJWKClient(
        f"{CLERK_BACKEND_API}/jwks",
        # Clerk's edge rejects urllib's default User-Agent (Cloudflare 1010).
        headers={"Authorization": f"Bearer {secret_key}", "User-Agent": "emergent-clerk-auth"},
        lifespan=3600,
        timeout=10,
    )


def _frontend_api() -> str:
    """Dominio Clerk dell'istanza, ricavato dalla publishable key (pk_xxx_<base64 'dominio$'>)."""
    try:
        b = _publishable_key().split("_", 2)[2]
        return base64.b64decode(b + "=" * (-len(b) % 4)).decode().rstrip("$")
    except Exception:
        return ""


def _host_of(url: str) -> str:
    return urlparse(url).netloc.lower() if "://" in url else url.lower()


def _allowed_hosts(request: Optional[Request]) -> set[str]:
    """Host da cui può partire una sessione valida: i domini dell'app (CORS_ORIGINS), l'host della richiesta e localhost."""
    hosts = {_host_of(o.strip()) for o in os.environ.get("CORS_ORIGINS", "").split(",") if o.strip()}
    hosts |= {"localhost:3000", "localhost:8001", "127.0.0.1:3000"}
    if request is not None:
        h = (request.headers.get("x-forwarded-host") or request.headers.get("host") or "").split(",")[0].strip().lower()
        if h:
            hosts.add(h)
    return hosts


def _check_origin(claims: dict, request: Optional[Request]) -> None:
    """La sessione deve essere emessa dalla nostra istanza Clerk (iss) per la nostra app (azp)."""
    hosts = _allowed_hosts(request)
    iss = (claims.get("iss") or "").rstrip("/")
    fapi = _frontend_api()
    iss_ok = bool(fapi) and iss == f"https://{fapi}"
    # con il relay /api/__clerk (produzione) l'issuer è l'indirizzo del relay sul dominio dell'app
    if not iss_ok and iss.endswith(PROXY_PATH):
        iss_ok = _host_of(iss[: -len(PROXY_PATH)]) in hosts
    if not iss_ok:
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    azp = claims.get("azp")
    if azp and _host_of(azp) not in hosts:  # sessioni create dal browser: devono venire da un dominio dell'app
        raise HTTPException(status_code=401, detail="Invalid or expired session")


def verify_session_token(token: str, request: Optional[Request] = None) -> dict:
    """Return the verified claims of a Clerk session token, or raise 401."""
    try:
        key = _jwks_client(_secret_key()).get_signing_key_from_jwt(token).key
        claims = jwt.decode(token, key=key, algorithms=["RS256"], leeway=5, options={"require": ["exp", "iat", "sub", "iss"]})
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    _check_origin(claims, request)
    return claims


def require_user(request: Request) -> dict:
    """FastAPI dependency: the signed-in user from `Authorization: Bearer`
    (frontend getToken()) or Clerk's `__session` cookie; user["user_id"] is stable."""
    if not _secret_key():
        raise HTTPException(status_code=503, detail="Clerk is not configured")
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        token = auth[7:]
    elif request.method in ("GET", "HEAD", "OPTIONS"):
        # il cookie vale solo per le letture: le modifiche e i caricamenti richiedono il Bearer (protezione da richieste di altri siti)
        token = request.cookies.get("__session", "")
    else:
        token = ""
    if not token:
        raise HTTPException(status_code=401, detail="Not signed in")
    claims = verify_session_token(token, request)
    return {"user_id": claims["sub"], "session_id": claims.get("sid"), "claims": claims}
