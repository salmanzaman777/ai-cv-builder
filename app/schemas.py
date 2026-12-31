"""The shapes that agents, code and the API pass to each other. Pydantic checks every one."""

from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, Field

# ---------------------------------------------------------------- Agent 1: Job analyst


class Need(BaseModel):
    """One thing the employer asks for."""

    name: str = Field(min_length=2, max_length=120)
    must_have: bool
    search_words: list[str] = Field(
        min_length=1, max_length=6, description="Words that would show this need in a CV"
    )


class JobProfile(BaseModel):
    """What the Job analyst hands to everyone else."""

    is_job_ad: bool
    role: str = ""
    company: str = ""
    seniority: str = ""
    duties: list[str] = Field(default_factory=list, max_length=8)
    needs: list[Need] = Field(default_factory=list, max_length=14)
    keywords: list[str] = Field(default_factory=list, max_length=15)


# ---------------------------------------------------------------- Agent 2: Interviewer


def _study_kind(value: object) -> str:
    """The model sometimes writes `degree` or `course`. Only two words are used here."""
    word = str(value).casefold()
    return "certificate" if any(w in word for w in ("cert", "course", "licen", "training")) else "education"


def _other_kind(value: object) -> str:
    """An unknown kind is kept as `other`. A fact must not be lost over its label."""
    return value if value in ("skill", "duty", "project", "language", "personal") else "other"


class ReadDuty(BaseModel):
    """One thing the person did, with their exact words."""

    text: str
    quote: str = ""
    needs: list[str] = Field(default_factory=list, description="IDs such as N2")
    contradicts: str = Field(default="", description="ID of an earlier fact this disagrees with")


class ReadJob(BaseModel):
    """A job the person held. The four fixed fields must be copied, never improved."""

    title: str = ""
    employer: str = ""
    start: str = ""
    end: str = ""
    quote: str = ""
    duties: list[ReadDuty] = Field(default_factory=list)
    contradicts: str = ""


class ReadEducation(BaseModel):
    """A degree or certificate."""

    kind: Annotated[Literal["education", "certificate"], BeforeValidator(_study_kind)] = "education"
    name: str
    place: str = ""
    date: str = ""
    quote: str = ""
    needs: list[str] = Field(default_factory=list)


class ReadOther(BaseModel):
    """Anything else worth keeping. `under` names the job it belongs to, if any."""

    kind: Annotated[Literal["skill", "duty", "project", "language", "personal", "other"], BeforeValidator(_other_kind)] = "other"
    text: str
    quote: str = ""
    under: str = Field(default="", description="ID of an earlier job fact, such as F1")
    needs: list[str] = Field(default_factory=list)
    contradicts: str = ""


class ReadFacts(BaseModel):
    """Facts found in one piece of text. Code turns them into numbered `Fact` records."""

    jobs: list[ReadJob] = Field(default_factory=list)
    education: list[ReadEducation] = Field(default_factory=list)
    others: list[ReadOther] = Field(default_factory=list)


class ReadMatch(BaseModel):
    """The Interviewer's view of one need."""

    need: str = Field(description="ID such as N1")
    status: Literal["matched", "transferable", "missing"]
    fact_ids: list[str] = Field(default_factory=list)
    worth_asking: bool
    reason: str = ""


class GapReading(BaseModel):
    """Every need compared with the facts so far, and the first question."""

    matches: list[ReadMatch]
    question: str = ""
    why: str = ""


class AnswerReading(BaseModel):
    """What one answer told us, and the next question."""

    answer_is: Literal["clear", "vague", "dont_have", "off_topic"]
    found: ReadFacts = Field(default_factory=ReadFacts)
    closed_topics: list[str] = Field(default_factory=list, description="IDs such as T3")
    follow_up: bool = False
    question: str = ""
    why: str = ""


# ---------------------------------------------------------------- Kept in the session


class Fact(BaseModel):
    """One thing the candidate told us, and where they said it."""

    id: str
    kind: Literal[
        "job", "duty", "skill", "education", "certificate",
        "project", "language", "personal", "other",
    ]
    text: str
    fixed: dict[str, str] = Field(default_factory=dict)  # employer, title, dates, degree
    under: str = ""  # the job this belongs to
    source: Literal["cv", "answer", "edit"]
    where: str
    quote: str
    confirmed: bool = False
    contradicts: str = ""


