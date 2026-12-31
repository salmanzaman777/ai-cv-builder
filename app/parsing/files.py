"""Reads a CV or a job ad from a file. Refuses what it cannot read safely, with a clear reason."""

import io
import re
import zipfile
from dataclasses import dataclass

import docx
from docx.table import Table
from pypdf import PdfReader

from app import config

WORDS_PER_PAGE = 450  # a Word file does not store its page count


class CvFileError(Exception):
    """A file the app cannot accept. `status` is the reply code the API sends."""

    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


@dataclass
class CvFile:
    """The text of a CV and two things the ATS score needs."""

    text: str
    pages: int
    simple_layout: bool  # False when it uses tables, columns or text boxes


def read_job_file(data: bytes) -> str:
    """The text of a job description sent as PDF, Word or plain text."""
    return read_cv_file(data).text


def read_cv_file(data: bytes) -> CvFile:
    """Check size and real type first, then pull out the text. The file's name is never trusted."""
    if len(data) > config.CV_FILE_MAX_BYTES:
        raise CvFileError(413, "file_too_large", "This file is over 4 MB. Please send a smaller one.")
    try:
        if data[:1024].lstrip().startswith(b"%PDF-"):
            cv = _read_pdf(data)
        elif data.startswith(b"PK"):
            cv = _read_docx(data)
        else:
            cv = _read_plain_text(data)
    except CvFileError:
        raise
    except Exception as error:  # a damaged file can fail in many ways inside the libraries
        raise CvFileError(400, "unreadable_file", "I could not open this file. Please save it again and retry.") from error
    if len("".join(cv.text.split())) < config.CV_MIN_CHARACTERS:
        raise CvFileError(
            400, "no_text",
            "I could not read any text in this file. Please send a text PDF or a Word file, "
            "or start from scratch.",
        )
    if cv.pages > config.CV_MAX_PAGES:
        raise CvFileError(400, "too_many_pages", "This CV is longer than 10 pages. Please send a shorter one.")
    return cv


def _read_plain_text(data: bytes) -> CvFile:
    """A TXT or Markdown file. Anything that is not clean text is refused."""
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = "\0"
    if not text.strip() or any(ord(c) < 32 and c not in "\n\r\t" for c in text):
        raise CvFileError(415, "wrong_file_type", "Please send a PDF, Word (.docx), TXT or MD file.")
    text = re.sub(r"^#{1,6} +|\*\*|__|^ *[-*] +", "", text, flags=re.M)  # Markdown signs
    return CvFile(text, max(1, -(-len(text.split()) // WORDS_PER_PAGE)), "|---" not in text)


def _read_pdf(data: bytes) -> CvFile:
    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted and not reader.decrypt(""):
        raise CvFileError(400, "locked_file", "This PDF has a password. Please send it without one.")
    if len(reader.pages) > config.CV_MAX_PAGES:  # stop before reading a very long file
        return CvFile("x" * config.CV_MIN_CHARACTERS, len(reader.pages), True)
    texts, starts = [], []
    for page in reader.pages:
        width = float(page.mediabox.width)

        def note(text, _cm, tm, _font, _size, width=width):
            if len(text.strip()) > 3:
                starts.append(tm[4] / width)

        texts.append(page.extract_text(visitor_text=note) or "")
    # Many pieces of text that start in the right half mean a second column.
    right = sum(0.4 < x < 0.75 for x in starts)
    simple = not starts or right / len(starts) < 0.25
    return CvFile("\n".join(texts), len(reader.pages), simple)


def _read_docx(data: bytes) -> CvFile:
    with zipfile.ZipFile(io.BytesIO(data)) as package:
        if sum(item.file_size for item in package.infolist()) > config.CV_UNPACKED_MAX_BYTES:
            raise CvFileError(413, "file_too_large", "This Word file is too large once it is opened.")
        if "word/document.xml" not in package.namelist():
            raise CvFileError(415, "wrong_file_type", "Please send a PDF or a Word (.docx) file.")
    document = docx.Document(io.BytesIO(data))
    lines: list[str] = []
    for section in document.sections:
        lines += [p.text for p in section.header.paragraphs]
    for block in document.iter_inner_content():
        if isinstance(block, Table):
            for row in block.rows:
                cells = list(dict.fromkeys(cell.text.strip() for cell in row.cells))
                lines.append(" | ".join(c for c in cells if c))
        else:
            lines.append(block.text)
    xml = document.element.xml
    simple = not document.tables and "<w:txbxContent" not in xml and 'w:cols w:num="2"' not in xml
    text = "\n".join(line for line in lines if line.strip())
    breaks = xml.count('w:br w:type="page"')
    return CvFile(text, max(1 + breaks, -(-len(text.split()) // WORDS_PER_PAGE)), simple)
