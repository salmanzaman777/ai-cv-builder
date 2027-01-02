"""What the app can do, step by step. The routes and the pages both call this and hold no logic."""

import asyncio
import logging
import secrets
import time
from contextlib import asynccontextmanager

from langgraph.types import Command

from app import config, interview
from app.llm import BadReply, FreeUnitsUsedUp, ModelClient, ModelUnavailable, OutOfTime, deadline
from app.graph import build_graph, letter_step, review_step
from app.parsing.files import CvFileError, read_job_file
from app.parsing.intake import RIGHT_TO_LEFT, take_in_cv
from app.parsing.privacy import hide_contact
from app.rendering.document import CvDocument, Letter, contact_line
from app.rendering.pdf import make_letter_pdf, make_pdf
from app.rendering.word import make_docx, make_letter_docx
from app.schemas import Fact, Match, ReviewIn
from app.store import Store, short_hash
from app.tracing import flush, trace_labels

log = logging.getLogger("cv.service")


class AppError(Exception):
    """A problem with a reply code, a short name for programs and a sentence for people."""

    def __init__(self, status: int, code: str, message: str):
        super().__init__(code)
        self.status, self.code, self.message = status, code, message


NOT_FOUND = AppError(404, "not_found", "I cannot find this session. It may have been deleted.")
BUSY = AppError(409, "still_working", "I am still working on your last answer. One moment, please.")
NO_MODEL = AppError(503, "model_unavailable",
                    "This is taking longer than usual. Your answers are saved. Try again.")
NOT_STARTED = AppError(503, "model_unavailable",
                       "I could not read this job just now. This try does not count. Please try again in a minute.")
FULL = AppError(429, "daily_limit",
                "Today's free limit is reached. Your work is saved. Please come back after 5 AM (Karachi time).")


