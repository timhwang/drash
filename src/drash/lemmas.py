"""Theorems a run is asked to build on: entries of the shared library, or theorem files on this machine.

A run can be pointed at theorems that are already proved (``drash --build-on``).
They are used in two ways:

- every stage is shown them, and the model is asked for theorems that go
  further than they do;
- where the theorem that is proved restates one of them, or one of its parts,
  as a part of itself, that part of the proof is replaced by a citation of the
  earlier theorem, and the kernel checks the whole again with the earlier
  theorem imported.  The new theorem then rests on the earlier one formally:
  its certificate says so, and its file imports it.

The match is the kernel's own: by exact spelling.  Nothing is taken on trust
here.  A citation the kernel does not accept is dropped, and the proof stands
as the prover wrote it.
"""
from __future__ import annotations

import pathlib
import re

import remez
from remez import language, library
from remez.kernel import terms

from . import shelf

EXTENSION = ".kab"
_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


class LemmaError(ValueError):
    """A theorem named with --build-on that cannot be built on, with why."""


def spelled(statement) -> str:
    """A statement in the kernel's one spelling."""
    return terms.show(language.parse_proposition(statement) if isinstance(statement, str) else statement)


def _prefix(stem: str) -> str:
    """The name remez cites a file's theorems by: 0006-shechem-spells-your-name is shechem_spells_your_name."""
    return re.sub(r"^\d+[-_]", "", stem).replace("-", "_")


def _entry(given: str, manifest: dict | None, name: str, site: str | None) -> dict:
    """An entry of the shared library, named by its number or by its file."""
    if not manifest:
        raise LemmaError(f"--build-on {given}: the library {name} is needed to find it, and it could not be read")
    wanted = given.replace("\\", "/").removeprefix(f"{name}/").removesuffix(EXTENSION)
    for entry in manifest["contents"]:
        stem = pathlib.PurePosixPath(entry["file"]).stem
        if wanted == stem or (wanted.isdigit() and int(wanted) == entry["number"]):
            return {"given": given, "label": f"{name} {entry['id']}", "title": entry["title"],
                    "passage": entry.get("passage") or "", "import": f"{name}/{stem}", "prefix": _prefix(stem),
                    "url": f"{site}/{stem}.html" if site else "", "local": False,
                    "theorems": [{"name": theorem["name"], "statement": spelled(theorem["statement"])}
                                 for theorem in entry["theorems"] if theorem.get("proved", True)]}
    raise LemmaError(f"--build-on {given}: the library {name} has no such entry; it has entries 1 to "
                     f"{manifest['entries']}. For a theorem file of your own, give its path, ending {EXTENSION}")


def _file(given: str) -> dict:
    """A theorem file on this machine.  Every theorem in it must be proved here, by the kernel, before it is built on."""
    path = pathlib.Path(given).expanduser().resolve()
    try:
        source = path.read_text(encoding="utf-8")
        module = language.parse_module(source)
        certificates = remez.check_file(path)
    except OSError as error:
        raise LemmaError(f"--build-on {given}: cannot read it ({error.strerror})") from None
    except language.ParseError as error:
        raise LemmaError(f"--build-on {given}: {error}") from None
    if module.definitions:
        raise LemmaError(f"--build-on {given}: the file makes definitions of its own, so its statements cannot be "
                         "matched word for word; state the theorems without them")
    failed = [certificate.name for certificate in certificates if not certificate.proved]
    if failed or not certificates:
        raise LemmaError(f"--build-on {given}: " + (f"the kernel does not prove {', '.join(failed)}" if failed
                                                    else "the file states no theorems"))
    said = library.header(source)
    return {"given": given, "label": path.name, "title": said.get("title") or path.stem,
            "passage": said.get("passage") or "", "import": str(path), "prefix": _prefix(path.stem), "url": "",
            "local": True,
            "theorems": [{"name": theorem.name, "statement": spelled(theorem.statement)} for theorem in module.theorems]}


def resolve(given: list | None, manifest: dict | None = None, name: str = "masorah", site: str | None = None) -> list:
    """The theorems to build on, from what was written after ``--build-on``.

    A file that is there is a theorem file on this machine.  Anything else
    is an entry of the shared library: its number (``6``, ``0006``) or its file
    (``0006-shechem-spells-your-name``, ``masorah/0006-shechem-spells-your-name``).
    Raises :class:`LemmaError` for one that cannot be found or is not proved.
    """
    found: list = []
    for item in given or []:
        item = str(item).strip()
        if pathlib.Path(item).expanduser().is_file():
            lemma = _file(item)
        else:
            try:
                lemma = _entry(item, manifest, name, site)
            except LemmaError:
                if not item.endswith(EXTENSION):
                    raise
                lemma = _file(item)  # written as a file, and not there: say that
        if lemma["import"] in [other["import"] for other in found]:
            continue  # named twice
        taken = [other["prefix"] for other in found]
        if not _NAME.fullmatch(lemma["prefix"]) or lemma["prefix"] in taken:  # needs a name of its own to be cited by
            lemma["prefix"] = next(f"lemma{number}" for number in range(len(found) + 1, len(found) + 99)
                                   if f"lemma{number}" not in taken)
        found.append(lemma)
    return found


