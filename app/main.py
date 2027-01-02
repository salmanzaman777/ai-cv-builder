"""The API. Each route checks the visitor's cookie, calls the service and returns the reply."""

import logging
import secrets
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, File, Form, Path as InPath, Query, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.checkpoint.serde.encrypted import EncryptedSerializer
from psycopg import Error as DatabaseError
from psycopg_pool import PoolTimeout
from starlette.exceptions import HTTPException

from app import config, examples
from app.accounts import AccountError, Accounts, Visitor
from app.llm import ModelClient
from app.rendering.templates import LOOKS
from app.schemas import AccountIn, AnswerIn, ReviewIn
from app.service import AppError, CvService
from app.store import Store, open_pool, short_hash

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
for web_library in ("httpx", "httpx2"):  # their lines hold my Cloudflare account number
    logging.getLogger(web_library).setLevel(logging.WARNING)
log = logging.getLogger("cv.api")
PAGES = Path(__file__).parent.parent / "dist"  # the React pages after `npm run build`
COOKIE = "cv_token"

PAGE_RULES = (
    "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; object-src 'none'; "
    "base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
DOCS_RULES = (
    "default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "img-src 'self' data: https://fastapi.tiangolo.com")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Open the database once for each copy of the program."""
    settings = config.load_settings()
    async with open_pool(settings.database_url) as pool:
        # The key comes from LANGGRAPH_AES_KEY. Without it the app refuses to start.
        saver = AsyncPostgresSaver(pool, serde=EncryptedSerializer.from_pycryptodome_aes())
        app.state.service = CvService(Store(pool), saver, ModelClient(settings), settings.review_code)
        app.state.accounts = Accounts(Store(pool), settings.jwt_secret)
        yield


app = FastAPI(
    title="AI CV Builder & Optimizer", version="1.0.0", lifespan=lifespan,
    description="Agents write a CV for one job and never invent a fact. Every CV request needs a token: "
    "call **POST /auth/guest** first (this page keeps the cookie), or sign up and paste the token under "
    "**Authorize**. Then **POST /sessions**, answer each question, and **POST /sessions/{id}/cv** with the "
    "confirmed facts.")


# ---------------------------------------------------------------- For every request


def network_of(request: Request) -> str:
    """The visitor's address. On Vercel this header is set by Vercel and cannot be faked."""
    return request.headers.get("x-vercel-forwarded-for") or (request.client.host if request.client else "none")


def service_of(request: Request) -> CvService:
    """The service made at start-up."""
    return request.app.state.service


def accounts_of(request: Request) -> Accounts:
    """Sign-up, login and tokens."""
    return request.app.state.accounts


async def visitor_or_none(
    request: Request,
    bearer: Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))],
) -> Visitor | None:
    """Read the token from the Authorization header, or else from the cookie."""
    token = bearer.credentials if bearer else request.cookies.get(COOKIE, "")
    return await accounts_of(request).visitor_from(token) if token else None


async def visitor_of(visitor: Annotated[Visitor | None, Depends(visitor_or_none)]) -> Visitor:
    """The visitor, or a 401. Every CV route uses this."""
    if visitor is None:
        raise AppError(401, "no_token", "Please log in again, or carry on as a guest.")
    return visitor


async def owner_of(visitor: Annotated[Visitor, Depends(visitor_of)]) -> str:
    """The visitor's number. Each session belongs to one."""
    return visitor.id


Owner = Annotated[str, Depends(owner_of)]
Service = Annotated[CvService, Depends(service_of)]


