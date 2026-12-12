"""Writing up a run: a report to read, the full record, and the theorem as a file the kernel can re-check.

The report is for a reader, and opens straight on the theorem: then its proof,
the exegesis, and a short record that names the passage and any question.  How
the theorem was chosen (every proposal, the judge's score and comments, what
the model chose to read) is kept in ``run.json``, not in the report.
"""
from __future__ import annotations

import json
import pathlib
import re

from . import prompts
from .pipeline import Run

_STYLE = {"new": "new, findings not in the tradition", "known": "known, teachings already in the tradition",
          "deep": "deep, theorems that reach beyond one word against another",
          "simple": "simple, one relation between two words"}


def _style(style: str) -> str:
    return "; ".join(_STYLE[part] for part in prompts.parts(style) if part) or "default, no particular emphasis"


_STATUS = {"proved": "proved", "not proved": "not proved", "not tried": "not tried", "malformed": "goal did not parse",
           "in library": "not new"}


def markdown(run: Run) -> str:
    lines = []
    chosen = next((c for c in run.candidates if c.id == run.chosen), None)
    if chosen is None:
        lines += ["# No theorem was proved", "",
                  "The model proposed theorems and the best of them were tried, but the proof kernel accepted "
                  "none. Nothing is claimed about this passage.", "", "## What was tried", ""]
        for candidate in run.candidates:
            if candidate.status in ("not proved", "malformed", "in library"):
                lines.append(f"- **{candidate.title}.** `{_cell(candidate.goal, 200)}` — {_STATUS[candidate.status]}: "
                             f"{_cell(candidate.outcome, 200)}")
        lines.append("")
    else:
        theorem = run.theorem
        lines += [f"# The theorem: {chosen.title}", "", chosen.statement, "",
                  f"*Why it was proposed.* {_linked(chosen.motivation, _behind(chosen, chosen.citations))}", "",
                  "*Known or new.* " + _standing(chosen), "",
                  "## Formal statement and proof", "",
                  "```", *(theorem.get("imports") or []), f"theorem : {theorem['statement']}", f"by {theorem['proof']}",
                  "```", "",
                  f"Checked by the proof kernel of remez (kernel {run.kernel}).", ""]
        if theorem.get("cites"):
            lines += ["The proof cites " + ", ".join(_built_on(lemma, False) for lemma in run.building if lemma.get("cited"))
                      + ". Those parts are taken from the earlier proofs, which the kernel checked again here, and are "
                        "not worked out a second time.", ""]
        if theorem["filled"]:
            lines += ["The goal was proposed with blanks, which the prover filled: "
                      + ", ".join(f"`{hole}` = {value}" for hole, value in theorem["filled"].items()) + ".", ""]
        if theorem["solutions"] > 1:
            more = "" if theorem["complete"] else " or more"
            lines += [f"This is one of {theorem['solutions']}{more} ways the goal can be satisfied.", ""]
        lines += ["## The proof in plain words", "", "```", theorem["readable"], "```", "",
                  "## Exegesis", "",
                  _linked(run.exegesis["exegesis"], _behind(chosen, run.exegesis.get("citations"))), "",
                  f"**What was proved:** {run.exegesis['what_was_shown']}", ""]
        lines += _sources(run, chosen)

    if run.segulah:
        lines += ["## Segulah", "",
                  f"> {run.segulah['hebrew']}", ">",
                  f"> *{run.segulah['english']}*", ">",
                  f"> {run.segulah['source']}", "",
                  f"Recited before the work began. {run.segulah['purpose']}", ""]

    totals = run.usage.get("totals", {})
    lines += ["## Record", "",
              f"- Passage: {_place(run.reference)}"]
    if run.question:
        lines.append(f"- Question: {run.question}")
    lines += [f"- Run: {run.started}",
              f"- Models: {run.settings.model} (proposing, refining, exegesis), {run.settings.judge_model} (judging), "
              f"effort {run.settings.effort}",
              f"- Style: {_style(run.settings.style)}",
              f"- Text: {run.text.get('title', '')}, {run.text.get('edition', '')}"]
    if run.exploration:
        lines.append(f"- Exploration: {len(run.exploration['calls'])} tool calls before proposing")
    if run.library:
        lines.append(f"- Library: {_library(run.library['name'])}")
    if run.resources:
        lines.append("- Resources: " + ", ".join(f"[{resource['title']}]({resource['url']})" for resource in run.resources))
    if run.building:
        lines.append("- Builds on: " + "; ".join(_built_on(lemma, bool(chosen)) for lemma in run.building))
    lines += [
              f"- Tokens: {totals.get('input', 0):,} in ({totals.get('cache_read', 0):,} more read from cache), "
              f"{totals.get('output', 0):,} out, over {totals.get('calls', 0)} calls"]
    return "\n".join(lines) + "\n"


