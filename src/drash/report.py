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
                  f"*Why it was proposed.* {chosen.motivation}", "",
                  "*Known or new.* " + (f"A known teaching: {chosen.source or 'no source was named'}."
                                        if chosen.standing == "known" else
                                        "New: the model knows of no earlier source for it."), "",
                  "## Formal statement and proof", "",
                  "```", f"theorem : {theorem['statement']}", f"by {theorem['proof']}", "```", "",
                  f"Checked by the proof kernel of remez (kernel {run.kernel}).", ""]
        if theorem["filled"]:
            lines += ["The goal was proposed with blanks, which the prover filled: "
                      + ", ".join(f"`{hole}` = {value}" for hole, value in theorem["filled"].items()) + ".", ""]
        if theorem["solutions"] > 1:
            more = "" if theorem["complete"] else " or more"
            lines += [f"This is one of {theorem['solutions']}{more} ways the goal can be satisfied.", ""]
        lines += ["## The proof in plain words", "", "```", theorem["readable"], "```", "",
                  "## Exegesis", "",
                  run.exegesis["exegesis"], "",
                  f"**What was proved:** {run.exegesis['what_was_shown']}", ""]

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
        lines.append(f"- Library: {run.library['name']}, {run.library['entries']} entries consulted so as not to "
                     f"repeat them (signed {run.library['signed']})")
    lines += [
              f"- Tokens: {totals.get('input', 0):,} in ({totals.get('cache_read', 0):,} more read from cache), "
              f"{totals.get('output', 0):,} out, over {totals.get('calls', 0)} calls"]
    return "\n".join(lines) + "\n"


def theorem_file(run: Run) -> str | None:
    """The proved theorem as a file that ``remez check`` verifies with the kernel alone."""
    if not run.theorem:
        return None
    chosen = next(c for c in run.candidates if c.id == run.chosen)
    name = re.sub(r"[^a-z0-9]+", "_", chosen.title.lower()).strip("_") or "theorem"
    name = name if name[0].isalpha() else f"t_{name}"
    return (f"-- Title: {chosen.title}\n-- Passage: {_place(run.reference)}\n"
            f"-- Proposed by an AI model; proved by the prover of remez.\n-- {chosen.statement}\n\n"
            f"theorem {name} : {run.theorem['statement']}\nby {run.theorem['proof']}\n")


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