def _from_another_site(request: Request) -> bool:
    """Forms sent from other websites are refused."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return False
    site = request.headers.get("sec-fetch-site")
    if site:
        return site != "same-origin"
    origin = request.headers.get("origin")
    return origin is not None and origin.split("://")[-1] != request.headers.get("host")


@app.middleware("http")
async def guard(request: Request, call_next):
    """Request limit, safety headers and one log line."""
    began, number = time.monotonic(), secrets.token_hex(4)
    dynamic = request.url.path.startswith(("/sessions", "/auth"))
    try:
        if _from_another_site(request):
            response = problem(request, AppError(403, "wrong_site", "This form was sent from another website."))
        elif dynamic and not await service_of(request).store.take(
            f"minute:{short_hash(network_of(request))}", config.REQUESTS_PER_MINUTE,
            day=time.strftime("%Y-%m-%dT%H:%M", time.gmtime())):
            response = problem(request, AppError(429, "too_many_requests", "That was very fast. Please wait a minute."))
        else:
            response = await call_next(request)
    except (DatabaseError, PoolTimeout) as error:
        log.error("request=%s database=%s", number, type(error).__name__)
        response = problem(request, AppError(503, "database_unavailable", "I cannot reach your saved work right now. Please try again in a minute."))
    response.headers["Content-Security-Policy"] = DOCS_RULES if request.url.path == "/docs" else PAGE_RULES
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    if dynamic:
        response.headers["Cache-Control"] = "no-store"
    route = request.scope.get("route")
    log.info("request=%s %s %s status=%s seconds=%.2f", number, request.method,
             getattr(route, "path", "-"), response.status_code, time.monotonic() - began)
    return response


def problem(request: Request, error: AppError) -> Response:
    """The same two parts for every error: a short name and a plain sentence."""
    return JSONResponse({"error": error.code, "message": error.message}, error.status)


@app.exception_handler(AppError)
async def app_error(request: Request, error: AppError) -> Response:
    """Known problems."""
    return problem(request, error)


@app.exception_handler(HTTPException)
async def no_such_page(request: Request, error: HTTPException) -> Response:
    """An address or a method that does not exist."""
    return problem(request, AppError(error.status_code, "not_found" if error.status_code == 404 else "not_allowed",
                                     "There is nothing at this address."))


@app.exception_handler(RequestValidationError)
async def wrong_input(request: Request, error: RequestValidationError) -> Response:
    """A missing or wrong field. Names the field, never repeats what was sent."""
    fields = ", ".join(sorted({str(e["loc"][-1]) for e in error.errors()}))
    return problem(request, AppError(422, "invalid_input", f"Please check: {fields}."))


@app.exception_handler(Exception)
async def surprise(request: Request, error: Exception) -> Response:
    """Anything unexpected. The log gets the type only."""
    log.error("unexpected=%s", type(error).__name__)
    return problem(request, AppError(500, "unexpected", "Something went wrong on my side. Your work is saved."))


# ---------------------------------------------------------------- The routes

Session = Annotated[str, InPath(description="The session number from POST /sessions", max_length=40)]


def _errors(*codes: int) -> dict:
    """Example error replies for the API page."""
    words = {400: ("not_a_job", "This does not look like a job description."),
             401: ("no_token", "Please log in again, or carry on as a guest."),
             404: ("not_found", "I cannot find this session."),
             409: ("interview_not_complete", "Please finish the interview first."),
             413: ("file_too_large", "This file is over 4 MB."),
             415: ("wrong_file_type", "Please send a PDF, Word (.docx), TXT or MD file."),
             422: ("invalid_input", "Please check: job_text."),
             429: ("daily_limit", "Today's free limit is reached."),
             503: ("model_unavailable", "This is taking longer than usual. Your answers are saved.")}
    return {c: {"description": words[c][1], "content": {"application/json": {
        "example": {"error": words[c][0], "message": words[c][1]}}}} for c in codes}


# ---- Accounts


def _signed_in(request: Request, response: Response, visitor: Visitor) -> dict:
    """Give the token twice: in a cookie that scripts cannot read, and in the reply for programs."""
    token = accounts_of(request).token_for(visitor)
    hours = config.GUEST_TOKEN_HOURS if visitor.guest else config.MEMBER_TOKEN_HOURS
    response.set_cookie(COOKIE, token, max_age=hours * 3600, httponly=True, samesite="lax",
                        secure=request.url.hostname not in ("localhost", "127.0.0.1", "testserver"))
    return {"access_token": token, "token_type": "bearer", "guest": visitor.guest}


ACCOUNT_ERRORS = {
    "weak_password": AppError(422, "weak_password", "Please use at least 10 characters that are hard to guess."),
    "email_taken": AppError(409, "email_taken", "This email already has an account. Please log in."),
    "wrong_login": AppError(401, "wrong_login", "The email or the password is not right."),
    "too_many_tries": AppError(429, "too_many_tries", "Too many tries. Please wait 15 minutes."),
}
Before = Annotated[Visitor | None, Depends(visitor_or_none)]


@app.post("/auth/guest", tags=["Account"], summary="Start as a guest",
          responses=examples.success(200, "A token for 7 days", examples.TOKEN))
async def start_as_guest(request: Request, response: Response, before: Before) -> dict:
    """No email and no password. A visitor who already has a token keeps the same work."""
    return _signed_in(request, response, before or accounts_of(request).new_guest())


@app.post("/auth/signup", status_code=201, tags=["Account"], summary="Open an account",
          responses=examples.success(201, "A token for 24 hours", examples.TOKEN | {"guest": False}) | _errors(422, 429))
async def sign_up(request: Request, response: Response, body: AccountIn, before: Before) -> dict:
    """CVs made as a guest in this browser move into the account."""
    if not await service_of(request).store.take(f"signup:{short_hash(network_of(request))}", config.SIGN_UPS_PER_NETWORK):
        raise ACCOUNT_ERRORS["too_many_tries"]
    try:
        return _signed_in(request, response, await accounts_of(request).sign_up(body.email, body.password, before))
    except AccountError as error:
        raise ACCOUNT_ERRORS[error.code] from error


@app.post("/auth/login", tags=["Account"], summary="Log in",
          responses=examples.success(200, "A token for 24 hours", examples.TOKEN | {"guest": False}) | _errors(422, 429))
async def log_in(request: Request, response: Response, body: AccountIn, before: Before) -> dict:
    """The error never says whether the email or the password was wrong."""
    try:
        return _signed_in(request, response, await accounts_of(request).log_in(body.email, body.password, before))
    except AccountError as error:
        raise ACCOUNT_ERRORS[error.code] from error


@app.post("/auth/logout", status_code=204, tags=["Account"], summary="Log out of this browser")
async def log_out(response: Response) -> None:
    """Removes the cookie."""
    response.delete_cookie(COOKIE)


@app.get("/auth/me", tags=["Account"], summary="Who am I?",
         responses=examples.success(200, "Guest or member", {"guest": True}) | _errors(401))
async def who_am_i(visitor: Annotated[Visitor, Depends(visitor_of)]) -> dict:
    """Guest or member."""
    return {"guest": visitor.guest}


@app.delete("/auth/me", status_code=204, tags=["Account"], summary="Delete my account and all my CVs", responses=_errors(401))
async def delete_account(service: Service, owner: Owner, response: Response) -> None:
    """Cannot be undone."""
    await service.delete_account(owner)
    response.delete_cookie(COOKIE)


# ---- CVs


@app.post("/sessions", status_code=201, tags=["CV"], summary="Start a session and analyze the job",
          responses=examples.success(201, "The first question, or the gap analysis", examples.VIEW) | _errors(400, 401, 413, 415, 422, 429, 503))
async def start_session(
    request: Request,
    service: Service,
    owner: Owner,
    name: Annotated[str, Form(min_length=2, max_length=80, examples=["Sana Sample"])],
    job_text: Annotated[str, Form(description="The whole job description, 200 to 15,000 characters")] = "",
    job: Annotated[UploadFile | None, File(description="The job description as a PDF, Word, TXT or MD file, if you do not paste it")] = None,
    cv: Annotated[UploadFile | None, File(description="Path B only: a PDF, Word, TXT or MD CV, up to 4 MB")] = None,
    review_code: Annotated[str, Form(description="Only for the marker")] = "",
) -> dict:
    """With a CV file this takes path B. Without one it takes path A."""
    data = await cv.read(config.CV_FILE_MAX_BYTES + 1) if cv and cv.filename else None
    job_data = await job.read(config.CV_FILE_MAX_BYTES + 1) if job and job.filename else None
    session = await service.start(owner=owner, network=network_of(request), name=name, job_text=job_text,
                                  cv_file=data, job_file=job_data, review_code=review_code)
    return await service.view(owner, session)


@app.get("/sessions", tags=["CV"], summary="My CVs",
         responses=examples.success(200, "Newest first", [examples.LISTED]) | _errors(401))
async def list_sessions(service: Service, owner: Owner) -> list[dict]:
    """Only the CVs of the visitor behind the token."""
    return await service.list_sessions(owner)


@app.get("/sessions/{session}", tags=["CV"], summary="Stage, question, gap analysis and facts", responses=examples.success(200, "The session so far", examples.VIEW) | _errors(401, 404))
async def read_session(service: Service, owner: Owner, session: Session) -> dict:
    """Everything known so far."""
    return await service.view(owner, session)


@app.post("/sessions/{session}/answers", tags=["CV"], summary="Answer the current question",
          responses=examples.success(200, "Saved, with the next question", examples.VIEW) | _errors(401, 404, 409, 422, 429, 503))
async def send_answer(service: Service, owner: Owner, session: Session, body: AnswerIn) -> dict:
    """Send the question's number with the answer. Set `enough` to end the interview."""
    return await service.answer(owner, session, body.question, body.answer, body.enough)


