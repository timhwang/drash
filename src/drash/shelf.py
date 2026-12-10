"""What has already been proved: reading the shared library so that a run does not repeat it.

The library is masorah, the signed collection of theorems that remez keeps a
copy of.  A run uses it in three ways:

- the model is shown the entries most relevant to the passage and told not to
  propose them again;
- a proposal whose goal is already in the library is marked, sent to the bottom
  of the ranking, and never attempted;
- a result the prover finds is compared with the library before it is accepted,
  so that filling a blank with something already known does not count as a find.

The comparison is exact and mechanical: a claim repeats the library when every
part of it (each side of an "and") is, in the kernel's spelling, a part of some
theorem there.  A claim worded differently, or with its sides the other way
round, is not caught by this; the model is asked to avoid those.
"""
from __future__ import annotations

import re
from typing import Callable

from remez import kernel, language, library
from remez.kernel import terms

DEFAULT = "masorah"
_HEBREW = re.compile(r"[א-ת]+")


def load(name: str = DEFAULT, log: Callable[[str], None] = lambda message: None, fetch: bool = True) -> dict | None:
    """The library's manifest: brought up to date if possible, else the copy on this machine, else None."""
    try:
        chosen = library.get(name)
    except library.LibraryError as error:
        log(f"library: {error}; carrying on without one")
        return None
    if fetch:
        try:
            manifest = library.sync(chosen)
            log(f"library: {name}, {manifest['entries']} entries, signed {manifest['generated']}")
            return manifest
        except library.LibraryError as error:
            reason = str(error).splitlines()[0]
    else:
        reason = "not fetched"
    try:
        manifest = library.manifest_of(chosen)
        library.verify(chosen.home, chosen.signer)
    except library.LibraryError:
        log(f"library: {name} could not be read ({reason}); carrying on without it, so repeats are not checked")
        return None
    log(f"library: {name} could not be brought up to date ({reason}); using the copy here, "
        f"{manifest['entries']} entries, signed {manifest['generated']}")
    return manifest


def parts(claim: str) -> list[str]:
    """The parts of a claim joined by "and", each in the kernel's spelling.  Empty if it cannot be read."""
    try:
        node = language.parse_proposition(claim)
    except (language.ParseError, kernel.KernelError):
        return []

    def split(node) -> list:
        return [piece for part in node.parts for piece in split(part)] if isinstance(node, terms.All) else [node]
    return [terms.show(piece) for piece in split(node)]


def label(entry: dict) -> str:
    return f"{entry['id']} ({entry['title']})"


def known(manifest: dict | None) -> dict[str, str]:
    """Every part of every theorem in the library, with the entry it comes from."""
    found: dict[str, str] = {}
    for entry in (manifest or {}).get("contents", []):
        for theorem in entry["theorems"]:
            for part in parts(theorem["statement"]):
                found.setdefault(part, label(entry))
    return found


def repeats(claim: str, known: dict[str, str]) -> str:
    """The entries that already hold this claim, if every part of it is in the library; else ''."""
    pieces = parts(claim)
    if not known or not pieces or any(piece not in known for piece in pieces):
        return ""
    return ", ".join(dict.fromkeys(known[piece] for piece in pieces))


def relevant(manifest: dict | None, passage, limit: int = 40) -> list[dict]:
    """The entries to show the model: those that share most Hebrew words with what is being read, newest first."""
    if not manifest:
        return []
    reading = set(_HEBREW.findall(f"{passage.sheet} {getattr(passage, 'lookup', '') or ''}"))

    def shared(entry: dict) -> int:
        words = set(_HEBREW.findall(" ".join(theorem["statement"] for theorem in entry["theorems"])))
        return len(words & reading)
    return sorted(manifest["contents"], key=lambda entry: (-shared(entry), -entry["number"]))[:limit]


def listing(manifest: dict | None, passage, limit: int = 40) -> str:
    """The relevant entries as text for the model, or '' if there is nothing to show."""
    shown = relevant(manifest, passage, limit)
    if not shown:
        return ""
    lines = []
    for entry in shown:
        where = f" [{entry['passage']}]" if entry["passage"] else ""
        lines.append(f"- {entry['id']} {entry['title']}{where}: "
                     + " ; ".join(theorem["statement"] for theorem in entry["theorems"]))
    more = manifest["entries"] - len(shown)
    return "\n".join(lines) + (f"\n(and {more} more entries not shown)" if more > 0 else "")
