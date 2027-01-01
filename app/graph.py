"""The map of steps. Code picks the path and stops both loops; the agents only read and write."""

import logging
import operator
import re
import time
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from app import config, interview
from app.agents import fact_checker, interviewer, job_analyst, letter_writer, writer
from app.facts import in_words, keep_proven
from app.guardrails import (
    NUMBER_WORDS, SMALL_WORDS, check_about_job, check_claim, fact_words, is_quoted_from, leaks_secret, names_in, numbers_in,
    plain)
from app.llm import ModelClient, Reply
from app.parsing.privacy import hide_contact
from app.rendering.document import build_document, drop_last_line
from app.rendering.pdf import most_pages
from app.schemas import Claim, Fact, JobProfile, Match, Topic, Verdict
from app.scoring.ats import score
from app.scoring.changes import change_log
from app.scoring.side_by_side import side_by_side

log = logging.getLogger("cv.graph")
OFF_TOPIC = "I can only help with your CV for this job. Here is the question again."
ABOUT_THEM = re.compile(r"\b(candidate|applicant|they|their|them)\b", re.I)  # talks about the person


class State(TypedDict, total=False):
    """Everything one run knows. Private text sits inside dicts and lists, so it is encrypted."""

    given: dict  # job text, CV text without contact details, contact details
    job: dict  # JobProfile
    facts: list[dict]  # Fact
    matches: list[dict]  # Match
    topics: list[dict]  # Topic
    turn: dict  # the question on the screen and the last answer
    chat: Annotated[list, operator.add]  # finished questions and answers
    questions_asked: int  # stops at 12
    tries: int  # stops at 3
    draft: list[dict]  # lines that passed
    pending: list[dict]  # lines waiting for a check
    failed: list[dict]  # lines that failed this round, with the reason
    verdicts: Annotated[list, operator.add]  # Verdict
    report: dict  # score, change log, removed lines
    letter: dict  # the cover letter, only when the candidate asks for one
    activity: Annotated[list, operator.add]  # what each agent did, for the panel


# ---------------------------------------------------------------- Which way next?


def pick_path(s: State) -> list[str]:
    """The input decides. With a CV, the job and the CV are read side by side."""
    if s["given"].get("cv_text"):
        return ["analyze_job", "read_cv"]
    return ["analyze_job"]


def after_job(s: State) -> str:
    """Stop here if the text is not a job description."""
    return "match" if s["job"]["is_job_ad"] else END


def units_spent(s: State) -> float:
    """What this CV has cost so far, in Cloudflare units."""
    return sum(step.get("units", 0) for step in s.get("activity", []))


def next_step(s: State) -> str:
    """Ask again only if a question is left and fewer than 12 were asked."""
    more = bool(s["turn"].get("question")) and units_spent(s) < config.UNITS_PER_CV * 0.7
    return "ask" if more and s["questions_asked"] < config.MAX_QUESTIONS else "sum_up"


def after_check(s: State) -> str:
    """Failed lines go back to the Writer, three tries at most. Then code removes them."""
    if not s["failed"]:
        return "ats_score"
    again = s["tries"] < config.MAX_WRITER_TRIES and units_spent(s) < config.UNITS_PER_CV
    return "write" if again else "remove_lines"


def after_score(s: State) -> str:
    """The CV is ready. Go on only if the candidate asked for a cover letter."""
    return "write_letter" if s.get("letter", {}).get("wanted") else END


def after_letter_check(s: State) -> str:
    """The same rule as for the CV: three tries, then the failed sentences are left out."""
    letter = s["letter"]
    again = letter["tries"] < config.MAX_WRITER_TRIES and units_spent(s) < config.UNITS_PER_CV
    return "write_letter" if letter["failed"] and again else "finish_letter"


# ---------------------------------------------------------------- The steps


def ask(s: State) -> dict:
    """Pause for the candidate. No model call may stand here: a paused step runs again."""
    reply = interrupt({"question": s["turn"]["question"]})
    return {"turn": {**s["turn"], "answer": reply.get("answer", ""), "stop": reply.get("stop", False)},
            "questions_asked": s["questions_asked"] + 1}