@app.post("/sessions/{session}/cv", status_code=201, tags=["CV"], summary="Write, check and score the CV",
          responses=examples.success(201, "The CV is ready", examples.DONE) | _errors(401, 404, 409, 422, 429, 503))
async def make_cv(service: Service, owner: Owner, session: Session, body: ReviewIn) -> dict:
    """Takes the reviewed facts. Safe to send again if the connection was lost."""
    return await service.generate(owner, session, body)


@app.post("/sessions/{session}/continue", tags=["CV"], summary="Carry on after a failure",
          responses=examples.success(200, "The session after the step", examples.VIEW) | _errors(401, 404, 409, 429, 503))
async def continue_session(service: Service, owner: Owner, session: Session) -> dict:
    """Runs the step that failed again. Your answers are not needed a second time."""
    return await service.carry_on(owner, session)


@app.get("/sessions/{session}/activity", tags=["CV"], summary="Each agent's steps and every verdict", responses=examples.success(200, "Steps and verdicts", examples.ACTIVITY) | _errors(401, 404))
async def read_activity(service: Service, owner: Owner, session: Session) -> dict:
    """Also works while the CV is being written."""
    return await service.activity(owner, session)


@app.get("/sessions/{session}/report", tags=["CV"], summary="ATS report and change log", responses=examples.success(200, "The report", examples.REPORT) | _errors(401, 404, 409))
async def read_report(service: Service, owner: Owner, session: Session) -> dict:
    """The score, matched and missing needs. Path B adds the score before and the change log."""
    view = await service.view(owner, session)
    if not view["report"]:
        raise AppError(409, "cv_not_ready", "The CV is not ready yet.")
    return view["report"]


