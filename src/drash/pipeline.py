"""The pipeline: propose, judge, refine, choose, prove, explain.

    passage ─► propose ─► check syntax ─► judge ─┐
                  ▲                              │  (repeat for each round)
                  └────────── refine ◄───────────┘
                                 │
                       rank by the judge's score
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
import json
import dataclasses
from dataclasses import asdict, dataclass, field
from typing import Any, Callable

import remez
from remez import kernel, language, prover
from remez.prover.solve import Solver

from . import passage as passages
from . import segulah as segulot
from . import lemmas, prompts, shelf
from . import resources as kept
from . import sources as traditional
from .llm import DEFAULT_MODEL, LLM


@dataclass
class Settings:
    candidates: int = 6  # theorems proposed
    rounds: int = 1  # rounds of refinement after the first judging
    attempts: int = 3  # how many of the ranked theorems to try to prove before giving up
    model: str = DEFAULT_MODEL  # proposes, refines and writes the exegesis
    judge_model: str = DEFAULT_MODEL
    effort: str = "high"
    style: str = "default"  # what the study puts first: "simple" or "deep", "new" or "known", one of each
    #                         ("simple,new"), or "default" for no emphasis
    segulah: bool = False  # open the work with a traditional text for protection and a good outcome
    explore: int = 0  # tool calls the model may make to explore the passage before proposing; 0 for none
    sources: bool = False  # fetch the traditional sources linked to the passage, and check every citation against them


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
    score: int = 0  # the judge's score, 1 to 10; 0 if the judge did not score it
    faithful: bool = True  # whether the judge found that the goal says what the plain statement says
    critique: str = ""
    suggestion: str = ""
    status: str = "not tried"  # "proved", "not proved", "not tried", "malformed", "in library"
    outcome: str = ""
    repeats: str = ""  # the library entries that already hold this goal, if it is there already
    cites: str = ""  # for a known teaching: the id of the source the proposer cited, as it gave it
    quote: str = ""  # and the words it quoted from that source
    citation: dict | None = None  # that citation, once the quoted words have been found in the source's text
    citation_problem: str = ""  # why there is no confirmed citation, for a teaching said to be known
    cited: list = field(default_factory=list)  # what the proposer cited for its statement and motivation, as given
    citations: list = field(default_factory=list)  # those of them whose quoted words were found in the source
    dropped: list = field(default_factory=list)  # those that were not, each with why
    unanchored: list = field(default_factory=list)  # sources the statement or motivation names with no quotation behind
    resources: list = field(default_factory=list)  # the names of the resources the proposer says it builds on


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
    segulah: dict | None = None  # the text recited before the work began, if one was asked for
    library: dict | None = None  # the shared library consulted so as not to repeat it, if there was one
    exploration: dict | None = None  # what the model found with the tools before proposing, if it explored
    sources: dict | None = None  # the traditional sources read for the passage, if they were fetched
    resources: list = field(default_factory=list)  # the resources the proved theorem builds on, among those the model loaded
    building: list = field(default_factory=list)  # the theorems the study was asked to build on; "cited" if the proof cites one
    methods: list = field(default_factory=list)  # the letter methods the theorem uses, each with the Ramak's chapter

    def to_json(self) -> dict:
        return asdict(self)


def generate(reference: str, llm: LLM, settings: Settings | None = None,
             log: Callable[[str], None] = lambda message: None, question: str | None = None,
             library: dict | None = None, fetch_sources: Callable | None = None,
             build_on: list | None = None) -> Run:
    """Run the whole pipeline on a segment of the Torah.

    With a ``question``, the study starts from it: the model chooses what to
    read and proposes theorems that bear on the question.  The segment may be
    as wide as the whole Torah or as narrow as a verse.

    ``library`` is the manifest of a shared library of proved theorems (see
    :func:`drash.shelf.load`).  With one, the model is told what is already
    there, and nothing already there is attempted or reported as a result.

    With ``settings.sources``, the traditional sources linked to the passage are
    fetched first (by ``fetch_sources``, which is :func:`drash.sources.load`
    unless another is given).  The model may then cite only from them, and every
    citation is checked against the source's text before it is believed.

    While it explores, proposes and refines, the model can load any of the resources kept
    with drash (:mod:`drash.resources`), such as the seventy-two names.  Whether
    to load one is the model's choice.  What it loads is shown again to the
    proposer and the refiner, and may be built on without a citation.  Each
    proposal says which resources it builds on; the writer of the exegesis is
    shown, and the run records, only those of the theorem that was proved.

    ``build_on`` is a list of theorems already proved (from
    :func:`drash.lemmas.resolve`).  Every stage is shown them and asked for
    theorems that go further.  Where the theorem that is proved restates one of
    them, or a part of one, the proof cites it, and the kernel checks the
    result with the earlier theorem imported.
    """
    settings = settings or Settings()
    settings = dataclasses.replace(settings, style=prompts.style_name(settings.style))  # ValueError if it is not one
    question = " ".join(question.split()) if question and question.strip() else None
    recited = segulot.choose().to_json() if settings.segulah else None
    if recited:  # before anything else is done
        log(f"segulah ({recited['source']}): {recited['hebrew']}")
    passage = passages.load(reference)
    run = Run(passage.reference, datetime.datetime.now().astimezone().isoformat(timespec="seconds"), question,
              settings, passage, text=remez.torah().fingerprint(), segulah=recited)
    build_on = list(build_on or [])
    building = lemmas.listing(build_on)  # the theorems to build on, as the model is shown them
    run.building = [{**lemma, "cited": False} for lemma in build_on]
    # every part of every theorem already proved, in the kernel's spelling: a new theorem must add to these
    held = {**lemmas.parts(build_on), **shelf.known(library)}
    if library:
        run.library = {"name": library["library"], "entries": library["entries"], "theorems": library["theorems"],
                       "signed": library["generated"], "commit": library.get("commit")}
    log(f"{passage.reference}: {passage.verses:,} verses, {passage.words:,} words, {passage.letters:,} letters")
    if question:
        log(f"question: {question}")
    if build_on:
        log("building on: " + "; ".join(f"{lemma['label']} ({lemma['title']})" for lemma in build_on))

    if not passage.whole:
        log("too long to read whole; asking the model which passages to read closely and which words to look up")
        chosen = llm.ask("focus", prompts.FOCUS_SYSTEM, prompts.focus(passage, question, building), prompts.FOCUS,
                         model=settings.model, effort="medium")
        passages.focus(passage, chosen["passages"])
        passages.look_up(passage, chosen.get("terms") or [])
        log("reading " + ", ".join(passage.reading))

    # what the library already holds, for the model to steer clear of: all but the entries it is to build on
    shown = shelf.listing(_without(library, build_on), passage)
    read = (fetch_sources or traditional.load)(passage.reading, log) if settings.sources else []
    cited = traditional.listing(read)  # the sources as the model is shown them
    if settings.sources:
        run.sources = {"from": "Sefaria", "for": list(passage.reading),
                       "read": [{key: source[key] for key in ("id", "ref", "title", "kind", "on", "url", "licence",
                                                              "letters")} for source in read]}
    loaded: dict[str, str] = {}  # the resources the model has chosen to load, by name, with their text

    def load_resource(name: str, arguments: dict) -> str:
        """Answers the model's call for a resource, and keeps what it loaded for the later stages."""
        try:
            wanted = str(arguments.get("name", "")).strip().lower()
            text = kept.load(wanted)
        except ValueError as error:
            return str(error)
        if wanted not in loaded:
            loaded[wanted] = text
            log(f"  the model loaded the resource: {kept.title(wanted)}")
        return text

    shelf_tools = [kept.tool()] if kept.names() else []
    findings = ""
    if settings.explore > 0:
        log(f"exploring with the tools (up to {settings.explore} calls)")
        explored = llm.explore("explore", prompts.EXPLORER_SYSTEM,
                               prompts.explore(passage, settings.explore, question, shown, settings.style, building),
                               exploring_tools() + shelf_tools,
                               lambda name, arguments: (load_resource(name, arguments) if name == kept.TOOL
                                                        else use_tool(name, arguments, log)),
                               model=settings.model, effort=settings.effort, limit=settings.explore,
                               free=(kept.TOOL,))
        run.exploration = {"notes": explored["notes"],
                           "calls": [{"tool": call["tool"], "input": call["input"],
                                      "result": _shortened(call["result"], 1500)} for call in explored["calls"]]}
        findings = _findings(explored) if explored["calls"] or explored["notes"] else ""
        log(f"  {len(explored['calls'])} tool calls made")

    log(f"proposing {settings.candidates} theorems")
    proposed = llm.ask("propose", prompts.proposer_system(),
                       prompts.propose(passage, settings.candidates, question, settings.style, shown, findings, cited,
                                       "\n\n".join(loaded.values()), building),
                       prompts.CANDIDATES, model=settings.model, effort=settings.effort,
                       tools=shelf_tools or None, run_tool=load_resource)
    candidates = _candidates(proposed, round_number=0)

    for round_number in range(settings.rounds + 1):
        for candidate in candidates:
            candidate.problems = syntax_problems(candidate.goal)
            candidate.repeats = shelf.repeats(candidate.goal, held)
            if candidate.standing == "known":  # is the source it names really there, saying those words?
                candidate.citation, candidate.citation_problem = traditional.confirm(candidate.cites, candidate.quote, read)
                if not settings.sources:
                    candidate.citation_problem = "the sources were not consulted"
                elif not read:
                    candidate.citation_problem = "no sources could be read for this passage"
            if settings.sources:  # what the statement and the motivation name, for a new theorem as for a known one
                candidate.citations, candidate.dropped = _confirmed(candidate.cited, read)
                behind = candidate.citations + ([candidate.citation] if candidate.citation else [])
                candidate.unanchored = traditional.unanchored(f"{candidate.statement} {candidate.motivation}", behind)
        unconfirmed = sum(c.standing == "known" and not c.citation for c in candidates)
        loose = sum(bool(c.unanchored or c.dropped) for c in candidates)
        if settings.sources and unconfirmed:
            log(f"  sources: {unconfirmed} of the proposals name a source that was not confirmed")
        if settings.sources and loose:
            log(f"  sources: {loose} of the motivations name a source without a confirmed quotation")
        log(f"judging round {round_number + 1}" + _malformed_note(candidates))
        _apply(candidates, _judged(llm, passage, candidates, question, settings, log, building))
        run.history.append([asdict(c) for c in candidates])
        log("  best so far: " + "; ".join(f"{c.title} ({c.score})" for c in rank(candidates)[:2]))
        if round_number < settings.rounds:
            log("refining")
            improved = llm.ask("refine", prompts.proposer_system(),
                               prompts.refine(passage, candidates, settings.candidates, question, settings.style,
                                              shown, findings, cited, "\n\n".join(loaded.values()), building),
                               prompts.CANDIDATES,
                               model=settings.model, effort=settings.effort,
                               tools=shelf_tools or None, run_tool=load_resource)
            candidates = _candidates(improved, round_number + 1)

    run.candidates = rank(candidates)
    for candidate in run.candidates:
        if candidate.problems:
            candidate.status, candidate.outcome = "malformed", "; ".join(candidate.problems)
        elif candidate.repeats:
            candidate.status, candidate.outcome = "in library", f"already in the library as {candidate.repeats}"

    for candidate in [c for c in run.candidates if not c.problems and not c.repeats][: settings.attempts]:
        log(f"attempting to prove: {candidate.title}")
        theorem = prove(candidate.goal, held, build_on)
        if theorem.get("repeats"):  # everything the prover found is on the shelf already
            candidate.status, candidate.outcome = "in library", theorem["reason"]
            candidate.repeats = theorem["repeats"]
            log(f"  {theorem['reason']}")
            continue
        if theorem["proved"]:
            candidate.status, candidate.outcome = "proved", theorem["statement"]
            run.theorem, run.chosen = theorem, candidate.id
            log("  proved, and checked by the kernel")
            for lemma in run.building:
                lemma["cited"] = lemma["label"] in theorem["cites"]
            if theorem["cites"]:
                log(f"  the proof cites {', '.join(theorem['cites'])}")
            break
        candidate.status, candidate.outcome = "not proved", theorem["reason"]
        log(f"  not proved: {theorem['reason']}")

    if run.theorem:
        log("writing the exegesis")
        selected = next(c for c in run.candidates if c.id == run.chosen)
        used = [name for name in loaded if name in selected.resources]  # only what this theorem builds on
        run.resources = [{"name": name, "title": kept.title(name), "url": kept.page(name)} for name in used]
        run.exegesis = llm.ask("exegesis", prompts.EXEGESIS_SYSTEM,
                               prompts.exegesis(passage, selected, run.theorem, question, cited,
                                                "\n\n".join(loaded[name] for name in used), building),
                               prompts.EXEGESIS, model=settings.model, effort="medium")
        run.methods = traditional.methods(run.theorem["statement"])
        confirmed, dropped = _confirmed(run.exegesis.get("citations"), read)
        behind = confirmed + ([selected.citation] if selected.citation else [])
        run.exegesis = {**run.exegesis, "citations": confirmed, "dropped": dropped,
                        "unanchored": traditional.unanchored(run.exegesis["exegesis"], behind)}
        if settings.sources:
            log(f"  sources: {len(confirmed)} citations confirmed" + (f", {len(dropped)} dropped" if dropped else "")
                + (f"; named without a citation: {', '.join(run.exegesis['unanchored'])}" if run.exegesis["unanchored"] else ""))
    else:
        log("no theorem was proved")
    run.usage = {"stages": llm.usage.stages, "totals": llm.usage.totals()}
    return run