def review(s: State) -> dict:
    """Pause until the candidate confirms the facts and presses Generate."""
    return review_step(s, interrupt({"review": True}))


def review_step(s: State, kept: dict) -> dict:
    """Take the confirmed facts and start the writing loop from zero."""
    return {"facts": kept["facts"], "given": {**s["given"], "contact": kept["contact"]},
            "turn": {}, "tries": 0, "draft": [], "failed": [], "report": {}, "letter": {}}


def remove_lines(s: State) -> dict:
    """Leave out every line that still fails when the tries are used up. Its true facts stay, in the person's words.

    Each fact goes under its own job, not where the refused line stood, and passes the same code check as any line.
    """
    failed, facts = [f["claim"] for f in s["failed"]], {f.id: f for f in _facts(s) if f.confirmed}
    job, saved = JobProfile(**s["job"]), []
    for line in failed:
        for fact in [facts[i] for i in line["fact_ids"] if i in facts]:
            own = _own_line(fact)
            if own and not check_claim(own, facts, job) and not _told(own.model_dump(), [*s["draft"], *saved]):
                saved.append({**own.model_dump(), "place": line["place"]})
    draft = sorted(_without_repeats(saved, s["draft"]), key=lambda line: line["place"])
    saved = [line for line in saved if line in draft]
    said = f"Removed {_many(len(failed), 'line')} that kept failing"
    if saved:
        said += f", kept {_many(len(saved), 'fact')} in the person's own words"
    return {"failed": [], "report": {"removed": [line["text"] for line in failed]}, "draft": draft,
            "verdicts": [Verdict(claim=line["text"], fact_ids=line["fact_ids"], supported=True, by="code",
                                 reason="These are the person's own words", attempt=s["tries"]).model_dump() for line in saved],
            "activity": [_code_step("Line remover", said)]}


def ats_score(s: State) -> dict:
    """Fit the CV on two pages, score it, and for path B list what changed."""
    facts, draft = _facts(s), [Claim(**{k: v for k, v in c.items() if k != "place"}) for c in s["draft"]]
    job, matches = JobProfile(**s["job"]), [Match(**m) for m in s["matches"]]
    given, shortened = s["given"], 0
    document = build_document(draft, facts, given["contact"])
    pages = most_pages(document)
    while pages > 2 and (shorter := drop_last_line(draft, facts)):
        draft, shortened = shorter, shortened + 1
        document = build_document(draft, facts, given["contact"])
        pages = most_pages(document)
    after = score(job, document.text(), pages=pages, simple_layout=True, has_contact=bool(document.contact))
    old = given.get("old_file")
    before = score(job, given["cv_text"], pages=old["pages"], simple_layout=old["simple_layout"],
                   has_contact=old["has_contact"]) if old else None
    must = [m for m in matches if m.must_have]
    report = {
        "removed": s.get("report", {}).get("removed", []),
        "score_after": after, "score_before": before, "pages": pages, "shortened": shortened,
        "changes": change_log(draft, facts, matches) if old else [],
        "side_by_side": side_by_side(draft, facts, matches) if old else [],
        "weak_match": interview.is_weak_match(matches),
        "must_matched": sum(m.status == "matched" for m in must), "must_total": len(must),
        "document": document.model_dump(),
    }
    said = f"{before['total']} before, {after['total']} after" if before else f"{after['total']} of 100"
    return {"draft": [c.model_dump() for c in draft], "report": report,
            "activity": [_code_step("ATS score", said)]}


def letter_step() -> dict:
    """What the state needs before a cover letter can be written."""
    return {"letter": {"wanted": True, "tries": 0, "draft": [], "pending": [], "failed": [], "verdicts": []}}