@app.post("/sessions/{session}/letter", status_code=201, tags=["CV"], summary="Write and check a cover letter",
          responses=examples.success(201, "The letter is ready", examples.DONE) | _errors(401, 404, 409, 429, 503))
async def make_letter(service: Service, owner: Owner, session: Session) -> dict:
    """Uses the same confirmed facts as the CV, and the same Fact-Checker."""
    return await service.write_letter(owner, session)


FILES = {"pdf": "application/pdf",
         "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}


Template = Annotated[str, Query(description="simple, classic or modern", pattern=f"^({'|'.join(LOOKS)})$")]


def _download(data: bytes, name: str, kind: str) -> Response:
    return Response(data, media_type=FILES[kind], headers={"Content-Disposition": f'attachment; filename="{name}.{kind}"'})


@app.get("/sessions/{session}/cv.pdf", tags=["Files"], summary="Download the CV as a PDF",
         responses=_errors(401, 404, 409), response_class=Response)
async def pdf_file(service: Service, owner: Owner, session: Session, template: Template = "simple") -> Response:
    """Made from the checked lines when you ask for it."""
    return _download(await service.file(owner, session, "pdf", template), "My-CV", "pdf")


@app.get("/sessions/{session}/cv.docx", tags=["Files"], summary="Download the CV as a Word file",
         responses=_errors(401, 404, 409), response_class=Response)
async def word_file(service: Service, owner: Owner, session: Session, template: Template = "simple") -> Response:
    """The same lines as the PDF, ready to edit."""
    return _download(await service.file(owner, session, "docx", template), "My-CV", "docx")


@app.get("/sessions/{session}/letter.pdf", tags=["Files"], summary="Download the cover letter as a PDF",
         responses=_errors(401, 404, 409), response_class=Response)
async def letter_pdf(service: Service, owner: Owner, session: Session, template: Template = "simple") -> Response:
    """In the same design as the CV."""
    return _download(await service.letter_file(owner, session, "pdf", template), "My-cover-letter", "pdf")


@app.get("/sessions/{session}/letter.docx", tags=["Files"], summary="Download the cover letter as a Word file",
         responses=_errors(401, 404, 409), response_class=Response)
async def letter_word(service: Service, owner: Owner, session: Session, template: Template = "simple") -> Response:
    """In the same design as the CV."""
    return _download(await service.letter_file(owner, session, "docx", template), "My-cover-letter", "docx")


@app.get("/templates", tags=["App"], summary="The designs to choose from",
         responses=examples.success(200, "All of them", [{"id": "simple", "title": "Simple", "about": "Plain and calm."}]))
async def list_templates() -> list[dict]:
    """Every design is one column of real text, so hiring software can read it."""
    return [{"id": key, "title": look.title, "about": look.about} for key, look in LOOKS.items()]


@app.delete("/sessions/{session}", status_code=204, tags=["CV"], summary="Delete the session and everything in it",
            responses=_errors(401, 404))
async def delete_session(service: Service, owner: Owner, session: Session) -> Response:
    """Cannot be undone."""
    await service.delete(owner, session)
    return Response(status_code=204)


@app.get("/health", tags=["App"], summary="Is the app up?",
         responses=examples.success(200, "Everything works", {"status": "ok", "old_sessions_deleted": 0}))
async def health(service: Service) -> dict:
    """Checks the database and deletes sessions over 7 days old."""
    return {"status": "ok", "old_sessions_deleted": await service.clean_up()}


# The pages come last, so every address above wins. Without a build, only the API runs.
if PAGES.exists():
    app.frontend("/", directory=PAGES, fallback=None)
