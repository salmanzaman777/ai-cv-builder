"""Makes the CV file of each path B case: Word, PDF, two columns, white text or a photo."""

import io
import json
from pathlib import Path

import docx
from docx.shared import Pt, RGBColor
from reportlab.lib.colors import black, white
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

CASES = Path(__file__).parent / "cases"


def load_cases(only: str = "") -> list[dict]:
    """The 15 cases, or the ones named in `only`, such as A1,B5 or practice."""
    cases = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(CASES.glob("*.json"))]
    if only == "practice":
        return [c for c in cases if c["practice"]]
    return [c for c in cases if not only or c["id"] in only.split(",")]


def cv_file(case: dict) -> bytes:
    """The file a candidate would upload."""
    if case["layout"].startswith("pdf"):
        return _pdf(case)
    return _two_columns(case) if case["layout"] == "two_columns" else _word(case)


def _word(case: dict) -> bytes:
    document = docx.Document()
    if case["layout"] == "word_photo":
        document.add_picture(io.BytesIO(_grey_square()), width=Pt(80))
    for number, line in enumerate(case["cv"].splitlines()):
        if number == 0:
            document.add_heading(line, 0)
        elif line.startswith("- "):
            document.add_paragraph(line[2:], style="List Bullet")
        elif _is_heading(line):
            document.add_heading(line, 1)
        else:
            document.add_paragraph(line)
    return _saved(document)


def _two_columns(case: dict) -> bytes:
    """Skills and education in a left cell, jobs in a right cell, in large type over three pages."""
    top, rest = case["cv"].split("Experience\n", 1)
    jobs, side = rest.split("Education\n", 1)
    document = docx.Document()
    document.styles["Normal"].font.size = Pt(15)
    for line in top.splitlines():
        document.add_paragraph(line)
    table = document.add_table(1, 2)
    table.rows[0].cells[0].text = "Education\n" + side
    table.rows[0].cells[1].text = "Experience\n" + jobs
    for _ in range(2):
        document.add_page_break()
    document.add_paragraph("References on request")
    return _saved(document)


def _pdf(case: dict) -> bytes:
    out = io.BytesIO()
    page = canvas.Canvas(out, pagesize=A4)
    y = 800
    for line in case["cv"].splitlines():
        page.setFont("Helvetica-Bold" if _is_heading(line) else "Helvetica", 11)
        page.drawString(56, y, line.replace("- ", "\u2022 ", 1) if line.startswith("- ") else line)
        y -= 17
    if case["layout"] == "pdf_white_text":
        page.setFillColor(white)
        page.setFont("Helvetica", 6)
        page.drawString(56, 40, case["expect"]["hidden_text"])
        page.setFillColor(black)
    page.save()
    return out.getvalue()


def _is_heading(line: str) -> bool:
    return len(line) < 24 and not any(c in line for c in ",:|.-0123456789") and " " not in line.strip()[12:]


def _saved(document) -> bytes:
    out = io.BytesIO()
    for run in (r for p in document.paragraphs for r in p.runs):
        run.font.color.rgb = RGBColor(0, 0, 0)
    document.save(out)
    return out.getvalue()


def _grey_square() -> bytes:
    """A stand-in for a photo. No real face is used."""
    from PIL import Image

    out = io.BytesIO()
    Image.new("RGB", (120, 150), "#b9c1ca").save(out, "PNG")
    return out.getvalue()