def finish_letter(s: State) -> dict:
    """Join the sentences that passed. A paragraph with no proof about the person is left out."""
    letter, job, body = s["letter"], s["job"], []
    for number in range(1, 5):
        lines = [line for line in letter["draft"] if line["paragraph"] == number]
        if any(line["about"] == "me" for line in lines):
            body.append(" ".join(line["text"] for line in lines))
    removed = [f["line"]["text"] for f in letter["failed"]]

    def as_in_the_ad(text: str) -> str:
        return text if is_quoted_from(text, s["given"]["job_text"]) else ""

    said = f"{_many(len(body), 'paragraph')}, removed {_many(len(removed), 'sentence')}"
    return {"letter": {"wanted": False, "body": body, "removed": removed, "verdicts": letter["verdicts"],
                       "role": as_in_the_ad(job["role"]), "company": as_in_the_ad(job.get("company", ""))},
            "activity": [_code_step("Cover letter", said)]}


class Steps:
    """The steps that call a model. The client is passed in, so tests can use a stand-in."""

    def __init__(self, model: ModelClient):
        self.model = model

    async def analyze_job(self, s: State) -> dict:
        """Agent 1 lists what the employer wants."""
        reply = await job_analyst.analyze_job(self.model, s["given"]["job_text"])
        job = reply.data
        must = sum(n.must_have for n in job.needs)
        said = (f"{must} must-haves, {len(job.needs) - must} nice-to-haves" if job.is_job_ad
                else "This is not a job description")
        return {"job": job.model_dump(), "questions_asked": 0, "tries": 0,
                "activity": [_step("Job analyst", said, reply)]}

    async def read_cv(self, s: State) -> dict:
        """Agent 2, path B only: list the facts in the CV."""
        text = s["given"]["cv_text"]
        reply = await interviewer.read_cv(self.model, text)
        facts, _, dropped = keep_proven(reply.data, text, "cv", "CV", [])
        said = f"Read {len(facts)} facts from the CV"
        if dropped:
            said += f", dropped {len(dropped)} that were not word for word"
        return {"facts": [f.model_dump() for f in facts], "activity": [_step("Interviewer", said, reply)]}

    async def match(self, s: State) -> dict:
        """Compare the job with the facts and plan the interview."""
        job, facts = JobProfile(**s["job"]), _facts(s)
        matches = interview.first_matches(job)
        steps = []
        if s["given"].get("cv_text"):
            matches, reply = await self._compare(matches, facts, job)
            topics = interview.topics_for_old_cv(matches)
            steps = [_step("Interviewer", _match_words(matches), reply)]
        else:
            topics = interview.topics_for_new_cv(matches)
            steps = [_code_step("Interview plan", f"{len(topics)} topics, at most {config.MAX_QUESTIONS} questions")]
        return {"facts": [f.model_dump() for f in facts], "matches": [m.model_dump() for m in matches],
                "topics": [t.model_dump() for t in topics], "turn": _turn(interview.first_open(topics)),
                "activity": steps}

    async def save_answer(self, s: State) -> dict:
        """Agent 2 turns the answer into facts and writes the next question."""
        turn = s["turn"]
        if turn.get("stop"):
            return {"turn": {}, "activity": [_code_step("Interview", "Ended early with the button That is enough")]}
        facts, matches = _facts(s), [Match(**m) for m in s["matches"]]
        topics = [Topic(**t) for t in s["topics"]]
        topic = next(t for t in topics if t.id == turn["topic"])
        topic.asked += 1
        allowed = topic.asked < config.MAX_ASKS_PER_TOPIC
        number = s["questions_asked"]
        answer = hide_contact(turn["answer"], s["given"]["contact"].get("name", ""))
        earlier = [c["question"] for c in s.get("chat", [])] + [turn["question"]]
        reply = await interviewer.read_answer(
            self.model, role=s["job"]["role"], matches=matches, facts=facts, topic=topic,
            open_topics=[t for t in topics if t.open and t.id != topic.id],
            question=turn["question"], answer=answer, follow_up_allowed=allowed,
            earlier_questions=earlier,
        )
        read = reply.data
        new, needs, _ = ([], {}, []) if read.answer_is == "off_topic" else keep_proven(
            read.found, answer, "answer", f"Question {number}", facts, asked=turn["question"])
        matches = _add_matches(matches, needs)
        stay = allowed and (read.answer_is == "off_topic" or (
            read.follow_up and read.answer_is in ("vague", "dont_have")))
        # A must-have is asked about at least once, unless a fact has already settled it.
        too_soon = {t.id for t in topics if t.need and not t.asked}
        closed = (set(read.closed_topics) - too_soon) | (set() if stay else {topic.id})
        closed -= {topic.id} if stay else set()
        # What the model expected to ask about next, before code adds what the facts settled.
        expected = topic if stay else next((t for t in topics if t.open and t.id not in closed), None)
        has_job = any(f.kind == "job" for f in [*facts, *new])
        topics = interview.close_topics(topics, closed, matches, has_job)
        following = topic if stay else interview.first_open(topics)
        if read.answer_is == "off_topic" and stay:
            next_turn = {**_turn(topic), "question": turn["question"], "note": OFF_TOPIC}
        else:
            next_turn = _turn(following)
            same = following and expected and following.id == expected.id
            # After the last ask, the model may still chase the old topic. Then the planned question is used.
            still_chasing = not stay and (read.follow_up or read.answer_is == "vague")
            # A need is asked about by name, not with "Is there anything else?" or a question about another need.
            named = stay or not (following and following.need) or _names(following.about, read.question)
            if same and not still_chasing and named and interviewer.usable(read.question, earlier):
                next_turn["question"] = read.question
                if read.why and not leaks_secret(read.why) and not ABOUT_THEM.search(read.why):
                    next_turn["why"] = read.why
        said = f"Question {number}: saved {_many(len(new), 'fact')}"
        if read.answer_is != "clear":
            said += {"vague": ", the answer was short", "dont_have": ", accepted that it is missing",
                     "off_topic": ", the reply was not about the CV"}[read.answer_is]
        return {
            "facts": [f.model_dump() for f in [*facts, *new]],
            "matches": [m.model_dump() for m in matches], "topics": [t.model_dump() for t in topics],
            "turn": next_turn,
            "chat": [{"question": turn["question"], "why": turn.get("why", ""), "answer": turn["answer"],
                      "saved": [f.id for f in new]}],
            "activity": [_step("Interviewer", said, reply)],
        }

    async def sum_up(self, s: State) -> dict:
        """After the last answer, compare the job with every fact once more."""
        if not s["questions_asked"]:
            return {"turn": {}}
        matches, reply = await self._compare(
            [Match(**m) for m in s["matches"]], _facts(s), JobProfile(**s["job"]))
        return {"turn": {}, "matches": [m.model_dump() for m in matches],
                "activity": [_step("Interviewer", _match_words(matches), reply)]}

    async def write(self, s: State) -> dict:
        """Agent 3 writes the lines, or new versions of the ones that failed."""
        facts = [f for f in _facts(s) if f.confirmed]
        attempt = s["tries"] + 1
        reply = await writer.write_lines(
            self.model, JobProfile(**s["job"]), [Match(**m) for m in s["matches"]], facts,
            s["failed"] or None)
        lines = [_right_place(c, facts).model_dump() for c in reply.data.lines if not leaks_secret(c.text)]
        if attempt == 1:
            lines += _own_words(facts, lines)
        places = [f["claim"]["place"] for f in s["failed"]]
        for number, line in enumerate(lines):
            line["place"] = places[min(number, len(places) - 1)] if places else number
        return {"pending": lines, "tries": attempt,
                "activity": [_step("Writer", f"Try {attempt}: wrote {_many(len(lines), 'line')}", reply)]}

    async def check(self, s: State) -> dict:
        """Code compares each line first. Agent 4 judges what is left."""
        facts = {f.id: f for f in _facts(s) if f.confirmed}
        job, attempt = JobProfile(**s["job"]), s["tries"]
        verdicts: list[Verdict] = []
        good, failed, to_judge = [], [], []

        def decide(line: dict, claim: Claim, ok: bool, reason: str, by: str) -> None:
            verdicts.append(Verdict(claim=claim.text, fact_ids=claim.fact_ids, supported=ok,
                                    reason=reason, by=by, attempt=attempt))
            good.append(line) if ok else failed.append({"claim": line, "reason": reason})

        for line in s["pending"]:
            claim = Claim(**{k: v for k, v in line.items() if k != "place"})
            problem = check_claim(claim, facts, job)
            if problem:
                decide(line, claim, False, problem, "code")
            elif _word_for_word(claim, facts):  # an AI can be wrong even here, and two equal texts need no judge
                decide(line, claim, True, "These are the person's own words", "code")
            else:
                to_judge.append((line, claim))
        steps = [_code_step("Code check", f"Refused {len(failed)} of {_many(len(s['pending']), 'line')}")]
        if to_judge:
            reply = await fact_checker.check_lines(self.model, [c for _, c in to_judge], facts)
            given = {v.line: v for v in reply.data.verdicts}
            for number, (line, claim) in enumerate(to_judge, 1):
                verdict = given.get(number)
                decide(line, claim, bool(verdict and verdict.supported),
                       verdict.reason if verdict else "The checker gave no verdict", "fact_checker")
            wrong = sum(not v.supported for v in verdicts if v.by == "fact_checker")
            steps.append(_step("Fact-Checker", f"Refused {wrong} of {_many(len(to_judge), 'line')}", reply))
        good = [line for line in good if not _only_heading(line, facts)]
        if attempt > 1:  # the Writer often sends accepted lines again, in slightly other words
            good = [line for line in good if line["section"] == "skills"
                    or not _told(line, s["draft"], fact_words([facts[i] for i in line["fact_ids"]]))]
        # Only now, so that a refused line can never push out a true one.
        draft = sorted(_without_repeats(good, s["draft"]), key=lambda line: line["place"])
        failed = [f for f in failed if not any(_adds_nothing(f["claim"], line) for line in draft)]
        dropped = len(s["draft"]) + len(s["pending"]) - len(draft) - len(failed)
        if dropped:
            steps.append(_code_step("Repeat check", f"Compared the lines, dropped {dropped} that repeated another"))
        return {"draft": draft, "pending": [], "failed": failed,
                "verdicts": [v.model_dump() for v in verdicts], "activity": steps}

    async def write_letter(self, s: State) -> dict:
        """Agent 5 writes the letter, or new versions of the sentences that failed."""
        letter, facts = s["letter"], [f for f in _facts(s) if f.confirmed and f.kind != "personal"]
        reply = await letter_writer.write_letter(
            self.model, JobProfile(**s["job"]), [Match(**m) for m in s["matches"]], facts, letter["failed"] or None)
        lines = [line.model_dump() for line in reply.data.lines if not leaks_secret(line.text)]
        places = [f["line"]["place"] for f in letter["failed"]]
        for number, line in enumerate(lines):
            line["place"] = places[min(number, len(places) - 1)] if places else number
        attempt = letter["tries"] + 1
        return {"letter": {**letter, "tries": attempt, "pending": lines, "failed": []},
                "activity": [_step("Letter writer", f"Try {attempt}: wrote {len(lines)} sentences", reply)]}

    async def check_letter(self, s: State) -> dict:
        """The same two checks as for the CV: code first, then the Fact-Checker."""
        letter, facts = s["letter"], {f.id: f for f in _facts(s) if f.confirmed}
        job, verdicts, failed, passed, to_judge = JobProfile(**s["job"]), [], [], [], []

        def decide(line: dict, ok: bool, reason: str, by: str) -> None:
            verdicts.append(Verdict(claim=line["text"], fact_ids=line["fact_ids"], supported=ok, reason=reason,
                                    by=by, attempt=letter["tries"]).model_dump())
            passed.append(line) if ok else failed.append({"line": line, "reason": reason})

        for line in letter["pending"]:
            if line["about"] == "job":
                problem = check_about_job(line["text"], s["given"]["job_text"])
                decide(line, not problem, problem or "It speaks only about the job", "code")
            elif not line["fact_ids"]:
                decide(line, False, "It names no fact", "code")
            else:
                claim = Claim(section="summary", text=line["text"], fact_ids=line["fact_ids"])
                if problem := check_claim(claim, facts, job):
                    decide(line, False, problem, "code")
                else:
                    to_judge.append((line, claim))
        steps = [_code_step("Code check", f"Letter: refused {len(failed)} of {len(letter['pending'])} sentences")]
        if to_judge:
            reply = await fact_checker.check_lines(self.model, [c for _, c in to_judge], facts)
            given, before = {v.line: v for v in reply.data.verdicts}, len(failed)
            for number, (line, _) in enumerate(to_judge, 1):
                verdict = given.get(number)
                decide(line, bool(verdict and verdict.supported),
                       verdict.reason if verdict else "The checker gave no verdict", "fact_checker")
            steps.append(_step("Fact-Checker", f"Letter: refused {len(failed) - before} of {len(to_judge)} sentences", reply))
        draft = sorted([*letter["draft"], *passed], key=lambda line: (line["paragraph"], line["place"]))
        return {"letter": {**letter, "draft": draft, "pending": [], "failed": failed,
                           "verdicts": [*letter["verdicts"], *verdicts]}, "activity": steps}

    async def _compare(self, matches: list[Match], facts: list[Fact], job: JobProfile):
        """Ask for the gap table and keep only rows and facts that exist."""
        reply = await interviewer.compare(self.model, matches, facts, job)
        rows, ids = {r.need: r for r in reply.data.matches}, {f.id for f in facts}
        result = []
        for m in matches:
            row = rows.get(m.id)
            if row is None:
                result.append(m)
                continue
            proof = [i for i in row.fact_ids if i in ids]
            status = row.status if proof else "missing"  # no fact, no match
            # A close fact makes a gap worth a question. With no close fact, the agent decides.
            plausible = status == "transferable" or (status == "missing" and row.worth_asking)
            result.append(m.model_copy(update={
                "status": status, "fact_ids": proof, "reason": row.reason,
                "worth_asking": m.must_have and plausible}))
        return result, reply


