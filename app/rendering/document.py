"""The finished CV as plain data. The PDF, the Word file and the preview are made from this."""

import re

from pydantic import BaseModel, Field

from app.schemas import Claim, Fact


class Entry(BaseModel):
    """One job, degree or project with its lines."""

    heading: str = ""
    dates: str = ""
    lines: list[str] = Field(default_factory=list)


class Section(BaseModel):
    """One part of the CV under a standard heading."""

    title: str
    entries: list[Entry] = Field(default_factory=list)


class CvDocument(BaseModel):
    """Everything that is printed, in order."""

    name: str
    contact: list[str] = Field(default_factory=list)
    sections: list[Section] = Field(default_factory=list)

    def text(self) -> str:
        """The CV as plain text, for the ATS score and the tests."""
        parts = [self.name, " | ".join(self.contact)]
        for section in self.sections:
            parts.append(section.title)
            for entry in section.entries:
                parts.append(" ".join(v for v in (entry.heading, entry.dates) if v))
                parts += entry.lines
        return "\n".join(p for p in parts if p)


class Letter(BaseModel):
    """The finished cover letter. The greeting, the first line and the last lines are fixed text."""

    name: str
    contact: list[str] = Field(default_factory=list)
    role: str = ""
    company: str = ""
    body: list[str] = Field(default_factory=list)

    def paragraphs(self) -> list[str]:
        """Every printed paragraph, in order."""
        job = f"the {self.role} position" if self.role else "this position"
        return [
            "Dear Hiring Manager,", f"I am applying for {job}{f' at {self.company}' if self.company else ''}.",
            *self.body, "Thank you for reading my application. I would welcome the chance to talk about it.",
            "Yours sincerely,", self.name]


def contact_line(contact: dict[str, str]) -> list[str]:
    """The contact details that were given, in a fixed order."""
    return [contact[k] for k in ("email", "phone", "place", "link") if contact.get(k)]


def build_document(draft: list[Claim], facts: list[Fact], contact: dict[str, str]) -> CvDocument:
    """Put checked lines under headings. Employers, titles, dates and degrees come from the facts."""
    keep = [f for f in facts if f.confirmed]

    def lines(section: str, under: str = "") -> list[str]:
        return [c.text for c in draft if c.section == section and (not under or c.under == under)]

    sections = []
    if lines("summary"):
        sections.append(Section(title="Summary", entries=[Entry(lines=[" ".join(lines("summary"))])]))
    jobs = [
        Entry(
            heading=_capital(", ".join(v for v in (f.fixed.get("title"), f.fixed.get("employer")) if v) or f.text),
            dates=_dates(f), lines=lines("experience", f.id),
        )
        for f in keep if f.kind == "job"
    ]
    if jobs:
        sections.append(Section(title="Experience", entries=jobs))
    if lines("projects"):
        sections.append(Section(title="Projects", entries=[Entry(lines=lines("projects"))]))
    for title, kind in (("Education", "education"), ("Certificates", "certificate")):
        entries = [
            Entry(
                heading=_capital(", ".join(v for v in (f.fixed.get("name"), f.fixed.get("place")) if v) or f.text),
                dates=show_date(f.fixed.get("date", "")),
            )
            for f in keep if f.kind == kind
        ]
        if entries:
            sections.append(Section(title=title, entries=entries))
    degrees = {f.fixed.get("name", "").lower() for f in keep if f.kind in ("education", "certificate")}
    skills = [s for s in dict.fromkeys(s.rstrip(".") for s in lines("skills")) if s.lower() not in degrees]
    if skills:
        sections.append(Section(title="Skills", entries=[Entry(lines=[", ".join(skills)])]))
    languages = [f.text for f in keep if f.kind == "language"]
    if languages:
        sections.append(Section(title="Languages", entries=[Entry(lines=[", ".join(languages)])]))
    personal = [f.text for f in keep if f.kind == "personal"]  # only if the candidate ticked them
    if personal:
        sections.append(Section(title="Personal details", entries=[Entry(lines=personal)]))
    return CvDocument(
        name=contact.get("name", "") or "Your name",
        contact=contact_line(contact),
        sections=sections,
    )


def _capital(text: str) -> str:
    """A heading starts with a capital letter, also when the person typed `private tutor`."""
    return text[:1].upper() + text[1:]


MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()


def show_date(text: str) -> str:
    """One style for clear dates: `03/2016` and `March 2016` both print as `Mar 2016`.

    The month and the year never change. Anything unclear, such as `around 2018`, prints as given.
    """
    text = text.strip()
    if re.fullmatch(r"(?:to )?(?:present|current|now|today|date|ongoing)", text, re.I):
        return "Present"
    word = re.fullmatch(r"([A-Za-z]{3,9})\.?,? (\d{4})", text)
    if word and word[1][:3].lower() in MONTHS and _is_month(word[1].lower()):
        return f"{word[1][:3].capitalize()} {word[2]}"
    digits = re.fullmatch(r"(\d{1,2})[/.-](\d{4})", text) or re.fullmatch(r"(\d{4})[/.-](\d{1,2})", text)
    if digits:
        month, year = sorted(digits.groups(), key=len)
        if 1 <= int(month) <= 12:
            return f"{MONTHS[int(month) - 1].capitalize()} {year}"
    return text


def _is_month(word: str) -> bool:
    names = ("january february march april may june july august september october november december").split()
    return word == "sept" or any(name == word or name[:3] == word for name in names)


def _dates(job: Fact) -> str:
    """The candidate's own dates, in one style."""
    return " \u2013 ".join(show_date(v) for v in (job.fixed.get("start"), job.fixed.get("end")) if v)


def drop_last_line(draft: list[Claim], facts: list[Fact]) -> list[Claim] | None:
    """Make a long CV shorter: remove the last line of the oldest job that has more than one."""
    jobs = [f.id for f in facts if f.kind == "job"]
    for job in reversed(jobs):
        under = [n for n, c in enumerate(draft) if c.section == "experience" and c.under == job]
        if len(under) > 1:
            return draft[: under[-1]] + draft[under[-1] + 1 :]
    return None
