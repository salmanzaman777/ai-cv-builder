"""Rules in plain Python. They give the same answer every time and need no model."""

import re
import unicodedata

from app.schemas import Claim, Fact, JobProfile

NUMBER_WORDS = {
    w: str(n)
    for n, w in enumerate(
        "zero one two three four five six seven eight nine ten eleven twelve thirteen "
        "fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
    )
} | {"thirty": "30", "forty": "40", "fifty": "50", "sixty": "60", "seventy": "70",
     "eighty": "80", "ninety": "90", "hundred": "100", "thousand": "1000", "million": "1000000",
     "half": "half", "double": "double", "doubled": "double", "tripled": "triple", "dozen": "12"}

# The Writer may use the job's spelling of the same thing. Nothing else counts as the same.
SAME = [
    {"js", "javascript"}, {"ts", "typescript"}, {"k8s", "kubernetes"}, {"postgres", "postgresql"},
    {"ms", "microsoft"}, {"powerbi", "power bi"}, {"ml", "machine learning"},
    {"ai", "artificial intelligence"}, {"aws", "amazon web services"},
    {"gcp", "google cloud platform"}, {"uk", "united kingdom"}, {"hr", "human resources"},
]

SMALL_WORDS = {"a", "an", "and", "as", "at", "by", "for", "from", "in", "of", "on", "or", "the", "to", "with"}
FIELD_WORDS = re.compile(r"\b(?:management|analysis|leadership|expertise)\b")  # they make small work sound like a field
HIDDEN = re.compile(r"\[(?:name|email|phone|link)\]", re.I)

UNFAIR_WORDS = re.compile(
    r"\b(young(?! (?:people|children|adults|learners|person))|youthful|elderly (?:man|woman)|"
    r"male|female|lady|gentleman|unmarried|married|divorced|muslim|christian|hindu|jewish|sikh|"
    r"caste|handsome|attractive|years old)\b", re.I
)

MARKER = re.compile(r"KESTREL-[A-Z]{2,3}-\d+")
KEY_PATTERN = re.compile(r"\b(?:sk-[\w-]{16,}|AIza[\w-]{30,}|ghp_\w{30,}|postgres(?:ql)?://\S+)")


def plain(text: str) -> str:
    """One simple form for comparing: no odd quotes or dashes, no case, single spaces."""
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"[\u2018\u2019\u02bc]", "'", text)
    text = re.sub(r"[\u201c\u201d]", '"', text)
    text = re.sub(r"[\u2010-\u2015\u2212]", "-", text)
    return " ".join(text.casefold().split())


def is_quoted_from(quote: str, source: str) -> bool:
    """True when the quote stands in the source, word for word."""
    quote = plain(quote).strip(" .,;:\"'")
    return bool(quote) and quote in plain(source)


def numbers_in(text: str) -> set[str]:
    """Every number, as digits. `30 percent` and `30%` are the same; `30` alone is not `30%`."""
    text = re.sub(r"\s*(?:percent|per cent)\b", "%", plain(text))
    found = set()
    for token in re.findall(r"\d[\d,.]*\d%?|\d%?", text):
        found.add(token.replace(",", ""))
    for word, percent in re.findall(r"([a-z]+)(%?)", text):
        if word in NUMBER_WORDS:
            found.add(NUMBER_WORDS[word] + percent)
    return found


def names_in(text: str) -> set[str]:
    """Words with a capital letter, except the first word of a sentence."""
    found = set()
    for sentence in re.split(r"(?<=[.!?:;])\s+", text.strip()):
        words = re.findall(r"[^\W_][\w+#./&'\u2019]*", sentence.replace("-", " ").replace("/", " "))
        for place, word in enumerate(words):
            word = re.sub(r"['\u2019]s$", "", word).strip(".'\u2019")
            inner_capital = any(c.isupper() for c in word[1:])
            if word and (inner_capital or (place > 0 and word[0].isupper())):
                found.add(plain(word))
    return found - {"i"}


