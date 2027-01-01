"""Takes the name and contact details out before any model reads the text."""

import re

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
LINK = re.compile(r"(?:https?://|www\.)\S+|\b(?:linkedin|github)\.com/\S+", re.I)
# Words that end the name of an organization, so that `Khan Traders` and `Rose College` stay readable.
ORGANIZATION = (
    "academy agency associates bakery bank brothers bros cement centre center clinic co college company construction "
    "consultants consulting corp corporation electric electronics engineering enterprises factory foods foundation group "
    "hospital hotel inc industries institute insurance international laboratories labs limited llc llp logistics ltd "
    "mills motors partners pharma pharmacy photography plc press properties publishers restaurant school services shop "
    "solutions sons steel store stores studio supermarket systems tech technologies textiles traders trading transport "
    "travel trust university").replace(" ", "|")
SMALL = "and|as|at|for|from|in|on|since|until|where|with"  # words that may follow the name of an organization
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
    """Replace each detail with a label. A nickname or another spelling can slip through.

    One part of the name stays when it belongs to an organization: Nadia Khan may have worked at Khan Traders.
    In doubt it is hidden, so `Khan Store Manager` loses the name: more words follow, and it may be a job title.
    """
    text = EMAIL.sub("[email]", text)
    text = LINK.sub("[link]", text)
    text = PHONE.sub("[phone]", text)
    parts = [p for p in re.split(r"\s+", name.strip()) if len(p.strip(".")) > 1]
    if parts:
        part = r"(?<!\w)(?:" + "|".join(map(re.escape, parts)) + r")(?!\w)"
        capital = rf"(?!(?:{SMALL})\b)(?-i:[A-Z])[\w.'-]*"
        # Two parts of the name always go, also with a middle name or a comma between them.
        text = re.sub(rf"{part}(?:(?:[ ]+(?-i:[A-Z])[\w.]*){{0,2}}[ ,]+{part})+", "[name]", text, flags=re.I)
        in_company = (rf"(?:[ ]+(?:&|and|{capital})){{0,2}}[ ]+(?:&[ ]+|and[ ]+)?(?:{ORGANIZATION})\b"
                      rf"(?![-/]|[ ]+(?!(?:{SMALL})\b)[^\W\d_])")
        text = re.sub(rf"{part}(?!{in_company})", "[name]", text, flags=re.I)
    return text
