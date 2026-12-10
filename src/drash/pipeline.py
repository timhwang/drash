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


@dataclass
class Candidate:
    id: str
    title: str
    goal: str
    statement: str
    motivation: str
    passage: str
    kind: str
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
    settings: Settings
    passage: passages.Passage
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
             log: Callable[[str], None] = lambda message: None) -> Run:
    """Run the whole pipeline on a segment of the Torah."""
    settings = settings or Settings()
    passage = passages.load(reference)
    run = Run(passage.reference, datetime.datetime.now().astimezone().isoformat(timespec="seconds"), settings, passage,
              text=remez.torah().fingerprint())
    log(f"{passage.reference}: {passage.verses:,} verses, {passage.words:,} words, {passage.letters:,} letters")

    if not passage.whole:
        log("too long to read whole; asking the model which passages to read closely")
        chosen = llm.ask("focus", prompts.FOCUS_SYSTEM, prompts.focus(passage), prompts.FOCUS,
                         model=settings.model, effort="medium")
        passages.focus(passage, chosen["passages"])
        log("reading " + ", ".join(passage.reading))

    log(f"proposing {settings.candidates} theorems")
    proposed = llm.ask("propose", prompts.proposer_system(), prompts.propose(passage, settings.candidates),
                       prompts.CANDIDATES, model=settings.model, effort=settings.effort)
    candidates = _candidates(proposed, round_number=0)

    for round_number in range(settings.rounds + 1):
        for candidate in candidates:
            candidate.problems = syntax_problems(candidate.goal)
        log(f"judging round {round_number + 1}" + _malformed_note(candidates))
        judged = llm.ask("judge", prompts.JUDGE_SYSTEM, prompts.judge(passage, candidates), prompts.JUDGEMENTS,
                         model=settings.judge_model, effort=settings.effort)
        _apply(candidates, judged)
        run.history.append([asdict(c) for c in candidates])
        log("  best so far: " + "; ".join(f"{c.title} ({c.overall:.2f})" for c in rank(candidates)[:2]))
        if round_number < settings.rounds:
            log("refining")
            improved = llm.ask("refine", prompts.proposer_system(),
                               prompts.refine(passage, candidates, settings.candidates), prompts.CANDIDATES,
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
        run.exegesis = llm.ask("exegesis", prompts.EXEGESIS_SYSTEM, prompts.exegesis(passage, selected, run.theorem),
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
        return {"proved": False, "reason": "; ".join(search.notes) or "the prover found nothing that makes the goal true"}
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
    return [Candidate(id=f"{prefix}{number}", **{key: str(item[key]).strip() for key in
                                                  ("title", "goal", "statement", "motivation", "passage", "kind")})
            for number, item in enumerate(reply["candidates"], 1)]


def _apply(candidates: list, reply: dict) -> None:
    by_id = {judgement["id"].strip().strip("[]"): judgement for judgement in reply["judgements"]}
    for candidate in candidates:
        judgement = by_id.get(candidate.id)
        if judgement is None:  # the judge skipped it: it cannot be ranked above anything that was judged
            candidate.scores, candidate.overall, candidate.critique = None, 0.0, "(not judged)"
            continue
        candidate.scores = {name: int(judgement[name]) for name in prompts.WEIGHTS}
        candidate.overall = round(sum(prompts.WEIGHTS[name] * score for name, score in candidate.scores.items()), 2)
        candidate.critique, candidate.suggestion = judgement["critique"].strip(), judgement["suggestion"].strip()


def _malformed_note(candidates: list) -> str:
    count = sum(bool(c.problems) for c in candidates)
    return f" ({count} of {len(candidates)} goals do not parse)" if count else ""