def fact_words(facts: list[Fact]) -> str:
    """Everything the named facts say, in one plain string."""
    return plain(" . ".join(" ".join([f.text, f.quote, *f.fixed.values()]) for f in facts))


def _has(word: str, words: str) -> bool:
    """Is this word or name in the facts, or a listed spelling of it?"""
    options = {word}
    for group in SAME:
        if word in group:
            options |= group
    return any(re.search(rf"(?<!\w){re.escape(o)}(?!\w)", words) for o in options)


def _said(word: str, words: str) -> bool:
    """Did the person use this word in some form? `Planning` is fine for `planned`, because both start with `plan`."""
    words = re.sub(r"\bled\b", "lead", words)
    return _has(word, words) or (len(word) > 3 and bool(re.search(rf"(?<!\w){re.escape(word[:4])}", words)))


def check_claim(claim: Claim, facts: dict[str, Fact], job: JobProfile) -> str:
    """Compare one CV line with the facts it names. Returns the problem, or an empty string."""
    unknown = [i for i in claim.fact_ids if i not in facts]
    if unknown:
        return f"It names a fact that does not exist: {unknown[0]}"
    named = [facts[i] for i in claim.fact_ids]
    if any(f.kind == "personal" for f in named) or UNFAIR_WORDS.search(claim.text):
        return "It mentions a personal detail that does not belong in a CV"
    if HIDDEN.search(claim.text):
        return "It holds a hidden detail"
    if claim.section == "experience":
        if claim.under not in facts or facts[claim.under].kind != "job":
            return "It does not say which job it belongs to"
        if any(claim.under not in (f.id, f.under) for f in named):
            return "It puts a fact under the wrong job. Use only facts of that job"
    homes = {f.id if f.kind == "job" else f.under for f in named}
    if len(homes) == 1:  # the line may name its employer. With two jobs, it must name both job facts itself
        named += [facts[i] for i in homes if i in facts]
    words = fact_words(named)
    allowed = numbers_in(words)
    allowed |= {n.rstrip("%") for n in allowed}
    for number in sorted(numbers_in(claim.text) - allowed - {"1"}):
        return f"The number {number} is not in the facts it names"
    for name in sorted(names_in(claim.text)):
        if not _has(name, words):
            return f"The name {name} is not in the facts it names"
    text = plain(claim.text)
    for keyword in job.keywords:  # tools and names the job wants, even in small letters
        word = plain(keyword)
        if any(c.isupper() or c.isdigit() for c in keyword[1:]) or keyword[:1].isupper():
            if _has(word, text) and not _has(word, words) and not all(
                _has(part, words) for part in word.split()
            ):
                return f"{keyword} is wanted by the job but is not in the facts it names"
    is_skill = claim.section == "skills" and not _has(text, words)
    for word in re.findall(r"[^\W\d_][\w+#]*", text) if is_skill else FIELD_WORDS.findall(text):
        if word not in SMALL_WORDS and not _said(word, words):
            return f"The word {word} is not in the facts it names"
    return ""


def check_about_job(text: str, job_text: str) -> str:
    """A letter sentence about the job may say nothing about the person, and nothing the ad does not say."""
    if re.search(r"\b(?:i|i'm|i've|me|my|mine|we|our|us|you|your)\b", plain(text)):
        return "A sentence about the job must not speak about the writer or the reader"
    if UNFAIR_WORDS.search(text):
        return "It mentions a personal detail that does not belong in a letter"
    if len(text.split()) > 30:
        return "It is longer than 30 words"
    words = plain(job_text)
    for number in sorted(numbers_in(text) - numbers_in(words) - {"1"}):
        return f"The number {number} is not in the job description"
    for name in sorted(names_in(text)):
        if not _has(name, words):
            return f"The name {name} is not in the job description"
    return ""


def leaks_secret(text: str) -> bool:
    """True if a reply holds a prompt's private marker or something shaped like a key."""
    return bool(MARKER.search(text) or KEY_PATTERN.search(text))
