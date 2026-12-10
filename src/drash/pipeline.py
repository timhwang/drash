"""The pipeline: propose, judge, refine, choose, prove, explain.

    passage ─► propose ─► check syntax ─► judge ─┐
                  ▲                              │  (repeat for each round)
                  └────────── refine ◄───────────┘
                                 │
                       rank by the judge's scores
                                 │
              prove the best; if that fails, the next best
                                 │
              plain-English proof ─► short exegesis

Two kinds of thing happen here and they are kept apart.  The model proposes,
judges and reflects: it decides what is *worth* investigating and what a result
might mean.  The proof kernel of remez decides what is *true*.
The model is never asked whether a theorem holds, and nothing it says about a
theorem's truth is used.
"""
from __future__ import annotations

import datetime
from dataclasses import asdict, dataclass, field
from typing import Any, Callable

import remez
from remez import kernel, language, prover
from remez.prover.solve import Solver

from . import passage as passages
from . import prompts
from .llm import DEFAULT_MODEL, LLM


@dataclass
class Settings:
    candidates: int = 6  # theorems proposed
    rounds: int = 1  # rounds of refinement after the first judging
    attempts: int = 3  # how many of the ranked theorems to try to prove before giving up
    model: str = DEFAULT_MODEL  # proposes, refines and writes the exegesis
    judge_model: str = DEFAULT_MODEL
    effort: str = "high"
    prefer: str = "either"  # "new" findings, "known" teachings, or "either"


@dataclass
class Candidate:
    id: str
    title: str
    goal: str
    statement: str
    motivation: str
    passage: str
    kind: str
    standing: str = "new"  # "known": a teaching already in the tradition; "new": not placed in any source
    source: str = ""  # for a known teaching, where the proposer says it comes from
    problems: list = field(default_factory=list)  # why the goal cannot be attempted, if it cannot
    scores: dict | None = None
    critique: str = ""
    suggestion: str = ""
    overall: float = 0.0
    status: str = "not tried"  # "proved", "not proved", "not tried", "malformed"
    outcome: str = ""


@dataclass
class Run:
    reference: str
    started: str
    question: str | None = None  # the open question the study started from, if there was one
    settings: Settings | None = None
    passage: passages.Passage | None = None
    history: list = field(default_factory=list)  # every round's candidates with their scores
    candidates: list = field(default_factory=list)  # the final set, best first
    theorem: dict | None = None  # the proved theorem, or None
    chosen: str | None = None  # id of the candidate that was proved
    exegesis: dict | None = None
    usage: dict = field(default_factory=dict)
    text: dict = field(default_factory=dict)  # edition of the Torah used
    kernel: str = kernel.VERSION

    def to_json(self) -> dict:
        return asdict(self)


def generate(reference: str, llm: LLM, settings: Settings | None = None,
             log: Callable[[str], None] = lambda message: None, question: str | None = None) -> Run:
    """Run the whole pipeline on a segment of the Torah.

    With a ``question``, the study starts from it: the model chooses what to
    read and proposes theorems that bear on the question.  The segment may be
    as wide as the whole Torah or as narrow as a verse.
    """
    settings = settings or Settings()
    if settings.prefer not in prompts.PREFERENCES:
        raise ValueError(f"prefer must be one of {', '.join(prompts.PREFERENCES)}")
    question = " ".join(question.split()) if question and question.strip() else None
    passage = passages.load(reference)
    run = Run(passage.reference, datetime.datetime.now().astimezone().isoformat(timespec="seconds"), question,
              settings, passage, text=remez.torah().fingerprint())
    log(f"{passage.reference}: {passage.verses:,} verses, {passage.words:,} words, {passage.letters:,} letters")
    if question:
        log(f"question: {question}")

    if not passage.whole:
        log("too long to read whole; asking the model which passages to read closely and which words to look up")
        chosen = llm.ask("focus", prompts.FOCUS_SYSTEM, prompts.focus(passage, question), prompts.FOCUS,
                         model=settings.model, effort="medium")
        passages.focus(passage, chosen["passages"])
        passages.look_up(passage, chosen.get("terms") or [])
        log("reading " + ", ".join(passage.reading))

    log(f"proposing {settings.candidates} theorems")
    proposed = llm.ask("propose", prompts.proposer_system(), prompts.propose(passage, settings.candidates, question, settings.prefer),
                       prompts.CANDIDATES, model=settings.model, effort=settings.effort)
    candidates = _candidates(proposed, round_number=0)

    for round_number in range(settings.rounds + 1):
        for candidate in candidates:
            candidate.problems = syntax_problems(candidate.goal)
        log(f"judging round {round_number + 1}" + _malformed_note(candidates))
        judged = llm.ask("judge", prompts.JUDGE_SYSTEM, prompts.judge(passage, candidates, question), prompts.JUDGEMENTS,
                         model=settings.judge_model, effort=settings.effort)
        _apply(candidates, judged, prompts.WEIGHTS[settings.prefer])
        run.history.append([asdict(c) for c in candidates])
        log("  best so far: " + "; ".join(f"{c.title} ({c.overall:.2f})" for c in rank(candidates)[:2]))
        if round_number < settings.rounds:
            log("refining")
            improved = llm.ask("refine", prompts.proposer_system(),
                               prompts.refine(passage, candidates, settings.candidates, question, settings.prefer),
                               prompts.CANDIDATES,
                               model=settings.model, effort=settings.effort)
            candidates = _candidates(improved, round_number + 1)

    run.candidates = rank(candidates)
    for candidate in run.candidates:
        if candidate.problems:
            candidate.status, candidate.outcome = "malformed", "; ".join(candidate.problems)

    for candidate in [c for c in run.candidates if not c.problems][: settings.attempts]:
        log(f"attempting to prove: {candidate.title}")
        theorem = prove(candidate.goal)
        if theorem["proved"]:
            candidate.status, candidate.outcome = "proved", theorem["statement"]
            run.theorem, run.chosen = theorem, candidate.id
            log("  proved, and checked by the kernel")
            break
        candidate.status, candidate.outcome = "not proved", theorem["reason"]
        log(f"  not proved: {theorem['reason']}")

    if run.theorem:
        log("writing the exegesis")
        selected = next(c for c in run.candidates if c.id == run.chosen)
        run.exegesis = llm.ask("exegesis", prompts.EXEGESIS_SYSTEM,
                               prompts.exegesis(passage, selected, run.theorem, question),
                               prompts.EXEGESIS, model=settings.model, effort="medium")
    else:
        log("no theorem was proved")
    run.usage = {"stages": llm.usage.stages, "totals": llm.usage.totals()}
    return run

