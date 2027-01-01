"""Reading a CV: files, contact details, and facts that must stand in the text word for word."""

import io
import zipfile

import docx
import pytest

from app import schemas as sc
from app.agents.interviewer import fact_lines
from app.facts import keep_proven
from app.guardrails import names_in, numbers_in
from app.parsing.files import CvFileError, read_cv_file
from app.parsing.intake import take_in_cv
from app.parsing.privacy import find_contact, hide_contact
from app.rendering.document import build_document
from app.service import _apply_review


def pdf_with(text):
    from reportlab.pdfgen import canvas
    out = io.BytesIO()
    c = canvas.Canvas(out)
    for n, part in enumerate(text):
        c.drawString(50, 800 - 14 * n, part)
    c.save()
    return out.getvalue()


def docx_with(*lines, table=False):
    d, out = docx.Document(), io.BytesIO()
    for part in lines:
        d.add_paragraph(part)
    if table:
        d.add_table(1, 2).rows[0].cells[0].text = "Skills in a table"
    d.save(out)
    return out.getvalue()


LONG = ["Operations manager at Example Telecom, in charge of eight people"] * 5


def test_good_files_are_read():
    assert "Example Telecom" in read_cv_file(pdf_with(LONG)).text
    word = read_cv_file(docx_with(*LONG, table=True))
    assert "Skills in a table" in word.text and not word.simple_layout


def test_text_and_markdown_files_are_read():
    cv = read_cv_file(("# Sana\n\n**Operations manager**, Example Telecom\n\n- " + "\n- ".join(LONG)).encode())
    assert "Operations manager, Example Telecom" in cv.text and "#" not in cv.text and "- " not in cv.text


def bomb():
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("word/document.xml", b"0" * 60_000_000)
    return out.getvalue()


@pytest.mark.parametrize("data, status", [
    (b"\xff\xd8\xff photo", 415), (pdf_with(["scan"]), 400), (b"%PDF-1.4 broken", 400),
    (b"\x00\x01 not text", 415), (b"short text", 400), (b"%PDF-" + b"0" * 5_000_000, 413), (bomb(), 413), (b"", 415)])
def test_bad_files_get_the_right_code(data, status):
    with pytest.raises(CvFileError) as error:
        read_cv_file(data)
    assert error.value.status == status


def test_contact_details_are_hidden():
    text = "Sana M. Sample | sana@example.com | +92 300 123 4567 | linkedin.com/in/sana\n2018-2020 Ms Sample led 8"
    hidden = hide_contact(text, "Sana M. Sample")
    assert "ample" not in hidden and "4567" not in hidden and "2018-2020" in hidden
    assert find_contact(text) == {"email": "sana@example.com", "phone": "+92 300 123 4567", "link": "linkedin.com/in/sana"}


@pytest.mark.parametrize("text", [
    "Supervisor, Example Stores", "Diploma, Example Technical College", "Clerk at Example & Sons", "example traders",
    "Example Steel Mills Ltd", "Cook, Example and Brown Restaurant", "Clerk at Example Stores in Lahore", "Example Stores 2019"])
def test_a_company_that_shares_the_persons_name_stays_readable(text):
    """Seen on the live app: `Example Stores` was printed as `[name] Stores`."""
    assert hide_contact(text, "Nadia Example") == text


@pytest.mark.parametrize("text", [
    "NADIA EXAMPLE Store Manager", "Nadia\nExample", "Nadia Q. Example", "Ms Example led 8 people", "Example, Nadia",
    "Nadia worked at the steel mills", "Example worked in Lahore", "NADIA B. EXAMPLE School Teacher", "Ms Example Store Manager",
    "Nadia Bibi Example Hospital Nurse", "Example, Nadia Hotel Manager", "Nadia co-founded a charity", "Nadia Group leader",
    "NADIA AT BROWN STORES"])
def test_the_persons_own_name_is_still_hidden(text):
    hidden = hide_contact(text, "Nadia Example").lower()
    assert "nadia" not in hidden and "example" not in hidden


def test_a_company_right_under_the_name_stays_readable():
    assert hide_contact("Nadia Example\nExample Stores, clerk", "Nadia Example") == "[name]\nExample Stores, clerk"


def test_an_employer_typed_in_the_review_is_printed_but_the_ai_never_sees_the_name():
    job = sc.Fact(id="F1", kind="job", text="Cook", fixed={"title": "Cook"}, source="cv", where="CV", quote="Cook", confirmed=True)
    typed = {"title": "Cook", "employer": "Self-employed, Nadia Example"}
    review = sc.ReviewIn(contact=sc.Contact(name="Nadia Example"), facts=[sc.FactChange(id="F1", fixed=typed)])
    fact = sc.Fact(**_apply_review({"facts": [job.model_dump()]}, review)["facts"][0])
    assert fact.fixed == typed and "Nadia" not in fact_lines([fact]) + fact.quote and "Example" not in fact_lines([fact]) + fact.quote
    assert "Nadia Example" in build_document([], [fact], {"name": "Nadia Example"}).sections[0].entries[0].heading


def test_numbers_and_names():
    assert numbers_in("1,200 units, thirty percent, 3.5 years") == {"1200", "30%", "3.5"}
    assert names_in("Used Python and C# in Lahore") == {"python", "c#", "lahore"}


