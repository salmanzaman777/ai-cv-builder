"""Accounts and tokens. Everyone gets a signed token (JWT): guests at once, members after login.

The token holds a random user number and an end time, nothing else. The email address is never
stored, only a fingerprint of it, because the app never sends mail.
"""

import asyncio
import hashlib
import hmac
import secrets
import time
from dataclasses import dataclass

import jwt

from app import config
from app.store import Store, short_hash

ISSUER, ALGORITHM = "cv-builder", "HS256"
SCRYPT = {"n": 2**15, "r": 8, "p": 1, "maxmem": 2**26, "dklen": 32}  # about 32 MB and 0.1 s for each try
TOO_COMMON = {"password", "qwertyuiop", "1234567890", "0123456789", "iloveyou", "administrator"}


class AccountError(Exception):
    """A sign-up or login that cannot go on. `code` is one of the names below."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Visitor:
    """Who sent the request."""

    id: str
    guest: bool


def hash_password(password: str) -> str:
    """A slow, salted hash. The password itself is never kept."""
    salt = secrets.token_bytes(16)
    return f"scrypt${salt.hex()}${hashlib.scrypt(password.encode(), salt=salt, **SCRYPT).hex()}"


def is_password(password: str, kept: str) -> bool:
    """Compare in constant time, so the time taken tells a stranger nothing."""
    _, salt, right = kept.split("$")
    tried = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), **SCRYPT)
    return hmac.compare_digest(tried, bytes.fromhex(right))


NO_SUCH_USER = hash_password(secrets.token_hex(16))  # checked when the email is unknown, so both cases take as long


class Accounts:
    """Sign-up, login and the token that every CV request needs."""

    def __init__(self, store: Store, secret: str):
        if len(secret) < 32:
            raise RuntimeError("JWT_SECRET must be set and hold at least 32 characters")
        self.store, self._secret = store, secret

    def token_for(self, visitor: Visitor) -> str:
        """A signed token with an end time."""
        now = int(time.time())
        hours = config.GUEST_TOKEN_HOURS if visitor.guest else config.MEMBER_TOKEN_HOURS
        claims = {"iss": ISSUER, "sub": visitor.id, "guest": visitor.guest, "iat": now, "exp": now + hours * 3600}
        return jwt.encode(claims, self._secret, ALGORITHM)

    async def visitor_from(self, token: str) -> Visitor | None:
        """The visitor behind a token, or None if it is false, too old or its account was deleted."""
        try:
            claims = jwt.decode(token, self._secret, algorithms=[ALGORITHM], issuer=ISSUER,
                                options={"require": ["exp", "sub", "iss"]})
        except jwt.InvalidTokenError:
            return None
        visitor = Visitor(str(claims["sub"]), claims.get("guest") is True)
        return visitor if visitor.guest or await self.store.user_exists(visitor.id) else None

    def new_guest(self) -> Visitor:
        """A visitor who tries the app without an account."""
        return Visitor(secrets.token_urlsafe(24), guest=True)

    async def sign_up(self, email: str, password: str, before: Visitor | None) -> Visitor:
        """Open an account. CVs made as a guest in this browser move into it."""
        if len(password) < config.PASSWORD_MIN or len(set(password)) < 5 or password.casefold() in TOO_COMMON:
            raise AccountError("weak_password")
        user = Visitor(secrets.token_urlsafe(24), guest=False)
        if not await self.store.add_user(user.id, self._fingerprint(email), await _slow(hash_password, password)):
            raise AccountError("email_taken")
        await self._move_guest_work(before, user)
        return user

    async def log_in(self, email: str, password: str, before: Visitor | None) -> Visitor:
        """Check the password. The error never says whether the email or the password was wrong."""
        mark = self._fingerprint(email)
        window = time.strftime("%Y-%m-%dT%H:", time.gmtime()) + str(time.gmtime().tm_min // 15)
        if not await self.store.take(f"login:{mark}", config.LOGIN_TRIES, day=window):
            raise AccountError("too_many_tries")
        row = await self.store.find_user(mark)
        right = await _slow(is_password, password, row["password"] if row else NO_SUCH_USER)
        if not row or not right:
            raise AccountError("wrong_login")
        user = Visitor(row["id"], guest=False)
        await self._move_guest_work(before, user)
        return user

    async def _move_guest_work(self, before: Visitor | None, user: Visitor) -> None:
        if before and before.guest:
            await self.store.move_sessions(short_hash(before.id), short_hash(user.id))

    def _fingerprint(self, email: str) -> str:
        """The same email always gives the same mark, and nobody without the secret can make it."""
        return hmac.new(self._secret.encode(), b"email:" + email.strip().casefold().encode(), hashlib.sha256).hexdigest()


async def _slow(work, *values):
    """Run the slow hash in a side thread, so other visitors do not wait for it."""
    return await asyncio.to_thread(work, *values)