# -- the mechanical parts -------------------------------------------------------

def syntax_problems(goal: str) -> list[str]:
    """Why a goal cannot even be attempted, if it cannot.  Says nothing about whether it is true."""
    try:
        Solver(language.parse_goal(goal))
    except (language.ParseError, prover.Unsolvable) as error:
        return [str(error)]
    return []


def prove(goal: str) -> dict:
    """Hand a goal to the prover.  Whatever comes back as proved has been checked by the kernel."""
    try:
        search = remez.solve(goal, limit=5)
    except (language.ParseError, prover.Unsolvable, kernel.KernelError) as error:
        return {"proved": False, "reason": str(error)}
    if not search.found:
        if not Solver(language.parse_goal(goal)).roles:  # a complete claim: the kernel says why it fails
            return {"proved": False, "reason": "; ".join(search.notes)}
        looked = f" ({'; '.join(search.notes)})" if search.notes else ""
        return {"proved": False, "reason": f"the prover found nothing that makes the goal true{looked}"}
    found = search.found[0]
    # Read the result back as text and have the kernel check it once more, from scratch.
    certificate = remez.prove(found.statement, by=found.proof)
    if not certificate.proved:
        return {"proved": False, "reason": f"the kernel refused the prover's result: {certificate.reason}"}
    return {
        "proved": True,
        "goal": goal,
        "statement": found.statement,
        "proof": found.proof,
        "filled": found.filled,
        "solutions": search.total,
        "complete": search.complete,
        "notes": found.notes + search.notes,
        "readable": remez.readable(certificate),
        "certificate": certificate.to_json(),
    }


def rank(candidates: list) -> list:
    """Best first.  A goal that cannot be attempted goes to the bottom whatever its scores."""
    return sorted(candidates, key=lambda c: (bool(c.problems), -c.overall))


def _candidates(reply: dict, round_number: int) -> list:
    prefix = "abcdefgh"[round_number] if round_number < 8 else f"r{round_number}_"
    made = []
    for number, item in enumerate(reply["candidates"], 1):
        fields = {key: str(item[key]).strip() for key in ("title", "goal", "statement", "motivation", "passage", "kind")}
        standing = "known" if str(item.get("standing", "new")).strip() == "known" else "new"
        source = str(item.get("source", "")).strip() if standing == "known" else ""
        made.append(Candidate(id=f"{prefix}{number}", standing=standing, source=source, **fields))
    return made


def _apply(candidates: list, reply: dict, weights: dict) -> None:
    by_id = {judgement["id"].strip().strip("[]"): judgement for judgement in reply["judgements"]}
    for candidate in candidates:
        judgement = by_id.get(candidate.id)
        if judgement is None:  # the judge skipped it: it cannot be ranked above anything that was judged
            candidate.scores, candidate.overall, candidate.critique = None, 0.0, "(not judged)"
            continue
        candidate.scores = {name: int(judgement[name]) for name in weights}
        candidate.overall = round(sum(weights[name] * score for name, score in candidate.scores.items()), 2)
        candidate.critique, candidate.suggestion = judgement["critique"].strip(), judgement["suggestion"].strip()


def _malformed_note(candidates: list) -> str:
    count = sum(bool(c.problems) for c in candidates)
    return f" ({count} of {len(candidates)} goals do not parse)" if count else ""
