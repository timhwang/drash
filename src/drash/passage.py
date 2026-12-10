"""The text the model works from.

A short passage is given to the model whole, with a study sheet: every word
beside its ordinary value, so the model does not have to do arithmetic in its
head (which it does badly).  A long one, up to the whole Torah, is too much to
read usefully in one go, so the model is first shown an outline and asked which
few passages it wants to read closely.  Its claims may still range over the
whole segment, because the prover works on the full text either way.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import remez
from remez import hebrew

#: A segment up to this many letters is read whole (about four chapters).
READ_WHOLE = 6000
#: When the model picks passages from a long segment, it reads at most this many letters in all.
READ_AT_MOST = 9000
FOCUS_PASSAGES = 3
LOOKUP_WORDS = 8


@dataclass
class Passage:
    reference: str
    verses: int
    words: int
    letters: int
    reading: list = field(default_factory=list)  # the references actually shown to the model
    sheet: str = ""  # the study sheet for those references
    outline: str = ""  # for a long segment: one line per chapter
    lookup: str = ""  # words the model asked to have looked up across the segment, and where they occur
    notes: list = field(default_factory=list)

    @property
    def whole(self) -> bool:
        return self.reading == [self.reference]


def load(reference: str) -> Passage:
    """Read a segment of the Torah.  Raises ``ValueError`` if the reference is not in it."""
    text = remez.torah().select(reference)
    counts = text.counts()
    passage = Passage(text.label, counts["verses"], counts["words"], counts["letters"])
    if counts["letters"] <= READ_WHOLE:
        passage.reading, passage.sheet = [text.label], study_sheet(text.label)
    else:
        passage.outline = outline(text.label)
    return passage


def study_sheet(reference: str) -> str:
    """Each verse with its words, the ordinary value of each word, and the verse's total."""
    lines = []
    for verse in remez.torah().span(reference):
        values = [sum(hebrew.value(letter) for letter in word) for word in verse.words]
        lines.append(f"{verse.ref}")
        lines.append("  words:  " + " ".join(verse.words))
        lines.append("  values: " + " ".join(map(str, values)) + f"   (verse total {sum(values)}, "
                     f"{sum(map(len, verse.words))} letters)")
    return "\n".join(lines)


def outline(reference: str) -> str:
    """One line per chapter of a long segment: how long it is and how it opens."""
    chapters: dict = {}
    for verse in remez.torah().span(reference):
        entry = chapters.setdefault((verse.book, verse.chapter), {"verses": 0, "opening": verse.words[:8]})
        entry["verses"] += 1
    return "\n".join(f"{book} {chapter}  ({entry['verses']} verses)  {' '.join(entry['opening'])} …"
                     for (book, chapter), entry in chapters.items())


def focus(passage: Passage, chosen: list[dict]) -> None:
    """Take the passages the model chose to read closely, within the reading limit.

    Anything that is not a valid reference, or would take the reading past the
    limit, is left out and noted, so the report says exactly what was read.
    """
    read = 0
    for choice in chosen[:FOCUS_PASSAGES]:
        reference = str(choice.get("ref", "")).strip()
        try:
            text = remez.torah().select(reference)
        except ValueError as error:
            passage.notes.append(f"the model asked to read {reference!r}, which could not be found ({error})")
            continue
        letters = text.counts()["letters"]
        if read + letters > READ_AT_MOST:
            passage.notes.append(f"{text.label} was not read: it would take the reading past {READ_AT_MOST:,} letters")
            continue
        read += letters
        passage.reading.append(text.label)
        passage.notes.append(f"read {text.label}: {choice.get('reason', '').strip()}")
    if not passage.reading:
        raise ValueError("the model chose nothing readable from the outline")
    passage.sheet = "\n\n".join(study_sheet(reference) for reference in passage.reading)


def look_up(passage: Passage, terms: list) -> None:
    """Find the words the model asked about across the whole segment: how often, in which forms, and where.

    A word counts wherever it stands inside a written word, so that a noun is
    found with its prefixes and suffixes attached.  Final letter shapes are
    ignored for matching.
    """
    verses = remez.torah().span(passage.reference)
    lines = []
    for term in terms[:LOOKUP_WORDS]:
        found = hebrew.words_of(str(term))
        if len(found) != 1:
            passage.notes.append(f"could not look up {term!r}: it is not a single Hebrew word")
            continue
        word, key = found[0], hebrew.fold(found[0])
        forms: dict = {}
        places = []
        for verse in verses:
            hits = [w for w in verse.words if key in hebrew.fold(w)]
            for hit in hits:
                forms[hit] = forms.get(hit, 0) + 1
            if hits:
                places.append(verse.ref)
        value = sum(hebrew.value(letter) for letter in word)
        exact = sum(n for form, n in forms.items() if hebrew.fold(form) == key)
        if not forms:
            lines.append(f"{word} (value {value}): does not occur in {passage.reference}")
            continue
        common = sorted(forms.items(), key=lambda item: -item[1])[:8]
        lines.append(f"{word} (value {value}): the word itself {exact} times; found inside "
                     f"{sum(forms.values())} words in {len(places)} verses")
        lines.append("  forms: " + ", ".join(f"{form} ×{n}" for form, n in common)
                     + (f", and {len(forms) - 8} more" if len(forms) > 8 else ""))
        lines.append("  first in: " + ", ".join(places[:12]) + (" …" if len(places) > 12 else ""))
        passage.notes.append(f"looked up {word}")
    passage.lookup = "\n".join(lines)