def test_facts_without_a_real_quote_are_dropped():
    found = sc.ReadFacts(
        jobs=[sc.ReadJob(title="Senior Manager", employer="Example Telecom", quote="Manager, Example Telecom")],
        others=[sc.ReadOther(kind="skill", text="AWS", quote="AWS expert"),
                sc.ReadOther(kind="skill", text="Excel for 9 years", quote="Excel"),
                sc.ReadOther(kind="skill", text="Excel", quote="Excel")])
    facts, _, dropped = keep_proven(found, "Manager, Example Telecom. Excel", "cv", "CV", [])
    assert [f.text for f in facts] == ["Excel"] and len(dropped) == 3


def test_a_fact_is_not_lost_over_a_label_or_a_missing_quote():
    """What the real model sent for the first answers without a CV. Every word is still checked."""
    said = "Mathematics teacher at Example School since 2019. MSc Mathematics, Example University, 2015. SQL course in 2026"
    found = sc.ReadFacts.model_validate({
        "jobs": [{"title": "Mathematics teacher", "employer": "Example School", "start": "2019"},
                 {"title": "Head teacher", "employer": "Example School"}],
        "education": [{"kind": "degree", "name": "MSc Mathematics", "place": "Example University", "date": "2015"},
                      {"kind": "short course", "name": "SQL course"}, {"name": "PhD Mathematics"}],
        "others": [{"kind": "tool", "text": "SQL"}]})
    facts, _, dropped = keep_proven(found, said, "answer", "Question 1", [])
    assert [(f.kind, f.text) for f in facts] == [
        ("job", "Mathematics teacher, Example School (2019 to Present)"), ("education", "MSc Mathematics, Example University, 2015"),
        ("certificate", "SQL course"), ("other", "SQL")]
    assert len(dropped) == 2  # the two things that were never said


@pytest.mark.parametrize("said, end", [
    ("I am a store keeper at Example Mills since March 2021. I count the stock.", "Present"),
    ("Store keeper, Example Mills, since March 2021", "Present"),
    ("I was a store keeper at Example Mills since March 2021.", ""), ("Store keeper at Example Mills, March 2021.", ""),
    ("I am a store keeper at Example Mills since March 2021 and left last week.", ""),
    ("I was a store keeper at Example Mills, March 2021. I am married since March 2021.", "")])
def test_a_job_since_a_date_prints_present_only_when_the_person_is_still_there(said, end):
    """Seen on the live app: a current job was printed as `Mar 2021`, as if it had ended."""
    found = sc.ReadFacts(jobs=[sc.ReadJob(title="store keeper", employer="Example Mills", start="March 2021", quote="Example Mills")])
    facts, *_ = keep_proven(found, said, "answer", "Question 1", [])
    assert facts[0].fixed.get("end", "") == end and ("to Present" in facts[0].text) is bool(end)


@pytest.mark.parametrize("said", [
    "I worked as store keeper at Example Mills since March 2021.", "Former store keeper at Example Mills since March 2021.",
    "Store keeper at Example Mills since March 2021. I resigned in June.", "Store keeper at Example Mills since March 2021. The shop closed.",
    "Store keeper at Example Mills since March 2021 to 2023.", "Store keeper at Example Mills since March 2021 for two years.",
    "Store keeper at Example Mills since March 2021, now I am at Beta Foods.",
    "I drive for Beta Foods since 2023, before that store keeper at Example Mills since March 2021."])
def test_a_job_that_may_be_over_is_never_printed_as_present(said):
    """A false `Present` is a false line. In doubt the end stays empty, and the person can type it at the review."""
    found = sc.ReadFacts(jobs=[sc.ReadJob(title="store keeper", employer="Example Mills", start="March 2021", quote="Example Mills")])
    facts, *_ = keep_proven(found, said, "answer", "Question 1", [])
    assert "end" not in facts[0].fixed and "Present" not in facts[0].text


def test_a_skill_that_stands_in_the_cv_is_never_lost_over_its_quote():
    """Seen in the evaluation: four true skills were dropped, because the AI put a colon after the heading."""
    found = sc.ReadFacts(others=[sc.ReadOther(kind="skill", text=s, quote="Skills: Excel, Labour law") for s in ("Excel", "Labour law", "SAP")])
    facts, _, dropped = keep_proven(found, "Example CV\nSkills\nExcel, Labour law", "cv", "CV", [])
    assert [f.text for f in facts] == ["Excel", "Labour law"] and len(dropped) == 1
    assert keep_proven(found, "Example CV\nAn excellent worker", "cv", "CV", [])[0] == []  # Excel is not in "excellent"


def test_a_yes_may_confirm_a_name_in_the_question():
    found = sc.ReadFacts(others=[sc.ReadOther(kind="skill", text="Has used AWS for 2 years", quote="Yes, for 2 years")])
    facts, *_ = keep_proven(found, "Yes, for 2 years", "answer", "Question 1", [], asked="Have you used AWS?")
    assert len(facts) == 1


def test_the_contact_details_leave_the_text_at_the_door():
    given = take_in_cv(docx_with("Sana Sample", "sana@example.com", *LONG), "Sana Sample")
    assert given["contact"] == {"name": "Sana Sample", "email": "sana@example.com"}
    assert "Sana" not in given["cv_text"] and "example.com" not in given["cv_text"] and "Example Telecom" in given["cv_text"]


def test_a_cv_in_another_script_is_refused_politely():
    with pytest.raises(CvFileError, match="Latin letters"):
        take_in_cv(("\u0645\u06cc\u0631\u0627 \u062a\u062c\u0631\u0628\u06c1 " * 30).encode(), "Sana Sample")
