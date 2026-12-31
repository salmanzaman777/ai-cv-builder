"""The designs a visitor can choose. All are one column of real text with standard headings,
because hiring software reads those most reliably. Only the look changes, never a word."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Look:
    """The settings of one design. The PDF and the Word file both use them."""

    title: str
    about: str
    pdf_font: str
    word_font: str  # the font with the same letter widths that Word has
    accent: str = "#1b1f24"
    name_size: float = 20
    centered: bool = False
    capital_headings: bool = False
    skills_first: bool = False


LOOKS = {
    "simple": Look("Simple", "Plain and calm. Fits any job.", "Carlito", "Calibri"),
    "classic": Look("Classic", "Book letters and a centered name. Good for banks, law and government.",
                    "Caladea", "Cambria", name_size=21, centered=True),
    "modern": Look("Modern", "A green accent, with skills near the top. Good for technical jobs.",
                   "Carlito", "Calibri", accent="#0f5c4a", name_size=24, capital_headings=True, skills_first=True),
}


def in_order(sections: list, look: Look) -> list:
    """The Modern design prints the skills straight after the summary."""
    if not look.skills_first:
        return sections
    place = {"Summary": 0, "Skills": 1}
    return sorted(sections, key=lambda s: place.get(s.title, 2))  # sorted() keeps the rest in order