# -- the mechanical parts -------------------------------------------------------

def exploring_tools() -> list:
    """The tools the exploring model is offered: remez's exploring tools, the prover, and the kernel's evaluator.

    The notebook tools are left out (the run keeps its own record), and so is
    the tool that lists the whole claim language, which costs a call and tells
    the explorer nothing about the passage.
    """
    return [tool for tool in remez.agent.tool_definitions(session_tools=False) if tool["name"] != "kernel_vocabulary"]


def use_tool(name: str, arguments: dict, log: Callable[[str], None] = lambda message: None) -> dict:
    """Run one of remez's tools for the exploring model.  Whatever goes wrong comes back as ``{"error": ...}``.

    These are the exploring tools and the prover: they find things, and nothing
    they return is taken as proved.  A theorem built on a finding still has to
    get past the kernel like any other.
    """
    shown = ", ".join(f"{key}={value}" for key, value in arguments.items() if key != "note")
    log(f"  {name}({shown[:120]})")
    try:
        return remez.agent.handle(name, arguments, max_rows=30, max_chars=3000)
    except Exception as error:  # a tool given arguments it cannot use: the model is told, and can try again
        return {"error": f"{type(error).__name__}: {error}"}


def _shortened(result: Any, limit: int) -> str:
    text = json.dumps(result, ensure_ascii=False)
    return text if len(text) <= limit else text[:limit] + " … (shortened)"


