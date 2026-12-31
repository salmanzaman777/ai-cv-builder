"""Sign-up, login, tokens, and the wall between one visitor and the next."""

import time

import jwt
import pytest

from app import config
from app.accounts import Accounts, Visitor, hash_password, is_password
from tests.api.conftest import DATABASE, SECRET, browser
from tests.api.test_api import CV_FILE, finish_b, start

pytestmark = pytest.mark.skipif(not DATABASE, reason="TEST_DATABASE_URL is not set")
LOGIN = {"email": "sana@example.com", "password": "seven green kites"}


def test_passwords_are_salted_and_slow():
    one, two = hash_password("seven green kites"), hash_password("seven green kites")
    assert one != two and "kites" not in one
    assert is_password("seven green kites", one) and not is_password("Seven green kites", one)


def test_a_short_secret_stops_the_app():
    with pytest.raises(RuntimeError):
        Accounts(None, "too short")


async def test_every_cv_route_needs_a_token(world):
    async with browser() as stranger:
        for method, path in [("GET", "/sessions"), ("POST", "/sessions"), ("GET", "/sessions/x"), ("DELETE", "/sessions/x"),
                             ("POST", "/sessions/x/answers"), ("POST", "/sessions/x/cv"), ("POST", "/sessions/x/continue"),
                             ("POST", "/sessions/x/letter"), ("GET", "/sessions/x/activity"), ("GET", "/sessions/x/report"),
                             ("GET", "/sessions/x/cv.pdf"), ("GET", "/sessions/x/cv.docx"), ("GET", "/sessions/x/letter.pdf"),
                             ("GET", "/sessions/x/letter.docx"), ("GET", "/auth/me"), ("DELETE", "/auth/me")]:
            assert (await stranger.request(method, path)).status_code == 401, (method, path)


@pytest.mark.parametrize("claims, secret, algorithm", [
    ({}, "another secret that is long enough to use", "HS256"),
    ({"exp": 1}, None, "HS256"), ({"iss": "someone else"}, None, "HS256"), ({}, "", "none")])
async def test_false_tokens_are_refused(world, claims, secret, algorithm):
    good = {"iss": "cv-builder", "sub": "a" * 32, "guest": True, "exp": int(time.time()) + 600}
    token = jwt.encode(good | claims, SECRET if secret is None else secret, algorithm)
    async with browser() as stranger:
        reply = await stranger.get("/sessions", headers={"Authorization": f"Bearer {token}"})
        assert reply.status_code == 401
        right = jwt.encode(good, SECRET, "HS256")
        assert (await stranger.get("/sessions", headers={"Authorization": f"Bearer {right}"})).status_code == 200


async def test_a_guests_cv_moves_into_the_new_account_and_back_after_login(web):
    session = (await start(web, CV_FILE)).json()["id"]
    reply = await web.post("/auth/signup", json=LOGIN)
    assert reply.status_code == 201 and reply.json()["guest"] is False
    assert [s["id"] for s in (await web.get("/sessions")).json()] == [session]
    assert (await web.post("/auth/logout")).status_code == 204
    assert (await web.get("/sessions")).status_code == 401
    async with browser() as phone:
        assert (await phone.post("/auth/login", json=LOGIN | {"email": " SANA@example.com "})).status_code == 200
        assert (await phone.get(f"/sessions/{session}")).status_code == 200


async def test_one_member_never_reaches_another_members_cv(web, world):
    session, _ = await finish_b(web)
    await web.post("/auth/signup", json=LOGIN)
    async with browser() as other:
        await other.post("/auth/signup", json={"email": "omar@example.com", "password": "nine blue boats"})
        assert (await other.get("/sessions")).json() == []
        for path in ("", "/cv.pdf", "/cv.docx", "/activity", "/report"):
            assert (await other.get(f"/sessions/{session}{path}")).status_code == 404
        assert (await other.delete(f"/sessions/{session}")).status_code == 404
    assert (await web.get(f"/sessions/{session}/cv.pdf")).status_code == 200


async def test_wrong_logins_look_the_same_and_are_counted(web, monkeypatch):
    await web.post("/auth/signup", json=LOGIN)
    wrong = await web.post("/auth/login", json=LOGIN | {"password": "seven red kites"})
    unknown = await web.post("/auth/login", json=LOGIN | {"email": "nobody@example.com"})
    assert wrong.status_code == unknown.status_code == 401 and wrong.json() == unknown.json()
    monkeypatch.setattr(config, "LOGIN_TRIES", 2)
    assert (await web.post("/auth/login", json=LOGIN)).status_code == 200
    assert (await web.post("/auth/login", json=LOGIN)).status_code == 429


@pytest.mark.parametrize("body, status", [
    (LOGIN | {"password": "short"}, 422), (LOGIN | {"password": "aaaaaaaaaaaa"}, 422),
    (LOGIN | {"password": "qwertyuiop"}, 422), (LOGIN | {"email": "not an email"}, 422)])
async def test_weak_sign_ups_are_refused(web, body, status):
    assert (await web.post("/auth/signup", json=body)).status_code == status


async def test_the_same_email_cannot_sign_up_twice(web):
    assert (await web.post("/auth/signup", json=LOGIN)).status_code == 201
    assert (await web.post("/auth/signup", json=LOGIN)).status_code == 409


async def test_neither_email_nor_password_is_in_the_database(web, world):
    await web.post("/auth/signup", json=LOGIN)
    async with world.pool.connection() as c:
        rows = str(await (await c.execute("select * from cv_users")).fetchall())
    assert "scrypt$" in rows and "sana" not in rows and "example.com" not in rows and "kites" not in rows


async def test_deleting_the_account_deletes_the_cvs_and_ends_the_token(web, world):
    await finish_b(web)
    token = (await web.post("/auth/signup", json=LOGIN)).json()["access_token"]
    assert (await web.delete("/auth/me")).status_code == 204
    async with browser() as again:
        assert (await again.get("/sessions", headers={"Authorization": f"Bearer {token}"})).status_code == 401
    async with world.pool.connection() as c:
        for table in ("cv_users", "cv_sessions", "checkpoints", "checkpoint_blobs", "checkpoint_writes"):
            assert await (await c.execute(f"select 1 from {table}")).fetchone() is None


def test_a_guest_token_lasts_as_long_as_the_guests_cvs():
    token = Accounts(None, SECRET).token_for(Visitor("x", True))
    claims = jwt.decode(token, SECRET, algorithms=["HS256"], issuer="cv-builder")
    assert claims["exp"] - claims["iat"] == config.SESSION_DAYS * 86_400 and set(claims) == {"iss", "sub", "guest", "iat", "exp"}
