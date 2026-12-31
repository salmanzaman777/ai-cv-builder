"""Takes the name and contact details out before any model reads the text."""

import re

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
LINK = re.compile(r"(?:https?://|www\.)\S+|\b(?:linkedin|github)\.com/\S+", re.I)
PHONE = re.compile(r"(?<!\w)(?:\+|0)\d[\d\s().-]{7,}\d")


def find_contact(text: str) -> dict[str, str]:
    """The first email, phone and link in a CV, to fill in the review page."""
    found = {}
    for key, pattern in (("email", EMAIL), ("link", LINK), ("phone", PHONE)):
        match = pattern.search(text)
        if match:
            found[key] = match.group(0).strip(".,;")
    return found


def hide_contact(text: str, name: str = "") -> str:
    """Replace each detail with a label. A nickname or another spelling can slip through."""
    text = EMAIL.sub("[email]", text)
    text = LINK.sub("[link]", text)
    text = PHONE.sub("[phone]", text)
    parts = [p for p in re.split(r"\s+", name.strip()) if len(p.strip(".")) > 1]
    if parts:
        pattern = r"(?<!\w)(?:" + "|".join(map(re.escape, parts)) + r")(?!\w)"
        text = re.sub(pattern, "[name]", text, flags=re.I)
    return text