def _findings(explored: dict) -> str:
    """What exploring turned up, for the proposer: the model's notes, then what the tools actually returned."""
    lines = ["Notes:", explored["notes"] or "(none written)", "", "Tool results:"]
    for call in explored["calls"]:
        asked = ", ".join(f"{key}={value}" for key, value in call["input"].items() if key != "note")
        lines.append(f"- {call['tool']}({asked}) → {_shortened(call['result'], 700)}")
    return "\n".join(lines)

def syntax_problems(goal: str) -> list[str]:
    """Why a goal cannot even be attempted, if it cannot.  Says nothing about whether it is true."""
    try:
        Solver(language.parse_goal(goal))
    except (language.ParseError, prover.Unsolvable) as error:
        return [str(error)]
    return []


def _without(library: dict | None, build_on: list) -> dict | None:
    """A library's manifest without the entries a study is to build on: those are shown apart, to be used."""
    named = {lemma["import"].rsplit("/", 1)[-1] for lemma in build_on if not lemma["local"]}
    if not library or not named:
        return library
    rest = [entry for entry in library["contents"] if entry["file"].rsplit("/", 1)[-1].removesuffix(".kab") not in named]
    return {**library, "contents": rest, "entries": library["entries"] - (len(library["contents"]) - len(rest))}


