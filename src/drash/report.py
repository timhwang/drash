"""Writing up a run: a report to read, the full record, and the theorem as a file the kernel can re-check."""
from __future__ import annotations

import json
import pathlib
import re

from .pipeline import Run

_STATUS = {"proved": "proved", "not proved": "not proved", "not tried": "not tried", "malformed": "goal did not parse"}


def markdown(run: Run) -> str:
    lines = [f"# {run.reference}: an exegesis by proof", ""]
    passage = run.passage
    if not passage.whole:
        lines += [f"*The segment is {passage.verses:,} verses long. The model read these passages closely: "
                  f"{', '.join(passage.reading)}.*", ""]
    chosen = next((c for c in run.candidates if c.id == run.chosen), None)
    if chosen is None:
        lines += ["## No theorem was proved", "",
                  "The model proposed theorems and the best of them were tried, but the proof kernel accepted "
                  "none. Nothing is claimed about this passage. The attempts are listed below.", ""]
    else:
        theorem = run.theorem
        lines += [f"## The theorem: {chosen.title}", "", chosen.statement, "",
                  f"*Why it was proposed.* {chosen.motivation}", "",
                  "### Formal statement and proof", "",
                  "```", f"theorem : {theorem['statement']}", f"by {theorem['proof']}", "```", "",
                  f"Checked by the proof kernel of remez (kernel {run.kernel}). "
                  "The model's opinion played no part in this verdict.", ""]
        if theorem["filled"]:
            lines += ["The goal was proposed with blanks, which the prover filled: "
                      + ", ".join(f"`{hole}` = {value}" for hole, value in theorem["filled"].items()) + ".", ""]
        if theorem["solutions"] > 1:
            more = "" if theorem["complete"] else " or more"
            lines += [f"**This is one of {theorem['solutions']}{more} ways the goal can be satisfied.** "
                      "The more ways there are, the less any one of them shows.", ""]
        lines += ["### The proof in plain words", "", "```", theorem["readable"], "```", "",
                  "### Exegesis", "",
                  "*Written by an AI model. It is an interpretation offered for reflection, not a finding; only "
                  "the theorem above was checked.*", "",
                  run.exegesis["exegesis"], "",
                  f"**What was shown, and no more:** {run.exegesis['what_was_shown']}", ""]

    lines += ["## How the theorem was chosen", "",
              f"The model proposed {run.settings.candidates} theorems; a judge scored them from 1 to 5 on five "
              f"criteria; the set was refined {run.settings.rounds} time(s); and the best were tried in order "
              f"until one was proved (at most {run.settings.attempts}).", "",
              "| | Theorem | Goal | Score | Outcome |", "|---|---|---|---|---|"]
    for candidate in run.candidates:
        mark = "**→**" if candidate.id == run.chosen else ""
        outcome = _STATUS[candidate.status]
        if candidate.status in ("not proved", "malformed"):
            outcome += f": {_cell(candidate.outcome, 140)}"
        lines.append(f"| {mark} | {_cell(candidate.title)} | `{_cell(candidate.goal, 200)}` | {candidate.overall:.2f} | {outcome} |")
    lines += ["", "The judge's comments on each:", ""]
    for candidate in run.candidates:
        scores = ", ".join(f"{name.replace('_', ' ')} {value}" for name, value in (candidate.scores or {}).items())
        lines += [f"- **{candidate.title}** ({scores or 'not judged'}). {candidate.critique}"]

    totals = run.usage.get("totals", {})
    lines += ["", "## Record", "",
              f"- Run: {run.started}",
              f"- Models: {run.settings.model} (proposing, refining, exegesis), {run.settings.judge_model} (judging), "
              f"effort {run.settings.effort}",
              f"- Text: {run.text.get('title', '')}, {run.text.get('edition', '')}",
              f"- Tokens: {totals.get('input', 0):,} in ({totals.get('cache_read', 0):,} more read from cache), "
              f"{totals.get('output', 0):,} out, over {totals.get('calls', 0)} calls"]
    lines += [f"- {note}" for note in passage.notes]
    return "\n".join(lines) + "\n"


def theorem_file(run: Run) -> str | None:
    """The proved theorem as a file that ``remez check`` verifies with the kernel alone."""
    if not run.theorem:
        return None
    chosen = next(c for c in run.candidates if c.id == run.chosen)
    name = re.sub(r"[^a-z0-9]+", "_", chosen.title.lower()).strip("_") or "theorem"
    name = name if name[0].isalpha() else f"t_{name}"
    return (f"-- {chosen.title}\n-- Proposed by an AI model for {run.reference}; proved by the prover of "
            f"remez.\n-- {chosen.statement}\n\n"
            f"theorem {name} : {run.theorem['statement']}\nby {run.theorem['proof']}\n")


def save(run: Run, directory: str | pathlib.Path) -> pathlib.Path:
    """Write report.md, run.json and (if a theorem was proved) theorem.kab into a new folder."""
    slug = re.sub(r"[^a-z0-9]+", "-", run.reference.lower()).strip("-")
    stamp = re.sub(r"[^0-9]", "", run.started)[:14]
    folder = pathlib.Path(directory) / f"{stamp}-{slug}"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "report.md").write_text(markdown(run), encoding="utf-8")
    (folder / "run.json").write_text(json.dumps(run.to_json(), ensure_ascii=False, indent=1), encoding="utf-8")
    theorem = theorem_file(run)
    if theorem:
        (folder / "theorem.kab").write_text(theorem, encoding="utf-8")
    return folder


def _cell(text: str, limit: int = 80) -> str:
    text = " ".join(str(text).split()).replace("|", "\\|")
    return text if len(text) <= limit else text[: limit - 1] + "…"