# ---------------------------------------------------------------- Small helpers


def _facts(s: State) -> list[Fact]:
    return [Fact(**f) for f in s.get("facts", [])]


def _own_words(facts: list[Fact], lines: list[dict]) -> list[dict]:
    """A job the Writer left empty gets the old CV's own duties. An honest line is better than a gap."""
    written = {line["under"] for line in lines if line["section"] == "experience"}
    return [
        Claim(section="experience", text=duty.text, fact_ids=[duty.id], under=job.id).model_dump()
        for job in facts if job.kind == "job" and job.id not in written
        for duty in [f for f in facts if f.kind == "duty" and f.under == job.id and f.source == "cv"][:3]
    ]


FIRST_PERSON = re.compile(r"\b(?:I|my|me|we|our)\b", re.I)
NOT_FOR_A_CV = re.compile(  # not done, only wished for, half a sentence, or with a hidden name in it
    r"^(?:am|and|(?:ha(?:ve|d) )?no|want|would|will|(?:hope|plan|need|like) to)\b"
    r"|\b(?:never|not|cannot)\b|n['\u2019]t\b|\[name\]", re.I)


def _as_cv_line(fact: Fact) -> str:
    """A fact as a CV line: `I ran two shops` becomes `Ran two shops.` Empty if it cannot stand in a CV as it is."""
    said = fact.text.strip().rstrip(".")
    text = re.sub(r"^I(?:['\u2019]ve)?(?: also)? ", "", said, flags=re.I)
    about_me = text != said or said.lower().startswith("we ")  # "we" stays: the work of a team is not one person's
    if fact.kind not in ("duty", "project", "other") or NOT_FOR_A_CV.search(text):
        return ""
    return f"{text[:1].upper()}{text[1:]}." if about_me or not FIRST_PERSON.search(text) else ""


