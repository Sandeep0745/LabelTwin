"""Authentication, sessions, roles and CSRF (FR-51; PROJECT.md §4.4; ADR-011).

* Passwords: argon2id via argon2-cffi. No public registration; users come from `dev.py users`.
* Sessions: random token in an httpOnly, SameSite=Strict cookie, signed with HMAC-SHA256
  (SESSION_SECRET); the database stores only sha256(token), so a DB leak yields no live cookie
  and logout revokes server-side.
* CSRF: every mutating /api request must carry `X-LabelTwin-CSRF: 1`. Browsers cannot add a
  custom header cross-site without a CORS preflight, and CORS allows only the configured origins.
* Password guessing (ADR-019): login and signing re-entry share one failure count per user ID;
  after `password_max_failures` failures inside `password_window_minutes` both answer 429 with
  Retry-After until the oldest failure ages out. Counted in memory per API process (single
  process, local demo), so a restart clears it; a hosted, multi-process deployment needs a shared
  store.
* This is demo authentication, not a validated e-signature system (never "Part 11 compliant").
"""

import hashlib
import hmac
import secrets
import threading
import time
from collections import deque
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, Request, Response
from sqlalchemy.orm import Session
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import JSONResponse

from labeltwin.domain.enums import Role
from labeltwin_api.config import Settings, get_settings
from labeltwin_api.db import get_session
from labeltwin_api.db import models as m
from labeltwin_api.routes.errors import ApiError

COOKIE = "lt_session"
CSRF_HEADER = "X-LabelTwin-CSRF"
PLACEHOLDER_SECRETS = {"", "REPLACE_LOCALLY"}
_hasher = PasswordHasher()
# Verified against when the user does not exist, so timing does not reveal valid user IDs.
_DUMMY_HASH = _hasher.hash(secrets.token_hex(16))


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def check_password(user: m.User | None, password: str) -> bool:
    try:
        return _hasher.verify(user.password_hash if user else _DUMMY_HASH, password) and bool(user)
    except (VerificationError, InvalidHashError):
        return False


@lru_cache
def _process_secret() -> bytes:
    return secrets.token_bytes(32)


def session_secret(settings: Settings) -> bytes:
    if settings.session_secret not in PLACEHOLDER_SECRETS:
        return settings.session_secret.encode()
    if settings.app_env not in {"development", "test"}:
        raise RuntimeError("SESSION_SECRET must be set outside development")
    return _process_secret()  # dev: sessions last until the API restarts


def _sign(token: str, key: bytes) -> str:
    return hmac.new(key, token.encode(), hashlib.sha256).hexdigest()


def _sid(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(session: Session, user: m.User, settings: Settings, response: Response) -> None:
    token = secrets.token_urlsafe(32)
    now = datetime.now(UTC)
    session.add(
        m.AuthSession(
            id=_sid(token),
            user_id=user.id,
            created_at=now,
            expires_at=now + timedelta(hours=settings.session_ttl_hours),
        )
    )
    response.set_cookie(
        COOKIE,
        f"{token}.{_sign(token, session_secret(settings))}",
        max_age=settings.session_ttl_hours * 3600,
        httponly=True,
        samesite="strict",
        secure=settings.cookie_secure,
        path="/",
    )


def _token(request: Request, settings: Settings) -> str | None:
    raw = request.cookies.get(COOKIE)
    if not raw or "." not in raw:
        return None
    token, sig = raw.rsplit(".", 1)
    return token if hmac.compare_digest(sig, _sign(token, session_secret(settings))) else None


def _as_utc(ts: datetime) -> datetime:
    return ts if ts.tzinfo else ts.replace(tzinfo=UTC)  # SQLite drops tzinfo


def end_session(session: Session, request: Request, settings: Settings) -> None:
    token = _token(request, settings)
    if token and (row := session.get(m.AuthSession, _sid(token))) and row.revoked_at is None:
        row.revoked_at = datetime.now(UTC)


def optional_user(
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> m.User | None:
    token = _token(request, settings)
    if token is None:
        return None
    row = session.get(m.AuthSession, _sid(token))
    if row is None or row.revoked_at is not None or _as_utc(row.expires_at) <= datetime.now(UTC):
        return None
    user = session.get(m.User, row.user_id)
    return user if user is not None and user.disabled_at is None else None


def current_user(user: Annotated[m.User | None, Depends(optional_user)]) -> m.User:
    if user is None:
        raise ApiError(401, "AUTH_REQUIRED", "sign in first")
    return user


def require_roles(*roles: Role) -> Callable[[m.User], m.User]:
    allowed = set(roles)

    def _dep(user: Annotated[m.User, Depends(current_user)]) -> m.User:
        if user.role not in allowed:
            raise ApiError(
                403,
                "ROLE_DENIED",
                f"role {user.role.value} may not do this",
                {"allowed": sorted(r.value for r in allowed)},
            )
        return user

    return _dep


CurrentUser = Annotated[m.User, Depends(current_user)]


class CsrfGuard(BaseHTTPMiddleware):
    """Reject any mutating /api request without the custom CSRF header (ADR-011)."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if (
            request.method not in {"GET", "HEAD", "OPTIONS"}
            and request.url.path.startswith("/api/")
            and request.headers.get(CSRF_HEADER) != "1"
        ):
            error = {"code": "CSRF_REQUIRED", "message": f"missing {CSRF_HEADER}: 1", "details": {}}
            return JSONResponse(status_code=403, content={"error": error})
        return await call_next(request)


class PasswordLimiter:
    """Sliding-window count of failed password checks per user ID (ADR-019)."""

    def __init__(
        self, max_failures: int, window_s: float, clock: Callable[[], float] = time.monotonic
    ):
        self.max_failures, self.window_s, self._clock = max_failures, window_s, clock
        self._failures: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def _recent(self, user_id: str, now: float) -> deque[float]:
        q = self._failures.get(user_id, deque())
        while q and q[0] <= now - self.window_s:
            q.popleft()
        if q:
            self._failures[user_id] = q
        else:
            self._failures.pop(user_id, None)
        return q

    def check(self, user_id: str) -> None:
        """Raise 429 if this user ID is locked; call BEFORE checking the password."""
        with self._lock:
            now = self._clock()
            q = self._recent(user_id, now)
            if len(q) < self.max_failures:
                return
            wait = max(1, int(q[0] + self.window_s - now + 0.999))
        raise ApiError(
            429,
            "TOO_MANY_ATTEMPTS",
            "too many wrong passwords for this user; try again later",
            {"retry_after_s": wait},
            {"Retry-After": str(wait)},
        )

    def failed(self, user_id: str) -> None:
        with self._lock:
            now = self._clock()
            q = self._recent(user_id, now)
            q.append(now)
            self._failures[user_id] = q

    def succeeded(self, user_id: str) -> None:
        with self._lock:
            self._failures.pop(user_id, None)


def make_password_limiter(settings: Settings) -> PasswordLimiter:
    return PasswordLimiter(settings.password_max_failures, settings.password_window_minutes * 60)


def password_limiter(request: Request) -> PasswordLimiter:
    """One limiter per app instance (created in main.create_app)."""
    limiter: PasswordLimiter = request.app.state.password_limiter
    return limiter


Limiter = Annotated[PasswordLimiter, Depends(password_limiter)]