class CvService:
    """Everything a visitor can ask for."""

    def __init__(self, store: Store, saver, model: ModelClient, review_code: str = ""):
        self.store, self.saver, self.review_code = store, saver, review_code
        self.graph = build_graph(model, saver)

    # ------------------------------------------------------------ Starting

    async def start(self, *, owner: str, network: str, name: str, job_text: str,
                    cv_file: bytes | None = None, job_file: bytes | None = None,
                    review_code: str = "") -> str:
        """Check the input, count it, analyze the job and return the session number."""
        if job_file is not None and not job_text.strip():
            try:
                job_text = read_job_file(job_file)
            except CvFileError as error:
                raise AppError(error.status, error.code, error.message) from error
        job_text, name = job_text.strip(), " ".join(name.split())
        if len(job_text) < config.JOB_TEXT_MIN:
            raise AppError(400, "job_text_too_short", "Please paste the whole job description, at least 200 characters.")
        if len(job_text) > config.JOB_TEXT_MAX:
            raise AppError(422, "job_text_too_long", "This text is over 15,000 characters. Please paste only the job description.")
        given = {"job_text": job_text, "contact": {"name": name}}
        if cv_file is not None:
            try:
                given |= take_in_cv(cv_file, name)
            except CvFileError as error:
                raise AppError(error.status, error.code, error.message) from error
        counted = await self._count_new_cv(owner, network, review_code)
        session, path = secrets.token_urlsafe(18), "B" if cv_file is not None else "A"
        await self.store.add(session, short_hash(owner), path)
        try:
            await self._run(session, path, {"given": given}, "start")
            state = await self._state(session)
            if not state.values["job"]["is_job_ad"]:
                raise AppError(400, "not_a_job", "This does not look like a job description. Please paste the full text of the job ad.")
        except Exception as error:
            await self._forget(session)
            for key in counted:
                await self.store.give_back(key)
            if error is NO_MODEL:  # its words "your answers are saved" are not true here
                raise NOT_STARTED from error
            raise
        await self.store.release(session, 1)
        return session

    async def _count_new_cv(self, owner: str, network: str, review_code: str) -> list[str]:
        """Take one place from today's allowance, or say that it is used up."""
        if review_code and self.review_code and secrets.compare_digest(review_code.encode(), self.review_code.encode()):
            wanted = [("reserved", config.NEW_CVS_RESERVED)]
        else:
            if await self.store.units_today() >= config.UNITS_PUBLIC:
                raise FULL
            wanted = [(f"browser:{short_hash(owner)}", config.NEW_CVS_PER_BROWSER),
                      (f"network:{short_hash(network)}", config.NEW_CVS_PER_NETWORK),
                      ("public", config.NEW_CVS_PUBLIC)]
        taken: list[str] = []
        for key, limit in wanted:
            if not await self.store.take(key, limit):
                for done in taken:
                    await self.store.give_back(done)
                raise FULL
            taken.append(key)
        return taken

    # ------------------------------------------------------------ Interview and writing

    async def answer(self, owner: str, session: str, number: int, text: str, stop: bool = False) -> dict:
        """Save one answer, by question number, and return the next question."""
        row = await self._find(owner, session)
        text = text.strip()
        if not stop and not text:
            raise AppError(422, "empty_answer", "Please type an answer, or press I don't have this.")
        if len(text) > config.ANSWER_MAX:
            raise AppError(422, "answer_too_long", "Please keep each answer under 2,000 characters.")
        if RIGHT_TO_LEFT.search(text):
            raise AppError(422, "script_not_supported", "Please answer in English. I cannot print other scripts yet.")
        waiting = (await self._state(session)).next
        if waiting not in (("ask",), ("save_answer",)):
            raise AppError(409, "no_question_open", "The interview is complete.")
        if not await self.store.lock(session, number):
            raise BUSY if row["busy"] else AppError(409, "already_answered", "This question already has an answer.")
        value = Command(resume={"answer": text, "stop": stop}) if waiting == ("ask",) else None
        await self._run(session, row["path"], value, "answer")
        return await self.view(owner, session)

    async def save_review(self, owner: str, session: str, review: ReviewIn) -> None:
        """Keep the confirmed facts. Writing starts with `carry_on`."""
        row = await self._find(owner, session)
        state = await self._state(session)
        if state.next in (("ask",), ("save_answer",)):
            raise AppError(409, "interview_not_complete", "Please finish the interview first, or press That is enough.")
        if state.next != ("review",):
            return  # already confirmed: the same request was sent twice
        kept = _apply_review(state.values, review)
        if not await self.store.lock(session, row["question"]):
            raise BUSY
        try:
            step = review_step(state.values, kept)
            await self.graph.aupdate_state(_config(session), step, as_node="review")
        finally:
            await self.store.release(session, row["question"])

    async def generate(self, owner: str, session: str, review: ReviewIn) -> dict:
        """Take the confirmed facts, then write, check and score. Safe to send again."""
        await self.save_review(owner, session, review)
        return await self.carry_on(owner, session)

    async def write_letter(self, owner: str, session: str) -> dict:
        """Write and check a cover letter for a finished CV."""
        row = await self._find(owner, session)
        state = await self._state(session)
        if state.next or not (state.values.get("report") or {}).get("document"):
            raise AppError(409, "cv_not_ready", "Please finish the CV first. The letter uses the same facts.")
        if (state.values.get("letter") or {}).get("body"):
            return await self.view(owner, session)  # already written: the same request was sent twice
        if not await self.store.lock(session, row["question"]):
            raise BUSY
        try:
            await self.graph.aupdate_state(_config(session), letter_step(), as_node="ats_score")
        except Exception:
            await self.store.release(session, row["question"])
            raise
        await self._run(session, row["path"], None, "letter")
        return await self.view(owner, session)

    async def carry_on(self, owner: str, session: str) -> dict:
        """The Continue button: run the step that failed again, with nothing new."""
        row = await self._find(owner, session)
        state = await self._state(session)
        if state.next and state.next not in (("ask",), ("review",)):
            if not await self.store.lock(session, row["question"]):
                raise BUSY
            await self._run(session, row["path"], None, "continue")
        return await self.view(owner, session)

    async def _run(self, session: str, path: str, value, action: str) -> None:
        """Run the graph until it pauses or ends. Every step is saved before the next one starts."""
        began = time.monotonic()
        time_token = deadline.set(began + config.LAST_MODEL_START)
        label_token = trace_labels.set({"session": session, "path": path, "action": action})
        before = len((await self._state(session)).values.get("activity", []))
        try:
            async with self._keep_lock(session):
                await self.graph.ainvoke(value, _config(session), durability="sync")
        except (ModelUnavailable, BadReply, OutOfTime) as error:
            log.error("session=%s action=%s stopped=%s", session, action, type(error).__name__)
            raise (FULL if isinstance(error, FreeUnitsUsedUp) else NO_MODEL) from error
        finally:
            deadline.reset(time_token)
            trace_labels.reset(label_token)
            state = (await self._state(session)).values
            steps = state.get("activity", [])[before:]
            await self.store.add_units(sum(s.get("units", 0) for s in steps))
            await self.store.release(session, state.get("questions_asked", 0) + 1 - _unread(await self._state(session)))
            for step in steps:
                log.info("session=%s step=%s seconds=%s units=%s", session, step["who"],
                         step.get("seconds", 0), step.get("units", 0))
            log.info("session=%s action=%s seconds=%.1f", session, action, time.monotonic() - began)
            await flush()

    @asynccontextmanager
    async def _keep_lock(self, session: str):
        """Renew the lock while the work goes on, so a second request cannot start."""

        async def renew() -> None:
            while True:
                await asyncio.sleep(config.LOCK_SECONDS / 3)
                await self.store.renew(session)

        task = asyncio.create_task(renew())
        try:
            yield
        finally:
            task.cancel()

    # ------------------------------------------------------------ Reading and deleting

    async def view(self, owner: str, session: str) -> dict:
        """Everything a page or a program may see about one session."""
        row = await self._find(owner, session)
        state = await self._state(session)
        s = state.values
        matches = [Match(**m) for m in s.get("matches", [])]
        turn = s.get("turn") or {}
        report = {k: v for k, v in (s.get("report") or {}).items() if k != "document"}
        return {
            "id": session, "path": row["path"], "stage": _stage(state.next, row["busy"]),
            "role": s.get("job", {}).get("role", ""),
            "question": {"number": s["questions_asked"] + 1, "of_up_to": config.MAX_QUESTIONS,
                         "text": turn["question"], "why": turn.get("why", ""), "note": turn.get("note", "")}
            if state.next == ("ask",) else None,
            "open_topics": sum(t["open"] for t in s.get("topics", [])),
            "chat": s.get("chat", []),
            "gap_analysis": [m.model_dump() for m in matches],
            "weak_match": interview.is_weak_match(matches) and state.next != ("ask",),
            "facts": s.get("facts", []), "contact": s.get("given", {}).get("contact", {}),
            "report": report if (s.get("report") or {}).get("document") else None,
            "document": (s.get("report") or {}).get("document"),
            "letter": _letter_view(s),
        }

    async def list_sessions(self, owner: str) -> list[dict]:
        """This visitor's CVs, newest first."""
        found = []
        for row in await self.store.sessions_of(short_hash(owner)):
            state = await self._state(row["id"])
            found.append({"id": row["id"], "path": row["path"], "created_at": row["created_at"].isoformat(),
                          "role": state.values.get("job", {}).get("role", ""), "stage": _stage(state.next, False),
                          "score": ((state.values.get("report") or {}).get("score_after") or {}).get("total")})
        return found

    async def delete_account(self, owner: str) -> None:
        """Delete every CV of this visitor, then the account itself."""
        for row in await self.store.sessions_of(short_hash(owner)):
            await self._forget(row["id"])
        await self.store.delete_user(owner)

    async def activity(self, owner: str, session: str) -> dict:
        """Each agent's steps and every verdict, also while the work goes on."""
        row = await self._find(owner, session)
        state = await self._state(session)
        return {"stage": _stage(state.next, row["busy"]), "steps": state.values.get("activity", []),
                "verdicts": state.values.get("verdicts", []),
                "letter_verdicts": (state.values.get("letter") or {}).get("verdicts", [])}

    async def document(self, owner: str, session: str) -> CvDocument:
        """The finished CV."""
        await self._find(owner, session)
        state = await self._state(session)
        document = (state.values.get("report") or {}).get("document")
        if not document:
            raise AppError(409, "cv_not_ready", "The CV is not ready yet.")
        return CvDocument(**document)

    async def file(self, owner: str, session: str, kind: str, template: str = "simple") -> bytes:
        """The PDF or the Word file, made fresh from the checked lines. Nothing is stored."""
        document = await self.document(owner, session)
        return await asyncio.to_thread(make_pdf if kind == "pdf" else make_docx, document, template)

    async def letter_file(self, owner: str, session: str, kind: str, template: str = "simple") -> bytes:
        """The cover letter as a PDF or a Word file, in the same design as the CV."""
        await self._find(owner, session)
        state = (await self._state(session)).values
        if not _letter_view(state) or not state["letter"]["body"]:
            raise AppError(409, "letter_not_ready", "There is no cover letter yet.")
        return await asyncio.to_thread(make_letter_pdf if kind == "pdf" else make_letter_docx, _letter(state), template)

    async def delete(self, owner: str, session: str) -> None:
        """Delete the session and everything in it."""
        await self._find(owner, session)
        await self._forget(session)

    async def clean_up(self) -> int:
        """Delete sessions over 7 days old. The hourly check calls this."""
        old = await self.store.old_sessions()
        for session in old:
            await self._forget(session)
        await self.store.forget_old_counts()
        return len(old)

    async def _forget(self, session: str) -> None:
        await self.saver.adelete_thread(session)
        await self.store.delete(session)

    async def _find(self, owner: str, session: str) -> dict:
        row = await self.store.find(session, short_hash(owner)) if owner else None
        if row is None:
            raise NOT_FOUND
        return row

    async def _state(self, session: str):
        return await self.graph.aget_state(_config(session))