def import_line(lemma: dict) -> str:
    """The line that brings a theorem's file into another: import "masorah/0006-…" """
    stem = pathlib.PurePosixPath(lemma["import"].replace("\\", "/")).name.removesuffix(EXTENSION)
    return f'import "{lemma["import"]}"' + ("" if _prefix(stem) == lemma["prefix"] else f" as {lemma['prefix']}")


def parts(lemmas: list) -> dict[str, str]:
    """Every part of every theorem to build on, with the theorem's label: what a new theorem must go beyond."""
    held: dict[str, str] = {}
    for lemma in lemmas:
        for theorem in lemma["theorems"]:
            for part in shelf.parts(theorem["statement"]):
                held.setdefault(part, f"{lemma['label']} ({lemma['title']})")
    return held


def _citations(lemmas: list) -> dict[str, tuple]:
    """What can be cited: for each statement, and each part of one joined by 'and', the proof that cites it."""
    known: dict[str, tuple] = {}
    for position, lemma in enumerate(lemmas):
        for theorem in lemma["theorems"]:
            name = f"{lemma['prefix']}.{theorem['name']}"
            statement = language.parse_proposition(theorem["statement"])
            known.setdefault(terms.show(statement), (terms.Cite(name), position))
            if isinstance(statement, terms.All):
                for index, part in enumerate(statement.parts, 1):
                    known.setdefault(terms.show(part), (terms.Part(name, index), position))
    return known


def cite(statement: str, proof: str, lemmas: list) -> tuple[str, list]:
    """A proof with each part that an earlier theorem already proves cited, not worked out again.

    Returns the proof as text, and the theorems cited (members of ``lemmas``).
    If nothing in the statement is one of their statements or parts, the proof
    comes back as it was.  Whether the result holds is for the kernel to say:
    see :func:`check`.
    """
    known = _citations(lemmas)
    used: list[int] = []

    def walk(claim, how):
        cited = known.get(terms.show(claim))
        if cited:
            used.append(cited[1])
            return cited[0]
        if isinstance(claim, terms.All):
            if isinstance(how, terms.Decide):  # worked out all at once: take it part by part, so that a part can be cited
                pieces = tuple(walk(part, terms.Decide()) for part in claim.parts)
                return terms.Split(pieces) if any(not isinstance(piece, terms.Decide) for piece in pieces) else how
            if isinstance(how, terms.Split) and len(how.parts) == len(claim.parts):
                return terms.Split(tuple(walk(part, piece) for part, piece in zip(claim.parts, how.parts)))
        return how

    try:
        rewritten = walk(language.parse_proposition(statement), language.parse_proof(proof))
    except language.ParseError:
        return proof, []
    if not used:
        return proof, []
    return terms.show(rewritten), [lemmas[position] for position in dict.fromkeys(used)]


def flat(proof: str) -> str:
    """A proof with a split inside a split written as one split.

    remez spells ``(P and Q) and R`` as ``P and Q and R``, so a proof found for
    the first has to be flattened the same way before it fits the statement as
    it is written down.
    """
    def level(node):
        if isinstance(node, terms.Split):
            pieces = []
            for piece in map(level, node.parts):
                pieces += list(piece.parts) if isinstance(piece, terms.Split) else [piece]
            return terms.Split(tuple(pieces))
        if isinstance(node, terms.Case):
            return terms.Case(node.index, level(node.proof))
        if isinstance(node, terms.Witness):
            return terms.Witness(node.value, level(node.proof))
        return node
    try:
        return terms.show(level(language.parse_proof(proof)))
    except language.ParseError:
        return proof


def source(statement: str, proof: str, cited: list, name: str = "claim") -> str:
    """A theorem and its proof as a file's text, importing what the proof cites."""
    imports = "".join(import_line(lemma) + "\n" for lemma in cited)
    return f"{imports}{chr(10) if imports else ''}theorem {name} : {statement}\nby {proof}\n"


def check(statement: str, proof: str, cited: list):
    """Have the kernel check a proof that cites earlier theorems, importing them.  Returns the certificate.

    The imported files are checked in full first, by this kernel on this
    machine: a theorem is cited only if it was proved in this very check.
    """
    return remez.check_source(source(statement, proof, cited))[0]


def listing(lemmas: list) -> str:
    """The theorems to build on, as the model is shown them."""
    lines = []
    for lemma in lemmas:
        where = f" [{lemma['passage']}]" if lemma["passage"] else ""
        lines.append(f"- {lemma['label']}: {lemma['title']}{where}")
        for theorem in lemma["theorems"]:
            lines.append(f"    states: {theorem['statement']}")
            stated = language.parse_proposition(theorem["statement"])
            if isinstance(stated, terms.All):
                lines += [f"      part {number}: {terms.show(piece)}" for number, piece in enumerate(stated.parts, 1)]
    return "\n".join(lines)