def prove(goal: str, held: dict | None = None, build_on: list | None = None) -> dict:
    """Hand a goal to the prover.  Whatever comes back as proved has been checked by the kernel.

    ``held`` is what is already proved: the parts of the theorems in a shared
    library (:func:`drash.shelf.known`) and of those the study builds on.  A
    result that is all there already is passed over for the next one the prover
    found; if every one is, nothing is proved and ``repeats`` says where.

    ``build_on`` is the theorems the study was asked to build on.  Where the
    result restates one of them, or a part of one, that part of the proof is
    replaced by a citation, and the kernel checks the whole with the earlier
    theorem imported.  If the kernel does not accept that, the proof stands as
    the prover wrote it.
    """
    try:
        search = remez.solve(goal, limit=5)
    except (language.ParseError, prover.Unsolvable, kernel.KernelError) as error:
        return {"proved": False, "reason": str(error)}
    if not search.found:
        if not Solver(language.parse_goal(goal)).roles:  # a complete claim: the kernel says why it fails
            return {"proved": False, "reason": "; ".join(search.notes)}
        looked = f" ({'; '.join(search.notes)})" if search.notes else ""
        return {"proved": False, "reason": f"the prover found nothing that makes the goal true{looked}"}
    fresh = [result for result in search.found if not shelf.repeats(result.statement, held or {})]
    if not fresh:
        where = shelf.repeats(search.found[0].statement, held or {})
        return {"proved": False, "repeats": where,
                "reason": f"what the prover found is already in the library as {where}"}
    found = fresh[0]
    # Read the result back as text and have the kernel check it once more, from scratch.
    proof, cited = found.proof, []
    certificate = remez.prove(found.statement, by=proof)
    if not certificate.proved:  # remez up to 0.6.3 writes "(P and Q) and R" without its brackets: flatten the proof to match
        proof = lemmas.flat(found.proof)
        certificate = remez.prove(found.statement, by=proof)
    if not certificate.proved:
        return {"proved": False, "reason": f"the kernel refused the prover's result: {certificate.reason}"}
    citing, wanted = lemmas.cite(found.statement, proof, build_on or [])
    if wanted:  # the same theorem, resting on the earlier ones: checked again, with them imported
        try:
            resting = lemmas.check(found.statement, citing, wanted)
        except (language.ParseError, kernel.KernelError, OSError):
            resting = None
        if resting is not None and resting.proved:
            proof, cited, certificate = citing, wanted, resting
    return {
        "proved": True,
        "goal": goal,
        "statement": found.statement,
        "proof": proof,
        "imports": [lemmas.import_line(lemma) for lemma in cited],
        "cites": [lemma["label"] for lemma in cited],
        "filled": found.filled,
        "solutions": search.total,
        "complete": search.complete,
        "notes": found.notes + search.notes,
        "readable": remez.readable(certificate),
        "certificate": certificate.to_json(),
    }


