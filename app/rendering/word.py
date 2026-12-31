"""Makes the Word files from the same lines as the PDFs. No tables and no text boxes."""

import io

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

from app.rendering.document import CvDocument, Letter
from app.rendering.templates import LOOKS, Look, in_order

INK, QUIET = RGBColor(0x1B, 0x1F, 0x24), RGBColor(0x4A, 0x55, 0x62)


def make_docx(cv: CvDocument, template: str = "simple") -> bytes:
    """Return the CV as a Word file in the chosen design."""
    look = LOOKS[template]
    document = _new(look, cv.name, cv.contact, f"CV - {cv.name}")
    for section in in_order(cv.sections, look):
        document.add_heading(section.title.upper() if look.capital_headings else section.title, level=1)
        bullets = section.title in ("Experience", "Projects")
        for entry in section.entries:
            if entry.heading:
                document.add_heading(entry.heading, level=2)
            if entry.dates:
                _quiet(document, entry.dates)
            for line in entry.lines:
                document.add_paragraph(line, style="List Bullet" if bullets else "Normal")
    return _save(document)


def make_letter_docx(letter: Letter, template: str = "simple") -> bytes:
    """Return the cover letter as a Word file in the same design as the CV."""
    document = _new(LOOKS[template], letter.name, letter.contact, f"Cover letter - {letter.name}")
    for text in letter.paragraphs():
        document.add_paragraph(text).paragraph_format.space_before = Pt(9)
    return _save(document)


def _new(look: Look, name: str, contact: list[str], title: str):
    """An empty A4 page with the design's styles, the name and the contact line."""
    document, accent = docx.Document(), RGBColor.from_string(look.accent[1:].upper())
    page = document.sections[0]
    page.page_width, page.page_height = Mm(210), Mm(297)
    page.left_margin = page.right_margin = Mm(19)
    page.top_margin, page.bottom_margin = Mm(16), Mm(15)
    for style_name, size, color in (("Normal", 10.5, INK), ("Title", look.name_size, accent),
                                    ("Heading 1", 12, accent), ("Heading 2", 10.5, INK), ("List Bullet", 10.5, INK)):
        style = document.styles[style_name]
        style.font.name, style.font.size, style.font.color.rgb = look.word_font, Pt(size), color
        for theme in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):  # or Word ignores the name
            style.element.get_or_add_rPr().get_or_add_rFonts().attrib.pop(qn(f"w:{theme}"), None)
        style.paragraph_format.space_after = Pt(2)
        style.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    document.styles["Heading 1"].paragraph_format.space_before = Pt(9)
    document.styles["Heading 2"].paragraph_format.space_before = Pt(4)
    document.core_properties.title, document.core_properties.author = title, name
    top = [document.add_paragraph(name, style="Title")]
    if contact:
        top.append(_quiet(document, "  |  ".join(contact)))
    if look.centered:
        for paragraph in top:
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    return document


def _quiet(document, text: str):
    """A grey line for dates and contact details."""
    paragraph = document.add_paragraph()
    paragraph.add_run(text).font.color.rgb = QUIET
    return paragraph


def _save(document) -> bytes:
    out = io.BytesIO()
    document.save(out)
    return out.getvalue()