def _built_on(lemma: dict, proved: bool) -> str:
    """A theorem the study was asked to build on, as a link where it has a page, with whether the proof cites it."""
    name = f"{lemma['label']}, {lemma['title']}"
    how = "" if not proved else " (cited in the proof)" if lemma.get("cited") else " (not cited in the proof)"
    return (f"[{name}]({lemma['url']})" if lemma.get("url") else name) + how


#: Where a shared library can be read, when it has a site of its own.
LIBRARY_SITES = {"masorah": "https://masorah.dev"}


def _library(name: str) -> str:
    """A library's name as a link: to its site if it has one, else to its repository if that is on GitHub."""
    address = LIBRARY_SITES.get(name)
    if not address:
        try:
            from remez import library
            known = library.get(name)
            address = f"https://github.com/{known.repository}" if known.hosted else None
        except Exception:  # a library this machine does not know: the name alone will do
            address = None
    return f"[{name}]({address})" if address else name


def _behind(chosen, citations) -> list:
    """The confirmed citations that may stand behind a name in a paragraph: its own, and the theorem's source."""
    return list(citations or []) + ([chosen.citation] if chosen.citation else [])


def _names(citation: dict) -> list[str]:
    """The ways a paragraph might name a source, most exact first."""
    title = citation["title"]
    names = [title, title.split(" on ")[0]]
    if title.startswith("Ramban"):
        names.append("Nachmanides")
    if "Zohar" in title:
        names.append("Zohar")
    if citation["kind"] == "Midrash":
        names += ["midrash", "Midrash"]
    if citation["kind"] == "Talmud":
        names.append("Talmud")
    return [name for position, name in enumerate(names) if name and name not in names[:position]]


def _linked(text: str, citations: list) -> str:
    """A paragraph with each source it names linked to that source's page, where a confirmed citation stands behind it.

    Only the first mention of each source is linked, and only the name: nothing else in the paragraph is
    changed.  A source cited but never named in the paragraph gets no link here; the Sources section lists it.
    """
    parts: list[tuple[str, bool]] = [(text, False)]  # stretches of the paragraph, and whether each is already a link
    done: set = set()
    for citation in citations:
        if citation["ref"] in done:
            continue
        for name in _names(citation):
            pattern = re.compile(rf"(?<![\w\[]){re.escape(name)}(?![\w\]])")
            for position, (stretch, is_link) in enumerate(parts):
                found = None if is_link else pattern.search(stretch)
                if found:
                    parts[position:position + 1] = [(stretch[:found.start()], False),
                                                    (f"[{found.group(0)}]({citation['url']})", True),
                                                    (stretch[found.end():], False)]
                    done.add(citation["ref"])
                    break
            if citation["ref"] in done:
                break
    return "".join(stretch for stretch, _ in parts)


def _standing(chosen) -> str:
    """Whether the theorem is a known teaching, and how far that was confirmed."""
    if chosen.standing != "known":
        return "No earlier source known for this specific proposition."
    if chosen.citation:
        return (f"A known teaching, confirmed in [{chosen.citation['ref']}]({chosen.citation['url']}), "
                f"which has the words: “{chosen.citation['quote']}”")
    named = f" The model names {chosen.source.rstrip('.')}." if chosen.source else ""
    return (f"Said to be a known teaching, but not confirmed.{named} No source for it was found among those "
            "read, so treat the attribution as the model's recollection.")