def rank(candidates: list) -> list:
    """Best first, by the judge's score.

    Three things outrank the score.  A goal that cannot be attempted goes to
    the bottom; above it, one that is already in the library; above that, one
    whose goal the judge found does not say what its plain statement says.
    """
    return sorted(candidates, key=lambda c: (bool(c.problems), bool(c.repeats), not c.faithful, -c.score))


def _candidates(reply: dict, round_number: int) -> list:
    prefix = "abcdefgh"[round_number] if round_number < 8 else f"r{round_number}_"
    made = []
    for number, item in enumerate(reply["candidates"], 1):
        fields = {key: str(item[key]).strip() for key in ("title", "goal", "statement", "motivation", "passage", "kind")}
        standing = "known" if str(item.get("standing", "new")).strip() == "known" else "new"
        source = str(item.get("source", "")).strip() if standing == "known" else ""
        cites, quote = ((str(item.get(key, "")).strip() for key in ("cites", "quote")) if standing == "known" else ("", ""))
        cited = [claimed for claimed in item.get("citations") or [] if isinstance(claimed, dict)]
        built_on = [str(name).strip().lower() for name in item.get("resources") or []]
        made.append(Candidate(id=f"{prefix}{number}", standing=standing, source=source, cites=cites, quote=quote,
                              cited=cited, resources=built_on, **fields))
    return made