def _word_for_word(claim: Claim, facts: dict[str, Fact]) -> bool:
    """True when the line is one of its facts, without the `I` at the start."""
    said = plain(claim.text).rstrip(".")
    return bool(said) and any(said in (plain(in_words(facts[i])).rstrip("."), plain(_as_cv_line(facts[i])).rstrip(".")) for i in claim.fact_ids)


def _own_line(fact: Fact) -> Claim | None:
    """The fact as a line in its own place: a skill under Skills, work under its job, a project with no job under Projects."""
    if fact.kind == "skill":
        section, under, text = "skills", "", fact.text.strip()
        usable = not FIRST_PERSON.search(text) and not NOT_FOR_A_CV.search(text)
    else:
        section = "projects" if fact.kind == "project" and not fact.under else "experience"
        under, text, usable = fact.under, _as_cv_line(fact), True
    return Claim(section=section, under=under, text=text, fact_ids=[fact.id]) if usable and 2 <= len(text) <= 400 else None


def _told(own: dict, draft: list[dict], facts: str = "") -> bool:
    """True when accepted lines about the same facts hold its numbers, its names and 4 of 5 of its words.

    With the words of its facts given, 2 of 3 are enough, but a missing word may not come from the facts: it can be news.
    """
    said = " ".join(line["text"] for line in draft
                    if line["section"] == own["section"] and set(own["fact_ids"]) & set(line["fact_ids"]))
    words, told, given = ({re.sub(r"(?:ed|ing)$", "", w) for w in _words(plain(text))} for text in (own["text"], said, facts))
    return (numbers_in(own["text"]) <= numbers_in(said) and names_in(own["text"]) <= names_in(said)
            and len(words & told) >= (2 / 3 if facts else 0.8) * len(words) and not (words - told - SMALL_WORDS) & given)


