"""Password hashing, access tokens and login throttling."""

import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from threading import Lock

import jwt
from pwdlib import PasswordHash

from app.core.config import get_settings
from app.core.errors import AuthenticationError, TooManyAttemptsError

ALGORITHM = "HS256"
COOKIE_NAME = "ppt_session"

_hasher = PasswordHash.recommended()  # Argon2id
# Verified when the account does not exist, so response time does not reveal it.
_DUMMY_HASH = _hasher.hash("placeholder-password")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    valid = _hasher.verify(password, password_hash or _DUMMY_HASH)
    return valid and password_hash is not None


def create_access_token(user_id: int, token_version: int) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "ver": token_version,
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)


def decode_access_token(token: str) -> tuple[int, int]:
    """Return ``(user_id, token_version)`` or raise."""
    try:
        payload = jwt.decode(
            token,
            get_settings().jwt_secret,
            algorithms=[ALGORITHM],
            options={"require": ["sub", "exp", "ver"]},
        )
        return int(payload["sub"]), int(payload["ver"])
    except (jwt.InvalidTokenError, ValueError) as exc:
        raise AuthenticationError("Your session is invalid or has expired.") from exc


class LoginThrottle:
    """Sliding window of failed logins, held in process memory.

    Enough for a single API process. Several workers or replicas each keep their
    own window, so a larger deployment should also rate limit at the proxy.
    """

    def __init__(self, max_failures: int = 10, window_seconds: int = 900) -> None:
        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self._failures: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def _prune(self, now: float) -> None:
        for key in list(self._failures):
            window = self._failures[key]
            while window and now - window[0] > self.window_seconds:
                window.popleft()
            if not window:
                del self._failures[key]

    def check(self, key: str) -> None:
        with self._lock:
            self._prune(time.monotonic())
            if len(self._failures.get(key, ())) >= self.max_failures:
                raise TooManyAttemptsError("Too many failed sign-ins. Try again in 15 minutes.")

    def record_failure(self, key: str) -> None:
        with self._lock:
            self._failures[key].append(time.monotonic())

    def clear(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._failures.clear()
            else:
                self._failures.pop(key, None)


login_throttle = LoginThrottle()
