"""The app's own three tables: accounts, who owns a session, and how much was used today."""

import hashlib
from datetime import UTC, datetime
from typing import Any

from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from app import config

TABLES = """
create table if not exists cv_sessions (
    id text primary key,
    owner text not null,
    path text not null,
    question int not null default 0,
    busy_until timestamptz not null default now(),
    created_at timestamptz not null default now()
);
create table if not exists cv_users (
    id text primary key,
    email text not null unique,
    password text not null,
    created_at timestamptz not null default now()
);
create table if not exists cv_counts (
    day text not null, key text not null, n double precision not null default 0,
    primary key (day, key)
);
"""


def open_pool(database_url: str) -> AsyncConnectionPool:
    """Connections that are tested before use, because Neon drops sleeping ones."""
    return AsyncConnectionPool(
        database_url, min_size=0, max_size=4, open=False, timeout=config.DATABASE_TIMEOUT,
        check=AsyncConnectionPool.check_connection,
        kwargs={"autocommit": True, "row_factory": dict_row, "prepare_threshold": None,
                "connect_timeout": config.DATABASE_TIMEOUT},
    )


def short_hash(text: str) -> str:
    """Store a fingerprint, never the cookie or the network address itself."""
    return hashlib.sha256(text.encode()).hexdigest()[:32]


def today() -> str:
    """The day in UTC, which is how Cloudflare counts its free units."""
    return datetime.now(UTC).strftime("%Y-%m-%d")


class Store:
    """Short, single-statement queries. Every one is safe when several copies of the app run."""

    def __init__(self, pool: AsyncConnectionPool):
        self.pool = pool

    async def _run(self, query: str, *values: Any) -> list[dict]:
        async with self.pool.connection() as connection:
            cursor = await connection.execute(query, values)
            return await cursor.fetchall() if cursor.description else []

    async def make_tables(self) -> None:
        """Create the tables once."""
        for statement in TABLES.split(";\n"):
            if statement.strip():
                await self._run(statement)

    async def add(self, session: str, owner: str, path: str) -> None:
        """Remember a new session and its owner. It starts locked, because work begins at once."""
        await self._run(
            "insert into cv_sessions (id, owner, path, busy_until) "
            "values (%s, %s, %s, now() + make_interval(secs => %s))",
            session, owner, path, config.LOCK_SECONDS)

    async def find(self, session: str, owner: str) -> dict | None:
        """A session of this browser, or None. Someone else's session looks the same as no session."""
        rows = await self._run(
            "select id, path, question, busy_until > now() as busy from cv_sessions "
            "where id = %s and owner = %s", session, owner)
        return rows[0] if rows else None

    async def sessions_of(self, owner: str) -> list[dict]:
        """All sessions of one visitor, newest first."""
        return await self._run(
            "select id, path, created_at from cv_sessions where owner = %s order by created_at desc limit 50", owner)

    async def move_sessions(self, old_owner: str, new_owner: str) -> None:
        """A guest's CVs follow them into their account."""
        await self._run("update cv_sessions set owner = %s where owner = %s", new_owner, old_owner)

    async def add_user(self, user: str, email: str, password: str) -> bool:
        """False when the email already has an account."""
        return bool(await self._run(
            "insert into cv_users (id, email, password) values (%s, %s, %s) on conflict (email) do nothing returning id",
            user, email, password))

    async def find_user(self, email: str) -> dict | None:
        """The account with this email mark."""
        rows = await self._run("select id, password from cv_users where email = %s", email)
        return rows[0] if rows else None

    async def user_exists(self, user: str) -> bool:
        """False after the account was deleted, so its old tokens stop working."""
        return bool(await self._run("select 1 from cv_users where id = %s", user))

    async def delete_user(self, user: str) -> None:
        """Forget the account. Its sessions are deleted by the service."""
        await self._run("delete from cv_users where id = %s", user)

    async def lock(self, session: str, question: int) -> bool:
        """One request at a time, and each question only once."""
        return bool(await self._run(
            "update cv_sessions set busy_until = now() + make_interval(secs => %s) "
            "where id = %s and question = %s and busy_until < now() returning id",
            config.LOCK_SECONDS, session, question))

    async def renew(self, session: str) -> None:
        """Keep the lock while the work goes on."""
        await self._run(
            "update cv_sessions set busy_until = now() + make_interval(secs => %s) where id = %s",
            config.LOCK_SECONDS, session)

    async def release(self, session: str, question: int) -> None:
        """Drop the lock and say which question is next."""
        await self._run(
            "update cv_sessions set busy_until = now() - interval '1 second', question = %s where id = %s",
            question, session)

    async def delete(self, session: str) -> None:
        """Forget the session. The saved state is deleted by the graph's own saver."""
        await self._run("delete from cv_sessions where id = %s", session)

    async def old_sessions(self) -> list[str]:
        """Sessions past the 7-day limit."""
        rows = await self._run(
            "select id from cv_sessions where created_at < now() - make_interval(days => %s) limit 200",
            config.SESSION_DAYS)
        return [row["id"] for row in rows]

    async def forget_old_counts(self) -> None:
        """Counts older than two days have no use."""
        await self._run("delete from cv_counts where day < %s",
                        datetime.fromtimestamp(datetime.now(UTC).timestamp() - 172_800, UTC).strftime("%Y-%m-%d"))

    async def take(self, key: str, limit: float, day: str = "") -> bool:
        """Raise a count by one if it is under the limit. One statement, so two visitors cannot both win."""
        return bool(await self._run(
            "insert into cv_counts as c (day, key, n) values (%s, %s, 1) "
            "on conflict (day, key) do update set n = c.n + 1 where c.n < %s returning n",
            day or today(), key, limit))

    async def give_back(self, key: str) -> None:
        """Undo a count, when the CV was never started."""
        await self._run("update cv_counts set n = greatest(n - 1, 0) where day = %s and key = %s", today(), key)

    async def add_units(self, units: float) -> None:
        """Add model units to today's sum."""
        await self._run(
            "insert into cv_counts as c (day, key, n) values (%s, 'units', %s) "
            "on conflict (day, key) do update set n = c.n + excluded.n", today(), units)

    async def units_today(self) -> float:
        """Model units used today."""
        rows = await self._run("select n from cv_counts where day = %s and key = 'units'", today())
        return rows[0]["n"] if rows else 0

    async def ping(self) -> None:
        """Fails if the database cannot be reached."""
        await self._run("select 1")