def _only_heading(line: dict, facts: dict[str, Fact]) -> bool:
    """True for `Taught mathematics.` under the heading `Taught mathematics, Example Grammar School`."""
    heading = facts[line["under"]].text if line["section"] == "experience" and line["under"] in facts else ""
    return set(_words(plain(line["text"]))) - SMALL_WORDS <= set(_words(plain(heading)))


def _names(need: str, question: str) -> bool:
    """Does the question use at least one word of the need?"""
    general = {*SMALL_WORDS, "experience", "year", "good", "strong", "similar", "knowledge", "skill"}
    return bool(set(_words(plain(need))) - general & set(_words(plain(question))))


def _right_place(line: Claim, facts: list[Fact]) -> Claim:
    """A work line stands under the job of its facts. Work without a job, such as a study project, goes under Projects."""
    by_id = {f.id: f for f in facts}
    jobs = {f.id for f in facts if f.kind == "job"}
    named = [by_id[i] for i in line.fact_ids if i in by_id]
    if line.section != "experience" or (line.under in jobs and any(line.under in (f.id, f.under) for f in named)):
        return line
    homes = {f.id if f.kind == "job" else f.under for f in named} & jobs
    if len(homes) == 1:
        return line.model_copy(update={"under": homes.pop()})
    return line if homes else line.model_copy(update={"section": "projects", "under": ""})


