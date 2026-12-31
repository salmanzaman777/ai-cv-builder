"""Makes the PDF files: one column, real text, standard headings, and fonts with Ł and Ş built in."""

import io
from pathlib import Path
from xml.sax.saxutils import escape

from pypdf import PdfReader
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import HRFlowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer

from app.rendering.document import CvDocument, Entry, Letter
from app.rendering.templates import LOOKS, Look, in_order

FONTS = Path(__file__).parent / "fonts"
for font in ("Carlito", "Caladea"):
    pdfmetrics.registerFont(TTFont(font, FONTS / f"{font}-Regular.ttf"))
    pdfmetrics.registerFont(TTFont(f"{font}-Bold", FONTS / f"{font}-Bold.ttf"))

INK, QUIET, LINE = HexColor("#1b1f24"), HexColor("#4a5562"), HexColor("#b9c1ca")


def _styles(look: Look) -> dict[str, ParagraphStyle]:
    """The text styles of one design."""
    font, bold, accent = look.pdf_font, f"{look.pdf_font}-Bold", HexColor(look.accent)
    side = {"alignment": TA_CENTER} if look.centered else {}
    body = ParagraphStyle("body", fontName=font, fontSize=10.5, leading=13.6, textColor=INK)
    return {
        "body": body,
        "name": ParagraphStyle("name", body, fontName=bold, fontSize=look.name_size,
                               leading=look.name_size * 1.2, spaceAfter=6, textColor=accent, **side),
        "contact": ParagraphStyle("contact", body, textColor=QUIET, spaceAfter=4, **side),
        "heading": ParagraphStyle("heading", body, fontName=bold, fontSize=12, leading=15, textColor=accent,
                                  spaceBefore=9, spaceAfter=1),
        "entry": ParagraphStyle("entry", body, fontName=bold, spaceBefore=4),
        "dates": ParagraphStyle("dates", body, textColor=QUIET),
        "bullet": ParagraphStyle("bullet", body, leftIndent=11, bulletIndent=1, spaceBefore=1.5,
                                 bulletFontName=font),
        "paragraph": ParagraphStyle("paragraph", body, fontSize=11, leading=15.5, spaceBefore=9),
    }


def make_pdf(cv: CvDocument, template: str = "simple") -> bytes:
    """Return the CV as a PDF file in the chosen design."""
    look = LOOKS[template]
    style, accent = _styles(look), HexColor(look.accent)
    story = _top(cv.name, cv.contact, style)
    for section in in_order(cv.sections, look):
        title = section.title.upper() if look.capital_headings else section.title
        top = [Paragraph(title, style["heading"]),
               HRFlowable(width="100%", thickness=0.6, color=accent if look.capital_headings else LINE, spaceAfter=3)]
        for place, entry in enumerate(section.entries):
            block = _entry(entry, section.title in ("Experience", "Projects"), style)
            # Keep the heading with the first lines, so it never stands alone at the foot of a page.
            story.append(KeepTogether([*(top if place == 0 else []), *block[:3]]))
            story += block[3:]
    return _build(story, f"CV - {cv.name}", cv.name)


def make_letter_pdf(letter: Letter, template: str = "simple") -> bytes:
    """Return the cover letter as a PDF file in the same design as the CV."""
    style = _styles(LOOKS[template])
    story = _top(letter.name, letter.contact, style)
    story += [Spacer(1, 10), *(Paragraph(escape(p), style["paragraph"]) for p in letter.paragraphs())]
    return _build(story, f"Cover letter - {letter.name}", letter.name)


def _top(name: str, contact: list[str], style: dict) -> list:
    """Name and contact details, in the page itself. Some hiring software skips page headers."""
    top = [Paragraph(escape(name), style["name"])]
    return top + [Paragraph(escape("  |  ".join(contact)), style["contact"])] if contact else top


def _build(story: list, title: str, author: str) -> bytes:
    out = io.BytesIO()
    SimpleDocTemplate(
        out, pagesize=A4, leftMargin=19 * mm, rightMargin=19 * mm, topMargin=16 * mm,
        bottomMargin=15 * mm, title=title, author=author,
    ).build([*story, Spacer(1, 1)])
    return out.getvalue()


def _entry(entry: Entry, bullets: bool, style: dict) -> list:
    block = []
    if entry.heading:
        block.append(Paragraph(escape(entry.heading), style["entry"]))
    if entry.dates:
        block.append(Paragraph(escape(entry.dates), style["dates"]))
    for line in entry.lines:
        block.append(
            Paragraph(escape(line), style["bullet"], bulletText="\u2022") if bullets
            else Paragraph(escape(line), style["body"])
        )
    return block


def count_pages(pdf: bytes) -> int:
    """How many pages the file has."""
    return len(PdfReader(io.BytesIO(pdf)).pages)


def most_pages(cv: CvDocument) -> int:
    """The page count in the design that needs the most room, so every design fits."""
    return max(count_pages(make_pdf(cv, template)) for template in LOOKS)
