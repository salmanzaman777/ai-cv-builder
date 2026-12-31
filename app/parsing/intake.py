"""The first step for an old CV: read the file, then take the contact details out of the text."""

import re

from app.parsing.files import CvFileError, read_cv_file
from app.parsing.privacy import find_contact, hide_contact

RIGHT_TO_LEFT = re.compile("[\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufeff]")


def take_in_cv(data: bytes, name: str) -> dict:
    """Return the text for the agents, and the contact details, which they never see."""
    cv = read_cv_file(data)
    if len(RIGHT_TO_LEFT.findall(cv.text)) > 30:
        raise CvFileError(400, "script_not_supported",
                          "I can only write CVs in Latin letters for now. Please send an English CV.")
    contact = find_contact(cv.text)
    return {
        "cv_text": hide_contact(cv.text, name), "contact": {"name": name, **contact},
        "old_file": {"pages": cv.pages, "simple_layout": cv.simple_layout, "has_contact": bool(contact)},
    }