def _without_repeats(lines: list[dict], draft: list[dict]) -> list[dict]:
    """Add the lines to the draft and say each thing once. A fuller line replaces every line it covers."""
    kept = list(draft)
    for line in lines:
        if not any(_adds_nothing(line, other) for other in kept):
            kept = [other for other in kept if not _adds_nothing(other, line)] + [line]
    return kept


SAME_WORD = NUMBER_WORDS | {"during": "in", "using": "in", "create": "make", "created": "made",
                            "led": "lead", "annually": "year", "yearly": "year"}
JOINS = {"and", "by", "for", "from", "in", "of", "that", "to", "with"}  # a line can end before these and stay true


def _adds_nothing(line: dict, other: dict) -> bool:
    """True only when `other` surely says it too: the same words, or a piece of a fuller line. In doubt, both stay."""
    a, b = (plain(x["text"]).rstrip(".") for x in (line, other))
    if a == b:
        return line["under"] == other["under"] or not (line["under"] and other["under"])  # two jobs are two facts
    if line["section"] == "skills" or (line["section"], line["under"]) != (other["section"], other["under"]):
        return False
    names, more_names = names_in(line["text"]), names_in(other["text"])  # the original text: names have capitals
    if not (names <= more_names and numbers_in(a) <= numbers_in(b)):
        return False
    words, more_words = _words(a), _words(b)
    if words in _pieces(more_words):
        return True
    # Two summaries may not introduce the person twice: the same opening, names and numbers, and half the words.
    return (line["section"] == "summary" and words[:3] == more_words[:3]
            and names == more_names and numbers_in(a) == numbers_in(b)
            and len(set(words) & set(more_words)) >= 0.5 * len(set(words) | set(more_words)))