def _sources(run: Run, chosen) -> list[str]:
    """The Sources section: the quotations that were confirmed, and the Ramak's chapter for each method used."""
    exegesis = run.exegesis or {}
    # the theorem's own source, then what its motivation cites, then what the exegesis cites; each quotation once
    offered = list(chosen.citations) + list(exegesis.get("citations") or [])
    if chosen.citation:
        offered.insert(0, {**chosen.citation, "says": ""})
    kept: dict = {}
    for citation in offered:
        key = (citation["ref"], " ".join(citation["quote"].split()))
        if key not in kept or (citation.get("says") and not kept[key].get("says")):
            kept[key] = citation
    citations = list(kept.values())
    dropped = list(chosen.dropped) + list(exegesis.get("dropped") or [])
    if not (citations or run.methods or dropped or chosen.unanchored or exegesis.get("unanchored")):
        return []
    lines = ["## Sources", ""]
    if citations:
        for citation in citations:
            says = f" {citation['says']}" if citation.get("says") else ""
            lines.append(f"- **[{citation['ref']}]({citation['url']}).**{says} “{citation['quote']}”")
        lines.append("")
    if dropped:
        lines += [f"{len(dropped)} citation{'s' if len(dropped) != 1 else ''} the model offered did not pass the "
                  "check and "+ ("were" if len(dropped) != 1 else "was") + " left out.", ""]
    for where, names in (("The paragraph on why it was proposed", chosen.unanchored),
                         ("The exegesis", exegesis.get("unanchored"))):
        if names:
            lines += [f"{where} names " + ", ".join(names) + " without a confirmed quotation. "
                      "Read that as the model's recollection, not as a citation.", ""]
    if run.methods:
        lines += ["The methods used, where R. Moshe Cordovero (the Ramak) sets them out in *Pardes Rimmonim*, Gate 30:", ""]
        for method in run.methods:
            lines.append(f"- `{method['operation']}` ({method['hebrew']}): [{method['where']}]({method['url']})")
        lines.append("")
    return lines


def theorem_file(run: Run) -> str | None:
    """The proved theorem as a file that ``remez check`` verifies with the kernel alone."""
    if not run.theorem:
        return None
    chosen = next(c for c in run.candidates if c.id == run.chosen)
    name = re.sub(r"[^a-z0-9]+", "_", chosen.title.lower()).strip("_") or "theorem"
    name = name if name[0].isalpha() else f"t_{name}"
    return (f"-- Title: {chosen.title}\n-- Passage: {_place(run.reference)}\n"
            f"-- Proposed by an AI model; proved by the prover of remez.\n-- {chosen.statement}\n\n"
            + "".join(f"{line}\n" for line in run.theorem.get("imports") or [])
            + ("\n" if run.theorem.get("imports") else "")
            + f"theorem {name} : {run.theorem['statement']}\nby {run.theorem['proof']}\n")


def save(run: Run, directory: str | pathlib.Path) -> pathlib.Path:
    """Write report.md, run.json and (if a theorem was proved) theorem.kab into a new folder."""
    slug = re.sub(r"[^a-z0-9]+", "-", run.reference.lower()).strip("-")
    if run.question:
        slug += "-q-" + re.sub(r"[^a-z0-9]+", "-", run.question.lower()).strip("-")[:40].strip("-")
    stamp = re.sub(r"[^0-9]", "", run.started)[:14]
    folder = pathlib.Path(directory) / f"{stamp}-{slug}"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "report.md").write_text(markdown(run), encoding="utf-8")
    (folder / "run.json").write_text(json.dumps(run.to_json(), ensure_ascii=False, indent=1), encoding="utf-8")
    theorem = theorem_file(run)
    if theorem:
        (folder / "theorem.kab").write_text(theorem, encoding="utf-8")
    return folder


def _place(reference: str) -> str:
    return "the whole Torah" if reference.lower() == "torah" else reference


def _cell(text: str, limit: int = 80) -> str:
    text = " ".join(str(text).split()).replace("|", "\\|")
    return text if len(text) <= limit else text[: limit - 1] + "…"