def _letter(state: dict) -> Letter:
    """The checked sentences with the fixed first and last lines."""
    contact, letter = state["given"]["contact"], state["letter"]
    return Letter(name=contact.get("name", ""), contact=contact_line(contact), role=letter["role"],
                  company=letter["company"], body=letter["body"])


def _letter_view(state: dict) -> dict | None:
    """The letter for the page, or None if there is none or it is still being written."""
    letter = state.get("letter") or {}
    if "body" not in letter:
        return None
    return {"paragraphs": _letter(state).paragraphs() if letter["body"] else [], "removed": letter["removed"]}


def _config(session: str) -> dict:
    return {"configurable": {"thread_id": session}, "recursion_limit": 80}


def _unread(state) -> int:
    """1 when an answer was taken but its step failed, so the same number may be sent again."""
    return 1 if state.next == ("save_answer",) else 0


def _stage(waiting: tuple, busy: bool) -> str:
    """One word for where the session stands."""
    if waiting == ("ask",) and not busy:
        return "interview"
    if waiting == ("review",) and not busy:
        return "review"
    if not waiting:
        return "done"
    return "working" if busy else "stopped"


def _apply_review(state: dict, review: ReviewIn) -> dict:
    """Turn the candidate's edits into confirmed facts."""
    changes = {c.id: c for c in review.facts}
    contact = {k: " ".join(v.split()) for k, v in review.contact.model_dump().items()}
    name = contact["name"]
    facts: list[Fact] = []
    for saved in (Fact(**f) for f in state["facts"]):
        change = changes.get(saved.id)
        if change is None:
            facts.append(saved)
            continue
        # `fixed` is only printed, so an employer stays as typed. The AI reads `text`, where the name is hidden.
        fixed = {k: hide_contact(v.strip()) for k, v in change.fixed.items() if k in FIXED_FIELDS and v.strip()}
        text = hide_contact(change.text.strip(), name) if change.text is not None else saved.text
        edited = bool(text and text != saved.text) or bool(change.fixed and fixed != saved.fixed)
        if edited:
            if change.fixed and saved.kind in ("job", "education", "certificate"):
                text = hide_contact(_fixed_text(saved.kind, fixed), name)
            saved = saved.model_copy(update={
                "text": text, "fixed": fixed if change.fixed else saved.fixed, "source": "edit",
                "where": "Your review", "quote": text})
        facts.append(saved.model_copy(update={"confirmed": change.confirmed and bool(text)}))
    number = max((int(f.id[1:]) for f in facts), default=0)
    for text in review.added:
        if text.strip():
            number += 1
            clean = hide_contact(text.strip(), name)
            facts.append(Fact(id=f"F{number}", kind="other", text=clean, source="edit",
                              where="Your review", quote=clean, confirmed=True))
    kept = {f.id for f in facts if f.confirmed}
    if any(f.id in kept and f.contradicts in kept for f in facts):
        raise AppError(422, "choose_one", "Two of your facts disagree. Please keep only the right one.")
    if not kept:
        raise AppError(422, "no_facts", "Please keep at least one fact, so there is something to write about.")
    if any(RIGHT_TO_LEFT.search(v) for v in [*contact.values(), *(f.text for f in facts if f.confirmed)]):
        raise AppError(422, "script_not_supported", "Please use Latin letters. I cannot print other scripts yet.")
    return {"facts": [f.model_dump() for f in facts], "contact": contact}


FIXED_FIELDS = {"title", "employer", "start", "end", "name", "place", "date"}


def _fixed_text(kind: str, fixed: dict[str, str]) -> str:
    """The sentence for an edited job or degree."""
    if kind == "job":
        line = ", ".join(v for v in (fixed.get("title"), fixed.get("employer")) if v)
        dates = " to ".join(v for v in (fixed.get("start"), fixed.get("end")) if v)
        return f"{line} ({dates})" if dates else line
    return ", ".join(v for v in (fixed.get("name"), fixed.get("place"), fixed.get("date")) if v)