def _confirmed(claimed: list | None, read: list) -> tuple[list, list]:
    """Check a list of citations against the sources read: (those that hold, those that do not, each with why)."""
    held, dropped = [], []
    for claim in claimed or []:
        citation, problem = traditional.confirm(claim.get("cites"), claim.get("quote"), read)
        if citation:
            held.append({**citation, "says": " ".join(str(claim.get("says", "")).split())})
        else:
            dropped.append({"cites": str(claim.get("cites", "")), "quote": str(claim.get("quote", "")), "problem": problem})
    return held, dropped


def _judged(llm: LLM, passage, candidates: list, question, settings: Settings, log, building: str = "") -> dict:
    """The judge's reply.  If it leaves proposals out, the whole set is judged once more.

    The whole set, not just the ones left out, because the scores are relative to each other.
    """
    def ask() -> dict:
        return llm.ask("judge", prompts.JUDGE_SYSTEM,
                       prompts.judge(passage, candidates, question, settings.style, building),
                       prompts.JUDGEMENTS, model=settings.judge_model, effort=settings.effort)

    def covered(reply: dict) -> int:
        judged = {judgement["id"].strip().strip("[]") for judgement in reply["judgements"]}
        return sum(candidate.id in judged for candidate in candidates)

    reply = ask()
    if covered(reply) < len(candidates):
        log(f"  the judge left out {len(candidates) - covered(reply)} of {len(candidates)} proposals; asking again")
        again = ask()
        if covered(again) > covered(reply):
            reply = again
    return reply


def _apply(candidates: list, reply: dict) -> None:
    by_id = {judgement["id"].strip().strip("[]"): judgement for judgement in reply["judgements"]}
    for candidate in candidates:
        judgement = by_id.get(candidate.id)
        if judgement is None:  # the judge skipped it: it cannot be ranked above anything that was judged
            candidate.score, candidate.critique = 0, "(not judged)"
            continue
        candidate.score = int(judgement["score"])
        candidate.faithful = bool(judgement.get("faithful", True))
        candidate.critique, candidate.suggestion = judgement["critique"].strip(), judgement["suggestion"].strip()


def _malformed_note(candidates: list) -> str:
    count = sum(bool(c.problems) for c in candidates)
    there = sum(bool(c.repeats) for c in candidates)
    notes = ([f"{count} of {len(candidates)} goals do not parse"] if count else []) \
        + ([f"{there} already in the library"] if there else [])
    return f" ({'; '.join(notes)})" if notes else ""