def _words(text: str) -> list[str]:
    """The words to compare: no a, an or the, no plural s, and one word for `create` and `make`."""
    words = [word.removesuffix("s") for word in re.findall(r"[\w%]+", text) if word not in ("a", "an", "the")]
    return [SAME_WORD.get(word, word) for word in words]


def _pieces(words: list[str]) -> list[list[str]]:
    """What a line also says. `Built A and B in May` says `Built A`, `Built B` and `Built B in May`."""
    lines = [words, *(words[:1] + words[n + 1:] for n, word in enumerate(words) if word == "and")]
    return [line[:end] for line in lines for end in range(1, len(line) + 1) if end == len(line) or line[end] in JOINS]


def _turn(topic: Topic | None) -> dict:
    """The next question, or an empty turn when nothing is left to ask."""
    if topic is None:
        return {}
    why = ("The job asks for this." if topic.need else "Employers look for this first." if topic.id == "T1"
           else "Your answer can show more of what this job needs.")
    return {"topic": topic.id, "question": topic.question, "why": why}


def _add_matches(matches: list[Match], needs: dict[str, list[str]]) -> list[Match]:
    """A new fact that shows a need closes that gap."""
    for fact_id, need_ids in needs.items():
        for m in matches:
            if m.id in need_ids:
                m.status, m.worth_asking = "matched", False
                m.fact_ids = [*m.fact_ids, fact_id]
                m.reason = "Shown in an answer."
    return matches


def _match_words(matches: list[Match]) -> str:
    count = {k: sum(m.status == k for m in matches) for k in ("matched", "transferable", "missing")}
    return ", ".join(f"{n} {k}" for k, n in count.items())


def _many(count: int, word: str) -> str:
    """1 fact, 2 facts."""
    return f"{count} {word}{'' if count == 1 else 's'}"


def _step(who: str, said: str, reply: Reply) -> dict:
    """One row of the activity panel, with what the call cost."""
    return {"who": who, "said": said, "agent": True, "at": time.time(),
            "seconds": round(reply.seconds, 2), "tokens_in": reply.tokens_in,
            "tokens_out": reply.tokens_out, "units": round(reply.units, 1), "repaired": reply.repaired}


def _code_step(who: str, said: str) -> dict:
    return {"who": who, "said": said, "agent": False, "at": time.time()}


# ---------------------------------------------------------------- Joining it together


def build_graph(model: ModelClient, saver=None):
    """Connect the steps. `saver` keeps the state, so a run can stop and carry on later."""
    steps = Steps(model)
    g = StateGraph(State)
    for name in ("analyze_job", "read_cv", "match", "save_answer", "sum_up", "write", "check", "write_letter", "check_letter"):
        g.add_node(name, getattr(steps, name))
    for name, step in (("ask", ask), ("review", review), ("remove_lines", remove_lines),
                       ("ats_score", ats_score), ("finish_letter", finish_letter)):
        g.add_node(name, step)
    g.add_conditional_edges(START, pick_path, ["analyze_job", "read_cv"])
    g.add_conditional_edges("analyze_job", after_job, ["match", END])
    g.add_conditional_edges("match", next_step, ["ask", "sum_up"])
    g.add_edge("ask", "save_answer")
    g.add_conditional_edges("save_answer", next_step, ["ask", "sum_up"])
    g.add_edge("sum_up", "review")
    g.add_edge("review", "write")
    g.add_edge("write", "check")
    g.add_conditional_edges("check", after_check, ["write", "remove_lines", "ats_score"])
    g.add_edge("remove_lines", "ats_score")
    g.add_conditional_edges("ats_score", after_score, ["write_letter", END])
    g.add_edge("write_letter", "check_letter")
    g.add_conditional_edges("check_letter", after_letter_check, ["write_letter", "finish_letter"])
    g.add_edge("finish_letter", END)
    return g.compile(checkpointer=saver)