class Match(BaseModel):
    """One row of the gap table."""

    id: str
    need: str
    must_have: bool
    status: Literal["matched", "transferable", "missing"]
    fact_ids: list[str] = Field(default_factory=list)
    worth_asking: bool = False
    reason: str = ""


class Topic(BaseModel):
    """One thing the interview still has to cover. Code decides the order."""

    id: str
    about: str
    question: str  # asked if the model does not give a good question of its own
    need: str = ""  # the need it serves, such as N2
    asked: int = 0
    open: bool = True


# ---------------------------------------------------------------- Agents 3 and 4


class Claim(BaseModel):
    """One line of the CV. A line that names no fact is refused."""

    section: Literal["summary", "experience", "projects", "skills"]
    text: str = Field(min_length=2, max_length=400)
    fact_ids: list[str] = Field(min_length=1)
    under: str = ""  # the job it is printed under
    serves: str = ""  # the need it answers, such as N2


class Draft(BaseModel):
    """What the Writer returns."""

    lines: list[Claim]


class LetterLine(BaseModel):
    """One sentence of the cover letter. A sentence about the person must name its facts."""

    paragraph: int = Field(ge=1, le=4)
    about: Literal["job", "me"]
    text: str = Field(min_length=2, max_length=400)
    fact_ids: list[str] = Field(default_factory=list)
    serves: str = ""  # the need it answers, such as N2


class LetterDraft(BaseModel):
    """What the Letter writer returns."""

    lines: list[LetterLine]


class ReadVerdict(BaseModel):
    """The Fact-Checker's decision on one numbered line."""

    line: int
    supported: bool
    reason: str


class Verdicts(BaseModel):
    """What the Fact-Checker returns."""

    verdicts: list[ReadVerdict]


class Verdict(BaseModel):
    """A decision kept for the activity panel."""

    claim: str
    fact_ids: list[str]
    supported: bool
    reason: str
    by: Literal["code", "fact_checker"]
    attempt: int


# ---------------------------------------------------------------- What the API takes


class FactChange(BaseModel):
    """One fact after the candidate's review."""

    id: str
    confirmed: bool = True
    text: str | None = Field(default=None, max_length=1000)
    fixed: dict[str, str] = Field(default_factory=dict)


class Contact(BaseModel):
    """Printed at the top of the CV. Never sent to a model."""

    name: str = Field(min_length=2, max_length=80)
    email: str = Field(default="", max_length=120)
    phone: str = Field(default="", max_length=40)
    place: str = Field(default="", max_length=80)
    link: str = Field(default="", max_length=200)


class ReviewIn(BaseModel):
    """The confirmed profile. Facts that are not listed stay as they are."""

    model_config = {"json_schema_extra": {"examples": [{
        "contact": {"name": "Sana Sample", "email": "sana@example.com", "place": "Karachi"},
        "facts": [{"id": "F9", "confirmed": False}], "added": ["Speaks Urdu and English"]}]}}

    contact: Contact
    facts: list[FactChange] = Field(default_factory=list, max_length=300)
    added: list[str] = Field(default_factory=list, max_length=20)


class AnswerIn(BaseModel):
    """One answer, with the number of the question it belongs to."""

    model_config = {"json_schema_extra": {"examples": [{
        "question": 3, "answer": "I led a team of 8 and we moved the billing system to Azure in 2023."}]}}

    question: int = Field(ge=1, le=12)
    answer: str = Field(default="", max_length=20_000)
    enough: bool = False


class AccountIn(BaseModel):
    """What sign-up and login take."""

    model_config = {"json_schema_extra": {"examples": [{"email": "sana@example.com", "password": "a long made-up phrase"}]}}

    email: str = Field(max_length=200, pattern=r"^\s*[^@\s]+@[^@\s]+\.[^@\s]+\s*$")
    password: str = Field(min_length=1, max_length=200)
