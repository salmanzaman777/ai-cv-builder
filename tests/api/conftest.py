"""The real app on a real Postgres, with a stand-in for the model.

Needs TEST_DATABASE_URL, an empty database that the tests may use. Skipped without it.
"""

import os
import secrets

import httpx
import pytest_asyncio
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.checkpoint.serde.encrypted import EncryptedSerializer

from app import config
from app.accounts import Accounts
from app.main import app
from app.service import CvService
from app.store import Store, open_pool
from tests.conftest import StandIn

SECRET = "a made-up secret that is only for the tests"
DATABASE = os.environ.get("TEST_DATABASE_URL", "")


@pytest_asyncio.fixture
async def world(monkeypatch):
    """The real app with a stand-in model and clean tables."""
    async with open_pool(DATABASE) as pool:
        store, model = Store(pool), StandIn()
        saver = AsyncPostgresSaver(pool, serde=EncryptedSerializer.from_pycryptodome_aes(key=secrets.token_bytes(16)))
        await store.make_tables()
        await saver.setup()
        await store._run("truncate cv_users, cv_sessions, cv_counts, checkpoints, checkpoint_blobs, checkpoint_writes")
        app.state.service = CvService(store, saver, model, "let-osama-in")
        app.state.accounts = Accounts(store, SECRET)
        monkeypatch.setattr(config, "NEW_CVS_PER_BROWSER", 50)
        monkeypatch.setattr(config, "NEW_CVS_PER_NETWORK", 50)
        yield type("World", (), {"store": store, "model": model, "pool": pool})


def browser():
    """One visitor with their own cookie."""
    return httpx.AsyncClient(transport=httpx.ASGITransport(app, raise_app_exceptions=False), base_url="http://testserver")


@pytest_asyncio.fixture
async def web(world):
    async with browser() as client:
        assert (await client.post("/auth/guest")).status_code == 200
        yield client
