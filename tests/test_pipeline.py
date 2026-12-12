"""The pipeline, exercised with a scripted stand-in for the model: no network, no cost."""
import json
import pathlib
import re

import remez
import pytest

from drash import cli, lemmas, passage, prompts, report, resources, shelf, sources
from drash.llm import Usage
from drash.pipeline import Settings, generate, prove, rank, syntax_problems


class Scripted:
    """Answers each stage from a script, and remembers what it was asked."""

    def __init__(self, loads=None, **script):
        self.script = {stage: list(replies) for stage, replies in script.items()}
        self.loads = dict(loads or {})  # for a stage, the resources the model calls for before it answers
        self.asked = []
        self.usage = Usage()

    def ask(self, stage, system, user, schema, *, model, effort, tools=None, run_tool=None):
        got = [run_tool(resources.TOOL, {"name": name}) for name in self.loads.get(stage, []) if tools]
        self.asked.append({"stage": stage, "system": system, "user": user, "schema": schema, "model": model,
                           "tools": tools, "got": got})
        return self.script[stage].pop(0)

    def explore(self, stage, system, user, tools, run_tool, *, model, effort, limit, free=()):
        """Makes the scripted tool calls (for real, up to the limit) and returns the scripted notes."""
        got = [run_tool(resources.TOOL, {"name": name}) for name in self.loads.get(stage, [])]  # free: not among the calls
        self.asked.append({"stage": stage, "system": system, "user": user, "tools": tools, "model": model, "limit": limit,
                           "free": free, "got": got})
        scripted = self.script[stage].pop(0) if self.script.get(stage) else {"calls": [], "notes": ""}
        calls = [{"tool": name, "input": arguments, "result": run_tool(name, arguments)}
                 for name, arguments in scripted["calls"][:limit]]
        return {"notes": scripted["notes"], "calls": calls}

    def stages(self):
        return [call["stage"] for call in self.asked]


def proposal(title, goal, kind="gematria", standing="new", source=""):
    return {"title": title, "goal": goal, "statement": f"{title} in plain words.", "motivation": f"Why {title} matters.",
            "passage": "Genesis 1:1", "kind": kind, "standing": standing, "source": source}


def judged(scores_by_id, unfaithful=()):
    return {"judgements": [{"id": cid, "score": s, "faithful": cid not in unfaithful,
                            "critique": f"critique of {cid}", "suggestion": f"suggestion for {cid}"}
                           for cid, s in scores_by_id.items()]}


REAL_LOAD = shelf.load
REAL_SOURCES = sources.load


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """The command line fetches the shared library and the sources; in tests there are none unless a test supplies them."""
    monkeypatch.setattr(shelf, "load", lambda *arguments, **options: None)
    monkeypatch.setattr(sources, "load", lambda *arguments, **options: [])


EXEGESIS = {"exegesis": "A short reflection.", "what_was_shown": "That two numbers are equal."}
TRUE = proposal("Heaven and earth", 'hechrachi(torah("Genesis 1:1")) = 2701')
FALSE = proposal("A false sum", "hechrachi(חסד) = 73")
BROKEN = proposal("A broken goal", "hechrachi(חסד = 72")
OPEN = proposal("Abraham's peers", 'mishkal(אברהם, ?x) and ?x != אברהם and occurs(?x, torah("Numbers 1"))', "mixed")


def run(candidates, scores, reference="Genesis 1:1-3", **settings):
    llm = Scripted(propose=[{"candidates": candidates}], judge=[judged(scores)], exegesis=[EXEGESIS])
    return generate(reference, llm, Settings(rounds=0, **settings)), llm


# -- the stages in order -------------------------------------------------------------

def test_the_best_theorem_is_proved_explained_and_reported():
    result, llm = run([FALSE, TRUE, BROKEN], {"a1": 2, "a2": 5, "a3": 4})
    assert llm.stages() == ["propose", "judge", "exegesis"]
    assert result.chosen == "a2" and result.theorem["statement"] == 'hechrachi(torah("Genesis 1:1")) = 2701'
    assert result.theorem["certificate"]["proved"] and result.theorem["proof"] == "decide"
    assert result.theorem["readable"].startswith("PROVED\n")  # told without an internal name
    assert "Both sides come to 2701, so the claim holds." in result.theorem["readable"]
    assert [(c.id, c.status) for c in result.candidates] == [("a2", "proved"), ("a1", "not tried"), ("a3", "malformed")]
    text = report.markdown(result)
    assert text.startswith("# The theorem: Heaven and earth\n")  # no header: straight into the theorem
    for expected in ["*Why it was proposed.* Why Heaven and earth matters.",
                     "theorem : hechrachi(torah(\"Genesis 1:1\")) = 2701", "Checked by the proof kernel",
                     "## Exegesis\n\nA short reflection.",
                     "**What was proved:** That two numbers are equal.", "## Record\n\n- Passage: Genesis 1:1-3\n- Run:",
                     "- Tokens:"]:
        assert expected in text, expected
    # the report is for a reader: how the theorem was chosen stays in run.json
    for absent in ["an exegesis by proof", "The segment is", "played no part", "How the theorem was chosen", "Written by an AI model", "A broken goal", "critique of", "| Score |",
                   "and no more", "The more ways there are"]:
        assert absent not in text, absent


def test_a_theorem_that_fails_gives_way_to_the_next_best():
    result, llm = run([FALSE, TRUE], {"a1": 5, "a2": 3})
    assert [(c.id, c.status) for c in result.candidates] == [("a1", "not proved"), ("a2", "proved")]
    assert "the left side is 72, the right side is 73" in result.candidates[0].outcome
    assert "A false sum" not in report.markdown(result)  # the failed attempt is in the record, not the report


def test_a_goal_that_does_not_parse_is_never_attempted_whatever_its_score():
    result, _ = run([BROKEN, TRUE], {"a1": 5, "a2": 1})
    assert [c.id for c in result.candidates] == ["a2", "a1"] and result.chosen == "a2"
    assert result.candidates[1].status == "malformed" and "expected" in result.candidates[1].outcome


def test_when_nothing_is_proved_nothing_is_claimed():
    llm = Scripted(propose=[{"candidates": [FALSE, BROKEN]}], judge=[judged({"a1": 4, "a2": 4})])
    result = generate("Genesis 1:1", llm, Settings(rounds=0))
    assert result.theorem is None and result.exegesis is None and llm.stages() == ["propose", "judge"]
    text = report.markdown(result)
    assert text.startswith("# No theorem was proved\n") and "Nothing is claimed about this passage" in text
    assert "## What was tried" in text and "- **A false sum.**" in text and "the left side is 72" in text
    assert "- **A broken goal.**" in text and "goal did not parse" in text
    assert report.theorem_file(result) is None


def test_only_so_many_theorems_are_attempted():
    result, _ = run([FALSE, FALSE, TRUE], {"a1": 5, "a2": 4, "a3": 3}, attempts=2)
    assert result.theorem is None and [c.status for c in result.candidates] == ["not proved", "not proved", "not tried"]


def test_holes_are_filled_by_the_prover_and_reported():
    result, llm = run([OPEN], {"a1": 4})
    theorem = result.theorem
    assert theorem["filled"]["?x"] == "במדבר" and theorem["solutions"] >= 1
    assert "mishkal(אברהם, במדבר)" in theorem["statement"]
    assert "the prover filled: `?x` = במדבר" in report.markdown(result)
    assert "The more ways there are" not in report.markdown(result)  # the count is reported without comment
    asked = llm.asked[-1]["user"]
    assert "The prover filled in: ?x = במדבר" in asked and "The proof in plain words:" in asked


# -- refinement ------------------------------------------------------------------------

def test_refinement_feeds_the_judges_comments_back_to_the_proposer():
    llm = Scripted(propose=[{"candidates": [FALSE, BROKEN]}], judge=[judged({"a1": 2, "a2": 3}), judged({"b1": 5, "b2": 2})],
                   refine=[{"candidates": [TRUE, FALSE]}], exegesis=[EXEGESIS])
    result = generate("Genesis 1:1-3", llm, Settings(rounds=1))
    assert llm.stages() == ["propose", "judge", "refine", "judge", "exegesis"]
    refine = next(call for call in llm.asked if call["stage"] == "refine")
    assert "critique of a1" in refine["user"] and "suggestion for a2" in refine["user"]
    assert "NOTE FROM THE PARSER" in refine["user"] and "score: 2 out of 10" in refine["user"]
    assert [len(round_) for round_ in result.history] == [2, 2] and result.history[0][0]["id"] == "a1"
    assert result.chosen == "b1" and result.candidates[0].score == 5


def test_the_judge_sees_parser_notes_but_no_verdicts():
    _, llm = run([FALSE, BROKEN, TRUE], {"a1": 3, "a2": 3, "a3": 3})
    judge = next(call for call in llm.asked if call["stage"] == "judge")
    assert "NOTE FROM THE PARSER" in judge["user"]  # that a goal is malformed is fair to tell
    assert "the left side is 72" not in judge["user"]  # whether a goal is true is not
    assert "You are not asked whether the theorem is true" in judge["system"]
    assert "not a Torah scholar" in judge["system"] and "not a Torah scholar" in prompts.proposer_system()
    assert "not a Torah scholar" in prompts.EXEGESIS_SYSTEM
    assert "Do not add caveats" in prompts.EXEGESIS_SYSTEM and "modest" not in prompts.EXEGESIS_SYSTEM


def test_one_score_orders_the_proposals_and_unjudged_ones_rank_last():
    partial = {"judgements": [{"id": "a2", "score": 6, "faithful": True, "critique": "c", "suggestion": "s"},
                              {"id": "a3", "score": 9, "faithful": True, "critique": "c", "suggestion": "s"}]}
    fewer = {"judgements": partial["judgements"][:1]}
    # the judge leaves one out, is asked again, and does no better: the fuller reply is the one used
    llm = Scripted(propose=[{"candidates": [TRUE, TRUE, TRUE]}], exegesis=[EXEGESIS], judge=[partial, fewer])
    said = []
    result = generate("Genesis 1:1", llm, Settings(rounds=0), log=said.append)
    assert llm.stages().count("judge") == 2 and "  the judge left out 1 of 3 proposals; asking again" in said
    assert [(c.id, c.score) for c in result.candidates] == [("a3", 9), ("a2", 6), ("a1", 0)]
    assert result.candidates[2].critique == "(not judged)" and result.chosen == "a3"
    # asked again, the judge covers them all: that reply replaces the first
    llm = Scripted(propose=[{"candidates": [TRUE, TRUE, TRUE]}], exegesis=[EXEGESIS],
                   judge=[fewer, judged({"a1": 8, "a2": 5, "a3": 3})])
    result = generate("Genesis 1:1", llm, Settings(rounds=0))
    assert [(c.id, c.score) for c in result.candidates] == [("a1", 8), ("a2", 5), ("a3", 3)]
    # a complete reply is not asked for twice
    llm = Scripted(propose=[{"candidates": [TRUE]}], exegesis=[EXEGESIS], judge=[judged({"a1": 8})])
    generate("Genesis 1:1", llm, Settings(rounds=0))
    assert llm.stages().count("judge") == 1
    schema = prompts.JUDGEMENT["properties"]
    assert prompts.JUDGEMENT["required"] == ["id", "score", "faithful", "critique", "suggestion"]
    assert schema["score"]["enum"] == list(range(1, 11)) and schema["faithful"]["type"] == "boolean"
    assert "Give each proposal one score from 1 to 10" in prompts.JUDGE_SYSTEM
    assert "the same score unless you truly cannot separate them" in prompts.JUDGE_SYSTEM


def test_a_long_segment_is_outlined_and_the_model_chooses_what_to_read():
    focus = {"passages": [{"ref": "Genesis 17:1-8", "reason": "a name is changed"},
                          {"ref": "Psalms 23", "reason": "not in the Torah"},
                          {"ref": "Genesis 1-11", "reason": "far too long"}]}
    llm = Scripted(focus=[focus], propose=[{"candidates": [TRUE]}], judge=[judged({"a1": 4})], exegesis=[EXEGESIS])
    result = generate("Genesis", llm, Settings(rounds=0))
    assert llm.stages()[0] == "focus" and "Genesis 17  (27 verses)" in llm.asked[0]["user"]
    assert result.passage.reading == ["Genesis 17:1-8"]
    notes = " | ".join(result.passage.notes)
    assert "read Genesis 17:1-8: a name is changed" in notes and "could not be found" in notes and "was not read" in notes
    propose = llm.asked[1]["user"]
    assert "too long to read whole" in propose and "Genesis 17:5" in propose and "אברהם" in propose
    text = report.markdown(result)
    assert text.startswith("# The theorem: ") and "read these passages" not in text and "verses long" not in text
    assert "a name is changed" not in text and "could not be found" not in text  # what was read stays in run.json
    assert result.to_json()["passage"]["reading"] == ["Genesis 17:1-8"]


def test_a_short_passage_is_read_whole_with_its_values():
    text = passage.load("Genesis 1:1-3")
    assert text.whole and text.letters == 103
    assert "values: 913 203 86 401 395 407 296   (verse total 2701, 28 letters)" in text.sheet
    assert not passage.load("Exodus").whole and len(passage.load("Torah").outline.splitlines()) == 187
    with pytest.raises(ValueError):
        passage.load("Psalms 1")


# -- the pieces --------------------------------------------------------------------------

def test_syntax_check_says_nothing_about_truth():
    assert syntax_problems("hechrachi(חסד) = 73") == []  # false, but well formed
    assert syntax_problems("hechrachi(?x) = 248") == []
    assert syntax_problems("hechrachi(חסד = 72") and syntax_problems("?f(אב) = ?f")


def test_only_the_kernel_decides_what_is_proved():
    assert prove("hechrachi(חסד) = 72")["certificate"]["proved"]
    assert prove("hechrachi(חסד) = 73") == {"proved": False, "reason": "false: hechrachi(חסד) = 73 is false: "
                                                                        "the left side is 72, the right side is 73"}
    assert not prove("substitute(אב, rows=?r) = בא")["proved"] and not prove("nonsense(")["proved"]
    nothing = prove("permutation(בריתי, ?x) and ?x != בריתי")  # an open search that comes back empty
    assert not nothing["proved"] and nothing["reason"].startswith("the prover found nothing that makes the goal true (")


def test_schemas_are_strict():
    def strict(schema):
        if schema.get("type") == "object":
            assert schema["additionalProperties"] is False and schema["required"] == list(schema["properties"])
            for child in schema["properties"].values():
                strict(child)
        if schema.get("type") == "array":
            strict(schema["items"])
    for schema in (prompts.CANDIDATES, prompts.JUDGEMENTS, prompts.EXEGESIS, prompts.FOCUS):
        strict(schema)
        json.dumps(schema)


def test_system_prompts_are_fixed_so_they_can_be_cached():
    assert prompts.proposer_system() == prompts.proposer_system() and "hechrachi(text" in prompts.proposer_system()
    _, llm = run([TRUE], {"a1": 3})
    assert llm.asked[0]["system"] == prompts.proposer_system() and "Study sheet" not in llm.asked[0]["system"]
    assert "Study sheet" in llm.asked[0]["user"]  # what varies is in the user message
    assert "(written" not in prompts.language_guide() and "→ written" not in prompts.language_guide()


# -- files and the command line ------------------------------------------------------------

def test_a_run_is_saved_and_its_theorem_checks_on_its_own(tmp_path):
    result, _ = run([OPEN], {"a1": 4})
    folder = report.save(result, tmp_path)
    assert sorted(p.name for p in folder.iterdir()) == ["report.md", "run.json", "theorem.kab"]
    (certificate,) = remez.check_file(folder / "theorem.kab")  # the kernel alone, no model and no prover
    # labelled the way the shared library labels entries, so that `remez submit` needs nothing more
    assert (folder / "theorem.kab").read_text().startswith("-- Title: Abraham's peers\n-- Passage: Genesis 1:1-3\n")
    assert remez.library.header((folder / "theorem.kab").read_text()) == {"title": "Abraham's peers",
                                                                           "passage": "Genesis 1:1-3"}
    assert certificate.proved and certificate.name == "abraham_s_peers"
    saved = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    assert saved["chosen"] == "a1" and saved["candidates"][0]["score"] == 4
    assert saved["text"]["edition"].startswith("UXLC") and saved["settings"]["rounds"] == 0


def test_command_line(tmp_path, monkeypatch, capsys):
    script = dict(propose=[{"candidates": [TRUE]}], judge=[judged({"a1": 4})], exegesis=[EXEGESIS])
    monkeypatch.setattr(cli, "Claude", lambda: Scripted(**script))
    assert cli.main(["Genesis 1:1", "--rounds", "0", "--out", str(tmp_path)]) == 0
    out = capsys.readouterr()
    assert out.out.startswith("# The theorem: Heaven and earth") and "attempting to prove: Heaven and earth" in out.err
    assert len(list(tmp_path.iterdir())) == 1
    monkeypatch.setattr(cli, "Claude", lambda: Scripted(propose=[{"candidates": [FALSE]}], judge=[judged({"a1": 4})]))
    assert cli.main(["Genesis 1:1", "--rounds", "0", "--out", str(tmp_path), "--quiet"]) == 2  # nothing proved
    assert cli.main(["Psalms 1", "--out", str(tmp_path)]) == 1  # not in the Torah
    assert "unknown book" in capsys.readouterr().err
    assert rank([]) == []


# -- starting from a question ------------------------------------------------------------------

QUESTION = "Why is Jacob renamed Israel?"


def test_a_question_about_a_short_passage_runs_through_every_stage(tmp_path):
    llm = Scripted(propose=[{"candidates": [TRUE]}], judge=[judged({"a1": 2}), judged({"b1": 4})],
                   refine=[{"candidates": [TRUE]}], exegesis=[EXEGESIS])
    result = generate("Genesis 32:25-33", llm, Settings(rounds=1), question="  Why is Jacob\n renamed Israel? ")
    assert result.question == QUESTION and llm.stages() == ["propose", "judge", "refine", "judge", "exegesis"]
    for call in llm.asked:  # every stage is told what is being asked
        assert call["user"].startswith(f"The question this study starts from: {QUESTION}"), call["stage"]
    assert "Propose 6 theorems that bear on the question." in llm.asked[0]["user"]
    assert "Genesis 32:29" in llm.asked[0]["user"]  # the passage is still read whole, with its values
    text = report.markdown(result)
    assert text.startswith("# The theorem: ")  # the question is in the record, not a header
    assert f"## Record\n\n- Passage: Genesis 32:25-33\n- Question: {QUESTION}\n- Run:" in text
    folder = report.save(result, tmp_path)
    assert "-q-why-is-jacob-renamed-israel" in folder.name
    assert json.loads((folder / "run.json").read_text(encoding="utf-8"))["question"] == QUESTION


def test_a_question_alone_is_studied_across_the_whole_torah():
    focus = {"passages": [{"ref": "Genesis 32:25-33", "reason": "the wrestling and the new name"}],
             "terms": ["ישראל", "יעקב", "two words", "אל מלך"]}
    llm = Scripted(focus=[focus], propose=[{"candidates": [TRUE]}], judge=[judged({"a1": 4})], exegesis=[EXEGESIS])
    result = generate("Torah", llm, Settings(rounds=0), question=QUESTION)
    asked_focus, asked_propose = llm.asked[0]["user"], llm.asked[1]["user"]
    assert asked_focus.startswith(f"The question this study starts from: {QUESTION}") and "Genesis 32  (33 verses)" in asked_focus
    assert "Words looked up across Torah:" in asked_propose
    assert "ישראל (value 541): the word itself 547 times" in asked_propose and "first in: Genesis 32:29" in asked_propose
    assert "יעקב (value 182): the word itself 160 times" in asked_propose and "ליעקב ×25" in asked_propose
    assert result.passage.reading == ["Genesis 32:25-33"]
    notes = " | ".join(result.passage.notes)
    assert "looked up ישראל" in notes and "could not look up 'two words'" in notes and "could not look up 'אל מלך'" in notes
    assert f"- Passage: the whole Torah\n- Question: {QUESTION}\n" in report.markdown(result)
    assert "If there is a question, choose the" in llm.asked[0]["system"]


def test_without_a_question_nothing_mentions_one():
    result, llm = run([TRUE], {"a1": 3})
    assert result.question is None and all("question this study" not in call["user"] for call in llm.asked)
    assert "- Question:" not in report.markdown(result)
    blank, _ = run([TRUE], {"a1": 3})
    assert generate("Genesis 1:1", Scripted(propose=[{"candidates": [TRUE]}], judge=[judged({"a1": 3})],
                                            exegesis=[EXEGESIS]), Settings(rounds=0), question="   ").question is None


def test_words_are_looked_up_with_their_prefixed_forms():
    text = passage.load("Genesis")
    passage.look_up(text, ["ברית", "זזזז"])
    assert "ברית (value 612): the word itself" in text.lookup and "בריתי ×" in text.lookup
    assert "זזזז (value 28): does not occur in Genesis" in text.lookup


def test_command_line_takes_a_question(tmp_path, monkeypatch, capsys):
    focus = {"passages": [{"ref": "Genesis 32:25-33", "reason": "the renaming"}], "terms": []}
    script = dict(focus=[focus], propose=[{"candidates": [TRUE]}], judge=[judged({"a1": 4})], exegesis=[EXEGESIS])
    monkeypatch.setattr(cli, "Claude", lambda: Scripted(**script))
    assert cli.main(["--question", QUESTION, "--rounds", "0", "--out", str(tmp_path)]) == 0  # no segment: the whole Torah
    out = capsys.readouterr()
    assert out.out.startswith("# The theorem: ") and f"- Question: {QUESTION}" in out.out and "Torah: 5,853 verses" in out.err and f"question: {QUESTION}" in out.err
    script = dict(propose=[{"candidates": [TRUE]}], judge=[judged({"a1": 4})], exegesis=[EXEGESIS])
    monkeypatch.setattr(cli, "Claude", lambda: Scripted(**script))
    assert cli.main(["Genesis 32:25-33", "-q", QUESTION, "--rounds", "0", "--out", str(tmp_path), "--quiet"]) == 0
    with pytest.raises(SystemExit):
        cli.main([])  # neither a segment nor a question
    assert cli.main(["Why is Jacob renamed Israel?", "--out", str(tmp_path)]) == 1
    assert 'to ask a question instead, use: drash --question "Why is Jacob renamed Israel?"' in capsys.readouterr().err


# -- known and new --------------------------------------------------------------------------

KNOWN = proposal("A known reading", 'hechrachi(torah("Genesis 1:1")) = 2701', standing="known", source="a midrash, Bereshit Rabbah")
FRESH = proposal("A fresh find", "mishkal(פניו, עולם)", "mixed")


def styled(style, scores=None):
    llm = Scripted(propose=[{"candidates": [KNOWN, FRESH]}], judge=[judged(scores or {"a1": 7, "a2": 5})],
                   exegesis=[EXEGESIS])
    return generate("Genesis 17:1-8", llm, Settings(rounds=0, style=style)), llm


def test_every_stage_is_told_what_is_wanted_and_what_is_claimed():
    _, llm = styled("new", {"a1": 3, "a2": 8})  # under this emphasis the judge puts the fresh one first
    propose, judge, exegesis = (next(c for c in llm.asked if c["stage"] == stage) for stage in ("propose", "judge", "exegesis"))
    assert "New findings are wanted here" in propose["user"] and "Favour goals with holes" in propose["user"]
    assert "said to be: a known teaching (a midrash, Bereshit Rabbah)" in judge["user"] and "said to be: new" in judge["user"]
    assert "Judge that for yourself" in judge["system"] and "Novelty is not merit on its own" in judge["user"]
    assert "do not invent a source" in propose["system"]
    assert "It is a new connection" in exegesis["user"] and "do not attribute it to the tradition" in exegesis["user"]
    _, llm = styled("known")
    assert "test teachings already in the tradition" in llm.asked[0]["user"]
    # with no source confirmed, the writer of the exegesis is told not to attribute it to anyone
    assert "It was proposed as a known teaching, but no source for that was confirmed" in llm.asked[-1]["user"]
    assert "No sources are given: name none." in llm.asked[-1]["user"]


def test_the_report_says_whether_the_theorem_is_known_or_new():
    known = report.markdown(styled("known")[0])
    assert ("*Known or new.* Said to be a known teaching, but not confirmed. The model names a midrash, Bereshit "
            "Rabbah. No source for it was found among those read") in known
    assert "- Style: known, teachings already in the tradition" in known
    llm = Scripted(propose=[{"candidates": [FRESH]}], judge=[judged({"a1": 7})], exegesis=[EXEGESIS])
    new = report.markdown(generate("Genesis 17:1-8", llm, Settings(rounds=0, style="new")))
    assert "*Known or new.* No earlier source known for this specific proposition." in new
    assert "- Style: new, findings not in the tradition" in new
    assert "- Style: default, no particular emphasis" in report.markdown(styled("default")[0])


def test_a_source_is_kept_only_for_a_known_teaching(tmp_path, monkeypatch):
    muddled = proposal("Muddled", "hechrachi(חסד) = 72", standing="new", source="some book")
    llm = Scripted(propose=[{"candidates": [muddled]}], judge=[judged({"a1": 3})], exegesis=[EXEGESIS])
    result = generate("Genesis 1:1", llm, Settings(rounds=0))
    assert (result.candidates[0].standing, result.candidates[0].source) == ("new", "")
    script = dict(propose=[{"candidates": [FRESH]}], judge=[judged({"a1": 4})], exegesis=[EXEGESIS])
    monkeypatch.setattr(cli, "Claude", lambda: Scripted(**script))
    assert cli.main(["Genesis 17:1-8", "--style", "new", "--rounds", "0", "--out", str(tmp_path), "--quiet"]) == 0
    saved = json.loads(next(tmp_path.glob("*/run.json")).read_text(encoding="utf-8"))
    assert saved["settings"]["style"] == "new" and saved["candidates"][0]["score"] == 4


# -- a segulah ---------------------------------------------------------------------------------------

def test_no_segulah_unless_asked_for():
    result, _ = run([TRUE], {"a1": 3})
    assert result.segulah is None and "Segulah" not in report.markdown(result)


def test_a_segulah_opens_the_work_and_closes_the_report():
    from drash import segulah
    said = []
    llm = Scripted(propose=[{"candidates": [TRUE]}], judge=[judged({"a1": 4})], exegesis=[EXEGESIS])
    result = generate("Genesis 1:1", llm, Settings(rounds=0, segulah=True), log=said.append)
    chosen = next(s for s in segulah.SEGULOT if s.key == result.segulah["key"])
    assert said[0] == f"segulah ({chosen.source}): {chosen.text}"  # recited before anything else is done
    assert all(chosen.text not in call["user"] + call["system"] for call in llm.asked)  # the model is not shown it
    text = report.markdown(result)
    assert text.startswith("# The theorem: ")  # the report still opens on the theorem
    closing = text[text.index("## Segulah"):text.index("## Record")]
    assert text.index("## Exegesis") < text.index("## Segulah")
    for expected in [f"> {chosen.text}", f"> *{chosen.english}*", f"> {chosen.source}",
                     f"Recited before the work began. {chosen.purpose}"]:
        assert expected in closing, expected
    assert result.to_json()["segulah"]["hebrew"] == chosen.text and result.to_json()["settings"]["segulah"] is True
    # a run that proves nothing still carries the one it was opened with
    nothing = generate("Genesis 1:1", Scripted(propose=[{"candidates": [FALSE]}], judge=[judged({"a1": 4})]),
                       Settings(rounds=0, segulah=True))
    assert nothing.theorem is None and "## Segulah" in report.markdown(nothing)


def test_the_segulot():
    import random

    from drash import segulah
    assert len(segulah.SEGULOT) == 8 and len({s.key for s in segulah.SEGULOT}) == 8
    assert {segulah.choose(random.Random(seed)).key for seed in range(200)} == {s.key for s in segulah.SEGULOT}
    by_key = {s.key: s for s in segulah.SEGULOT}
    # the verses of the Torah are read from the text, with the Name written as is customary
    blessing = by_key["priestly_blessing"].text
    assert blessing == "יברכך ה׳ וישמרך · יאר ה׳ פניו אליך ויחנך · ישא ה׳ פניו אליך וישם לך שלום"
    assert by_key["redeeming_angel"].text.startswith("המלאך הגאל אתי מכל רע יברך את הנערים")
    for s in segulah.SEGULOT:
        assert s.text and s.english and s.source and s.purpose and "יהוה" not in s.text
        assert s.to_json()["hebrew"] == s.text
    # what is said of Ana BeKoach is itself checked: its initials are the first six letters of the Name of 42
    assert remez.prove('initials("אנא בכח גדלת ימינך תתיר צרורה") = אבגיתץ').proved


def test_segulah_on_the_command_line(tmp_path, monkeypatch, capsys):
    script = dict(propose=[{"candidates": [TRUE]}], judge=[judged({"a1": 4})], exegesis=[EXEGESIS])
    monkeypatch.setattr(cli, "Claude", lambda: Scripted(**script))
    assert cli.main(["Genesis 1:1", "--rounds", "0", "--segulah", "--out", str(tmp_path)]) == 0
    out = capsys.readouterr()
    assert out.err.startswith("segulah (") and "## Segulah" in out.out
    assert "## Segulah" in next(tmp_path.iterdir()).joinpath("report.md").read_text()


# -- the shared library: not repeating what is already proved --------------------------------------------------

def a_shelf(*theorems):
    """A library manifest holding these (title, statement) pairs, shaped as remez writes it."""
    contents = [{"number": n, "id": f"{n:04d}", "file": f"theorems/{n:04d}-x.kab", "title": title, "passage": "Genesis 1:1",
                 "exegesis": None, "imports": [], "theorems": [{"name": "t", "statement": statement}]}
                for n, (title, statement) in enumerate(theorems, 1)]
    return {"library": "masorah", "entries": len(contents), "theorems": len(contents), "commit": "abc",
            "generated": "2026-12-10T21:06:49Z", "contents": contents}


def test_what_counts_as_a_repeat():
    held = shelf.known(a_shelf(("Heaven and earth", 'hechrachi(torah("Genesis 1:1")) = 2701'),
                               ("Israel", 'permutation(ישראל, "לי ראש") and permutation(ישראל, "שיר אל")')))
    assert shelf.repeats('hechrachi( torah("Genesis 1:1") )=2701', held) == "0001 (Heaven and earth)"  # spelling aside
    assert shelf.repeats('permutation(ישראל, "שיר אל")', held) == "0002 (Israel)"  # one part of an entry
    assert shelf.repeats('permutation(ישראל, "שיר אל") and hechrachi(torah("Genesis 1:1")) = 2701', held) == \
        "0002 (Israel), 0001 (Heaven and earth)"  # nothing in it is new
    assert shelf.repeats('permutation(ישראל, "שיר אל") and hechrachi(חסד) = 72', held) == ""  # part of it is new
    assert shelf.repeats("hechrachi(חסד) = 72", held) == "" and shelf.repeats("hechrachi(חסד = 72", held) == ""
    assert shelf.repeats('hechrachi(?x) = 2701', held) == ""  # a goal with a blank is not yet a claim
    assert shelf.repeats("1 = 1", {}) == "" and shelf.known(None) == {}


def test_the_model_is_told_what_the_library_holds_and_a_repeat_is_never_attempted():
    held = a_shelf(("Heaven and earth", 'hechrachi(torah("Genesis 1:1")) = 2701'), ("Mercy", "hechrachi(חסד) = 72"))
    said = []
    again = proposal("Mercy, differently titled", "hechrachi( חסד ) = 72")
    llm = Scripted(propose=[{"candidates": [TRUE, again, OPEN]}], judge=[judged({"a1": 5, "a2": 4, "a3": 2})],
                   exegesis=[EXEGESIS])
    result = generate("Genesis 1:1-3", llm, Settings(rounds=0), log=said.append, library=held)
    propose = llm.asked[0]["user"]
    assert "Already proved, and kept in the shared library of this study. Do not propose any of these again" in propose
    assert '- 0001 Heaven and earth [Genesis 1:1]: hechrachi(torah("Genesis 1:1")) = 2701' in propose
    judge = llm.asked[1]["user"]
    assert judge.count("NOTE FROM THE LIBRARY: this goal is already proved and kept, as entry") == 2
    assert "as entry 0001 (Heaven and earth)" in judge and "as entry 0002 (Mercy)" in judge
    assert "judging round 1 (2 already in the library)" in said
    # the two best-scored proposals repeat the library, so the third is the one proved
    assert [(c.id, c.status) for c in result.candidates] == [("a3", "proved"), ("a1", "in library"), ("a2", "in library")]
    assert result.chosen == "a3" and "attempting to prove: Heaven and earth" not in said
    assert result.candidates[1].outcome == "already in the library as 0001 (Heaven and earth)"
    assert result.library == {"name": "masorah", "entries": 2, "theorems": 2, "signed": "2026-12-10T21:06:49Z",
                              "commit": "abc"}
    assert "- Library: [masorah](https://masorah.dev)\n" in report.markdown(result)


def test_a_blank_is_not_filled_with_something_the_library_already_holds():
    many = proposal("Abraham's value", 'hechrachi(?x) = 248 and occurs(?x, torah("Torah"))', "gematria")
    first, _ = run([many], {"a1": 4})  # with no library, the prover's first find is reported
    found = first.theorem["statement"]
    assert first.theorem["solutions"] > 1
    result = generate("Genesis 1:1-3", Scripted(propose=[{"candidates": [many]}], judge=[judged({"a1": 4})],
                                                exegesis=[EXEGESIS]),
                      Settings(rounds=0), library=a_shelf(("Abraham's peer", found)))
    assert result.theorem and result.theorem["statement"] != found  # the next find, which the library does not hold
    assert result.theorem["certificate"]["proved"]

    everything = shelf.known(a_shelf(*[("One of them", s.statement) for s in remez.solve(OPEN["goal"], limit=5).found]))
    outcome = prove(OPEN["goal"], everything)
    assert not outcome["proved"] and outcome["repeats"].startswith("0001 (One of them)")
    assert outcome["reason"].startswith("what the prover found is already in the library as 0001")


def test_a_run_whose_only_proposal_is_in_the_library_claims_nothing():
    said = []
    llm = Scripted(propose=[{"candidates": [TRUE]}], judge=[judged({"a1": 5})])
    result = generate("Genesis 1:1-3", llm, Settings(rounds=0), log=said.append,
                      library=a_shelf(("Heaven and earth", 'hechrachi(torah("Genesis 1:1")) = 2701')))
    assert result.theorem is None and llm.stages() == ["propose", "judge"] and "no theorem was proved" in said
    text = report.markdown(result)
    assert "- **Heaven and earth.**" in text and "not new: already in the library as 0001 (Heaven and earth)" in text


def test_the_refiner_is_told_too():
    held = a_shelf(("Heaven and earth", 'hechrachi(torah("Genesis 1:1")) = 2701'))
    llm = Scripted(propose=[{"candidates": [TRUE]}], refine=[{"candidates": [OPEN]}],
                   judge=[judged({"a1": 5}), judged({"b1": 3})], exegesis=[EXEGESIS])
    result = generate("Genesis 1:1-3", llm, Settings(rounds=1), library=held)
    refine = next(call["user"] for call in llm.asked if "Your earlier proposals" in call["user"])
    assert "NOTE FROM THE LIBRARY" in refine and "Already proved, and kept in the shared library" in refine
    assert "Replace one the library already holds with something it does not." in refine
    assert result.chosen == "b1"


def test_without_a_library_nothing_mentions_one():
    result, llm = run([TRUE], {"a1": 3})
    assert result.library is None and "- Library:" not in report.markdown(result)
    assert all("shared library" not in call["user"] for call in llm.asked)


def test_the_command_line_consults_the_library(tmp_path, monkeypatch, capsys):
    asked_for = []
    held = a_shelf(("Heaven and earth", 'hechrachi(torah("Genesis 1:1")) = 2701'))
    monkeypatch.setattr(shelf, "load", lambda name, log: asked_for.append(name) or held)
    script = dict(propose=[{"candidates": [TRUE]}], judge=[judged({"a1": 4})], exegesis=[EXEGESIS])
    monkeypatch.setattr(cli, "Claude", lambda: Scripted(**script))
    assert cli.main(["Genesis 1:1", "--rounds", "0", "--out", str(tmp_path / "a")]) == 2  # it was there already
    assert asked_for == ["masorah"] and "not new: already in the library as 0001" in capsys.readouterr().out
    monkeypatch.setattr(cli, "Claude", lambda: Scripted(**script))
    assert cli.main(["Genesis 1:1", "--rounds", "0", "--no-library", "--out", str(tmp_path / "b")]) == 0
    assert asked_for == ["masorah"]  # not consulted the second time


def test_reading_the_library_never_stops_a_run(tmp_path, monkeypatch):
    real = REAL_LOAD  # the real thing, not the stand-in the other tests use
    monkeypatch.setenv("REMEZ_HOME", str(tmp_path))
    said = []
    assert real("no_such_library", said.append) is None and "carrying on without one" in said[-1]
    monkeypatch.setattr(remez.library, "sync", lambda chosen: (_ for _ in ()).throw(remez.library.LibraryError("offline")))
    assert real("masorah", said.append) is None  # cannot be fetched, and there is no copy here
    assert said[-1] == "library: masorah could not be read (offline); carrying on without it, so repeats are not checked"


# -- the judge's one yes-or-no ----------------------------------------------------------------------------------------

def test_a_goal_that_does_not_say_what_its_statement_says_is_ranked_below_those_that_do():
    llm = Scripted(propose=[{"candidates": [TRUE, OPEN]}], refine=[{"candidates": [OPEN]}],
                   judge=[judged({"a1": 9, "a2": 3}, unfaithful={"a1"}), judged({"b1": 6})], exegesis=[EXEGESIS])
    result = generate("Genesis 1:1-3", llm, Settings(rounds=1))
    first_round = result.history[0]
    assert [(c["id"], c["faithful"], c["score"]) for c in first_round] == [("a1", False, 9), ("a2", True, 3)]
    refine = next(call["user"] for call in llm.asked if "Your earlier proposals" in call["user"])
    assert refine.count("NOTE FROM THE JUDGE: the goal does not say what the plain statement says.") == 1
    assert "one the judge says does not match its statement" in refine
    # the faithful one comes first whatever the scores; the other can still be tried if that fails
    llm = Scripted(propose=[{"candidates": [TRUE, OPEN]}], judge=[judged({"a1": 9, "a2": 3}, unfaithful={"a1"})],
                   exegesis=[EXEGESIS])
    result = generate("Genesis 1:1-3", llm, Settings(rounds=0))
    assert [c.id for c in result.candidates] == ["a2", "a1"] and result.chosen == "a2"
    assert "- faithful:" in prompts.JUDGE_SYSTEM and "not a judgement of whether the theorem is true" in prompts.JUDGE_SYSTEM
    for line in prompts._EXAMPLES.splitlines():  # every example the model is shown is a goal that parses
        if line.startswith("- "):
            assert syntax_problems(line[2:]) == [], line

# -- exploring with the tools before proposing -------------------------------------------------------------------------

EXPLORED = {"calls": [("gematria_hechrachi", {"text": "חסד"}), ("temurah_atbash", {"text": "יהוה"}),
                      ("prover_solve", {"goal": "atbash(?x) = מצפץ"}), ("no_such_tool", {})],
            "notes": "חסד is worth 72. Under Atbash the Name becomes מצפץ."}


def test_exploring_feeds_the_proposer_what_the_tools_computed():
    said = []
    llm = Scripted(explore=[EXPLORED], propose=[{"candidates": [TRUE]}], refine=[{"candidates": [TRUE]}],
                   judge=[judged({"a1": 4}), judged({"b1": 4})], exegesis=[EXEGESIS])
    result = generate("Genesis 1:1-3", llm, Settings(rounds=1, explore=6), log=said.append)
    assert llm.stages() == ["explore", "propose", "judge", "refine", "judge", "exegesis"]
    explore = llm.asked[0]
    assert explore["limit"] == 6 and "You have at most 6 tool calls" in explore["user"] and "Study sheet" in explore["user"]
    assert explore["system"] == prompts.EXPLORER_SYSTEM
    names = [tool["name"] for tool in explore["tools"]]
    assert "gematria_hechrachi" in names and "prover_link" in names and "kernel_evaluate" in names
    assert not any(name.startswith("session_") for name in names)  # the notebook tools are not offered
    assert "kernel_vocabulary" not in names and len(names) == 57  # nor the one that only lists the language
    assert names[-1] == "load_resource"  # remez's 56 tools, and the one that loads a resource
    for call in (llm.asked[1], llm.asked[3]):  # the proposer, and again when it refines
        assert "Findings from exploring the passage with the letter tools" in call["user"]
        assert "Notes:\nחסד is worth 72. Under Atbash the Name becomes מצפץ." in call["user"]
        assert "- gematria_hechrachi(text=חסד) → " in call["user"] and "חסד = 72" in call["user"]
        assert "- temurah_atbash(text=יהוה) → " in call["user"] and "מצפץ" in call["user"]
        assert "- no_such_tool() → " in call["user"] and "no tool named" in call["user"]  # a mistake is shown as one
    assert "Findings from exploring" not in llm.asked[2]["user"]  # the judge is not given them
    assert "exploring with the tools (up to 6 calls)" in said and "  gematria_hechrachi(text=חסד)" in said
    assert "  4 tool calls made" in said
    assert [c["tool"] for c in result.exploration["calls"]] == [name for name, _ in EXPLORED["calls"]]
    assert result.exploration["notes"].startswith("חסד is worth 72") and "72" in result.exploration["calls"][0]["result"]
    assert result.to_json()["exploration"]["calls"][1]["input"] == {"text": "יהוה"}
    assert "- Exploration: 4 tool calls before proposing" in report.markdown(result)


def test_without_exploring_nothing_mentions_it():
    result, llm = run([TRUE], {"a1": 3})
    assert result.exploration is None and "explore" not in llm.stages()
    assert all("Findings from exploring" not in call["user"] for call in llm.asked)
    assert "- Exploration:" not in report.markdown(result)
    # an exploration that turns up nothing adds nothing to what the proposer is told
    llm = Scripted(explore=[{"calls": [], "notes": ""}], propose=[{"candidates": [TRUE]}], judge=[judged({"a1": 3})],
                   exegesis=[EXEGESIS])
    result = generate("Genesis 1:1", llm, Settings(rounds=0, explore=3))
    assert "Findings from exploring" not in llm.asked[1]["user"] and result.exploration == {"notes": "", "calls": []}


def test_a_tool_that_fails_tells_the_model_and_does_not_stop_the_run():
    from drash.pipeline import use_tool
    assert use_tool("gematria_hechrachi", {"text": "חסד"})["summary"].endswith("חסד = 72")
    assert "KeyError" in use_tool("kernel_prove", {})["error"]
    assert "no tool named" in use_tool("anything_else", {"text": "חסד"})["error"]
    assert "error" in use_tool("gematria_hechrachi", {"ref": "Psalms 1"})  # not in the Torah
    assert use_tool("prover_link", {"source": "ענג", "target": "נגע"})["found"][0]["statement"] == "permutation(ענג, נגע)"


def test_exploring_on_the_command_line(tmp_path, monkeypatch, capsys):
    made = []

    def scripted():
        made.append(Scripted(explore=[EXPLORED], propose=[{"candidates": [TRUE]}], judge=[judged({"a1": 4})],
                             exegesis=[EXEGESIS]))
        return made[-1]
    monkeypatch.setattr(cli, "Claude", scripted)
    assert cli.main(["Genesis 1:1", "--rounds", "0", "--out", str(tmp_path / "a")]) == 0  # exploring is the default
    assert made[-1].asked[0]["stage"] == "explore" and made[-1].asked[0]["limit"] == 12
    assert "- Exploration: 4 tool calls before proposing" in capsys.readouterr().out
    assert cli.main(["Genesis 1:1", "--rounds", "0", "--explore", "2", "--out", str(tmp_path / "b")]) == 0
    assert made[-1].asked[0]["limit"] == 2 and "- Exploration: 2 tool calls" in capsys.readouterr().out
    assert cli.main(["Genesis 1:1", "--rounds", "0", "--no-explore", "--out", str(tmp_path / "c")]) == 0
    assert made[-1].stages() == ["propose", "judge", "exegesis"]

# -- the conversation with tools, against a stand-in for the API -----------------------------------------------------------

class FakeAPI:
    """Stands in for the SDK client: hands back scripted messages and keeps what it was sent."""

    def __init__(self, *messages):
        from types import SimpleNamespace
        self.queue, self.sent, self.answered = list(messages), [], []
        self.beta = SimpleNamespace(messages=SimpleNamespace(stream=self.stream))

    def stream(self, **request):
        self.sent.append({**request, "messages": list(request["messages"])})
        message = self.queue.pop(0)
        self.answered.append(message)

        class Stream:
            def __enter__(self): return self
            def __exit__(self, *exc): return False
            def get_final_message(self): return message
        return Stream()


def said(*blocks, stop="tool_use", category=None):
    from types import SimpleNamespace as N
    content = [N(type="tool_use", id=b[0], name=b[1], input=b[2]) if isinstance(b, tuple) else N(type="text", text=b)
               for b in blocks]
    return N(model="claude-test", content=[N(type="thinking", thinking="")] + content, stop_reason=stop,
             stop_details=N(category=category) if category else None,
             usage=N(input_tokens=10, output_tokens=5, cache_read_input_tokens=3, cache_creation_input_tokens=0))


def test_the_tool_conversation():
    from drash.llm import Claude, ModelCutOff, ModelRefused
    api = FakeAPI(said(("t1", "double", {"n": 2}), ("t2", "double", {"n": 5})),
                  said("One more.", ("t3", "double", {"n": 7}), ("t4", "double", {"n": 9})),
                  said("Findings: 4, 10 and 14.", stop="end_turn"))
    llm = Claude(client=api)
    tools = [{"name": "double", "description": "Doubles n.", "input_schema": {"type": "object"}}]
    ran = []
    out = llm.explore("explore", "SYSTEM", "Look.", tools, lambda name, a: ran.append(a["n"]) or {"value": a["n"] * 2},
                      model="claude-test", effort="medium", limit=3)
    assert out["notes"] == "Findings: 4, 10 and 14." and ran == [2, 5, 7]  # the fourth call is over the limit
    assert out["calls"] == [{"tool": "double", "input": {"n": n}, "result": {"value": n * 2}} for n in (2, 5, 7)]
    first, second, third = api.sent
    assert first["messages"] == [{"role": "user", "content": "Look."}] and first["tool_choice"] == {"type": "auto"}
    assert first["tools"] == tools and first["system"][0]["text"] == "SYSTEM" and first["system"][0]["cache_control"]
    assert first["thinking"] == {"type": "adaptive"} and first["output_config"] == {"effort": "medium"}
    assert first["fallbacks"] == "default" and first["cache_control"] == {"type": "ephemeral"}
    # what the model said goes back whole (thinking included), and both answers go back in one message
    assert second["messages"][1]["role"] == "assistant" and second["messages"][1]["content"] is api.answered[0].content
    assert second["messages"][2] == {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": "t1", "content": '{"value": 4}'},
        {"type": "tool_result", "tool_use_id": "t2", "content": '{"value": 10}'}]}
    # the limit is reached mid-turn: the extra call is answered as not run, and the model is told to finish
    assert third["tool_choice"] == {"type": "none"} and third["messages"][:3] == second["messages"]
    assert third["messages"][4]["content"] == [
        {"type": "tool_result", "tool_use_id": "t3", "content": '{"value": 14}'},
        {"type": "tool_result", "tool_use_id": "t4", "is_error": True, "content": "Not run: no tool calls are left."},
        {"type": "text", "text": "That was the last tool call. Write your findings now."}]
    assert llm.usage.stages["explore"]["calls"] == 3 and llm.usage.stages["explore"]["input"] == 30

    # a call to a free tool is answered, is not counted against the limit, and is not listed among the calls
    api = FakeAPI(said(("f1", "load_resource", {"name": "x"}), ("t1", "double", {"n": 3})), said("Done.", stop="end_turn"))
    out = Claude(client=api).explore("explore", "S", "U", tools, lambda name, a: "THE TEXT" if name == "load_resource" else {"value": 6},
                                     model="m", effort="low", limit=1, free=("load_resource",))
    assert out["calls"] == [{"tool": "double", "input": {"n": 3}, "result": {"value": 6}}]
    assert api.sent[1]["messages"][2]["content"][:2] == [
        {"type": "tool_result", "tool_use_id": "f1", "content": "THE TEXT"},
        {"type": "tool_result", "tool_use_id": "t1", "content": '{"value": 6}'}]

    with pytest.raises(ModelRefused, match="declined the explore request \\(cyber\\)"):
        Claude(client=FakeAPI(said(stop="refusal", category="cyber"))).explore(
            "explore", "S", "U", tools, lambda *a: {}, model="m", effort="low", limit=2)
    with pytest.raises(ModelCutOff):
        Claude(client=FakeAPI(said(("t1", "double", {"n": 1}), stop="max_tokens"))).explore(
            "explore", "S", "U", tools, lambda *a: pytest.fail("a cut-off call must not run"), model="m", effort="low",
            limit=2)


def test_a_request_with_a_fixed_reply_may_call_a_tool_first():
    from drash.llm import Claude
    api = FakeAPI(said(("t1", "load_resource", {"name": "seventy-two-names"})), said('{"candidates": []}', stop="end_turn"))
    llm = Claude(client=api)
    schema = {"type": "object"}
    out = llm.ask("propose", "SYSTEM", "Propose.", schema, model="claude-test", effort="high", tools=[resources.tool()],
                  run_tool=lambda name, arguments: f"the text of {arguments['name']}")
    assert out == {"candidates": []}
    first, second = api.sent
    assert first["tools"] == [resources.tool()] and first["tool_choice"] == {"type": "auto"}
    assert first["output_config"] == {"effort": "high", "format": {"type": "json_schema", "schema": schema}}
    assert first["cache_control"] == {"type": "ephemeral"}  # so the second request does not pay for the passage again
    # what the model said goes back whole, with the resource's text as the tool's answer, and the reply shape still holds
    assert second["messages"][1]["content"] is api.answered[0].content
    assert second["messages"][2] == {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": "t1", "content": "the text of seventy-two-names"}]}
    assert second["output_config"] == first["output_config"] and llm.usage.stages["propose"]["calls"] == 2
    # with no tools the request is as it always was: one message, nothing about tools
    plain = FakeAPI(said('{"ok": true}', stop="end_turn"))
    assert Claude(client=plain).ask("judge", "S", "U", schema, model="m", effort="low") == {"ok": True}
    assert "tools" not in plain.sent[0] and "tool_choice" not in plain.sent[0] and "cache_control" not in plain.sent[0]


# -- style: what a study puts first ------------------------------------------------------------------------------------

def test_each_style_changes_what_the_proposer_the_judge_and_the_explorer_are_told():
    assert prompts.STYLES == ("default", "simple", "deep", "new", "known",
                              "simple,new", "simple,known", "deep,new", "deep,known")
    wanted = {"simple": "Simple theorems are wanted here", "deep": "Depth is wanted here",
              "new": "New findings are wanted here", "known": "test teachings already in the tradition"}
    emphasis = {"simple": "Do not mark a proposal down for being a single relation",
                "deep": "A single relation between two words should score low",
                "new": "Put first the connections you cannot place", "known": "Being new earns nothing here"}
    told = {}
    for style in prompts.STYLES:
        llm = Scripted(explore=[EXPLORED], propose=[{"candidates": [KNOWN, FRESH]}], refine=[{"candidates": [KNOWN]}],
                       judge=[judged({"a1": 7, "a2": 5}), judged({"b1": 6})], exegesis=[EXEGESIS])
        result = generate("Genesis 17:1-8", llm, Settings(rounds=1, style=style, explore=3))
        told[style] = {call["stage"]: call["user"] for call in llm.asked}
        chosen = [] if style == "default" else style.split(",")
        assert f"The emphasis of this study:\n{prompts.emphasis(style)}\n\nThe proposals:" in told[style]["judge"]
        # the judge is always told about both parts, and each part says what was chosen or that nothing was
        assert "- On depth: " in told[style]["judge"] and "- On the tradition: " in told[style]["judge"]
        assert told[style]["judge"].count("No particular emphasis") == 2 - len(chosen)
        assert ("Both parts apply together" in told[style]["judge"]) == (len(chosen) == 2)
        for word in wanted:
            for stage in ("propose", "refine"):
                assert (wanted[word] in told[style][stage]) == (word in chosen), (style, word, stage)
            assert (emphasis[word] in told[style]["judge"]) == (word in chosen), (style, word)
        for stage in ("propose", "refine"):
            assert prompts.wanted(style) in told[style][stage]
            # with no choice about the tradition, both kinds are welcome
            assert ("new connections are both welcome here" in told[style][stage]) == (not {"new", "known"} & set(chosen))
        assert result.settings.style == style
        assert "- Style: " + ("; ".join(f"{word}, " + report._STYLE[word].split(", ", 1)[1] for word in chosen)
                              or "default, no particular emphasis") in report.markdown(result)
    assert len({told[style]["judge"] for style in prompts.STYLES}) == 9  # nine styles, nine different briefs
    assert len({told[style]["propose"] for style in prompts.STYLES}) == 9
    # where the exploration looks follows the depth alone
    for style in prompts.STYLES:
        depth = prompts.parts(style)[0]
        assert ("single moves that connect two words" in told[style]["explore"]) == (depth == "simple")
        assert ("Depth is wanted in this study" in told[style]["explore"]) == (depth == "deep")
    assert "The limit on plain rearrangements does not apply here" in told["simple,new"]["propose"]
    assert "Do not propose a plain rearrangement of one word into another on" in told["deep,known"]["propose"]


def test_a_style_is_one_word_from_each_pair_at_most():
    for written, means in [("default", "default"), ("", "default"), (None, "default"), ("new", "new"),
                           ("new,simple", "simple,new"), ("simple+new", "simple,new"), ("Deep Known", "deep,known"),
                           (" known , deep ", "deep,known"), ("new,new", "new")]:
        assert prompts.style_name(written) == means
    assert prompts.parts("simple,known") == ("simple", "known") and prompts.parts("deep") == ("deep", None)
    assert prompts.parts("new") == (None, "new") and prompts.parts("default") == (None, None)
    for written, complaint in [("simple,deep", "simple and deep are opposites; choose one"),
                               ("new,known", "new and known are opposites; choose one"),
                               ("simple,new,deep", "simple and deep are opposites"),
                               ("plain", "'plain' is not one of default, simple, deep, new, known"),
                               ("default,new", "default means no emphasis")]:
        with pytest.raises(ValueError, match=complaint):
            prompts.style_name(written)
        with pytest.raises(ValueError, match=complaint):
            generate("Genesis 1:1", Scripted(), Settings(style=written))
    # however it is written, a run records it one way
    llm = Scripted(propose=[{"candidates": [KNOWN]}], judge=[judged({"a1": 7})], exegesis=[EXEGESIS])
    assert generate("Genesis 17:1-8", llm, Settings(rounds=0, style="new + simple")).settings.style == "simple,new"


def test_the_judges_instructions_cover_interest_and_substance_for_every_style():
    system = prompts.JUDGE_SYSTEM
    for expected in ["Interest. Would establishing it tell a serious reader something about this passage",
                     "Substance. Is it more than a coincidence, and more than one word set against another",
                     "rearrangement and exact equality of text are strong", "Reach is not length",
                     "Every study states an emphasis, in the message with the proposals. It has two parts.",
                     "Interest counts the same under every emphasis",
                     "The same proposal should score differently under a different emphasis"]:
        assert expected in system, expected
    assert not hasattr(prompts, "WEIGHTS")  # there is nothing to weigh: one score


def test_style_on_the_command_line(tmp_path, monkeypatch, capsys):
    made = []

    def scripted():
        made.append(Scripted(propose=[{"candidates": [TRUE]}], judge=[judged({"a1": 7})], exegesis=[EXEGESIS]))
        return made[-1]
    monkeypatch.setattr(cli, "Claude", scripted)
    for number, style in enumerate(prompts.STYLES):
        assert cli.main(["Genesis 1:1", "--style", style, "--rounds", "0", "--out", str(tmp_path / str(number)),
                         "--quiet"]) == 0
        saved = json.loads(next((tmp_path / str(number)).iterdir()).joinpath("run.json").read_text())
        assert saved["settings"]["style"] == style and saved["candidates"][0]["score"] == 7
        assert prompts.wanted(style) in made[-1].asked[1]["user"]  # asked[0] is the exploration
    assert cli.main(["Genesis 1:1", "--rounds", "0", "--out", str(tmp_path / "plain"), "--quiet"]) == 0
    assert json.loads(next((tmp_path / "plain").iterdir()).joinpath("run.json").read_text())["settings"]["style"] == "default"
    # the two words can come in either order, or as the option given twice
    for number, written in enumerate((["--style", "new,simple"], ["--style", "new", "--style", "simple"])):
        assert cli.main(["Genesis 1:1"] + written + ["--rounds", "0", "--out", str(tmp_path / f"both{number}"), "--quiet"]) == 0
        saved = json.loads(next((tmp_path / f"both{number}").iterdir()).joinpath("run.json").read_text())
        assert saved["settings"]["style"] == "simple,new"
    capsys.readouterr()
    for wrong, complaint in [("plain", "--style: 'plain' is not one of default, simple, deep, new, known"),
                             ("simple,deep", "--style: simple and deep are opposites; choose one"),
                             ("known,new", "--style: new and known are opposites; choose one")]:
        with pytest.raises(SystemExit):
            cli.main(["Genesis 1:1", "--style", wrong])
        assert complaint in capsys.readouterr().err


# -- sources: what the tradition says is fetched, and every citation is checked ---------------------------------------

def a_source(number, ref, hebrew, english="", kind="Commentary", on="Genesis 1:1", title=None, letters=False):
    return {"id": f"s{number}", "ref": ref, "title": title or ref.split(" on ")[0], "kind": kind, "on": on,
            "hebrew": hebrew, "english": english, "shown_hebrew": hebrew[:60], "shown_english": english[:60],
            "url": sources.page(ref), "licence": "Public Domain", "letters": letters}


READ = [a_source(1, "Rashi on Genesis 1:1:1", "אָמַר רַבִּי יִצְחָק לֹא הָיָה צָרִיךְ לְהַתְחִיל אֶת הַתּוֹרָה אֶלָּא מֵהַחֹדֶשׁ הַזֶּה לָכֶם",
                 "Rabbi Isaac said: The Torah should have commenced with the verse This month shall be unto you"),
        a_source(2, "Baal HaTurim on Genesis 1:1:1", 'בראשית ברא בגימטריא בראש השנה נברא', kind="Commentary", letters=True),
        a_source(3, "Bereshit Rabbah 1:1", "רבי הושעיה רבה פתח ואהיה אצלו אמון", kind="Midrash", title="Bereshit Rabbah")]


def test_a_quotation_is_confirmed_only_if_the_words_are_in_the_source():
    held, why = sources.confirm("s1", "לא היה צריך להתחיל את התורה", READ)  # the points and accents do not matter
    assert why == "" and held["ref"] == "Rashi on Genesis 1:1:1" and held["url"] == "https://www.sefaria.org/Rashi_on_Genesis_1.1.1"
    assert held["quote"] == "לא היה צריך להתחיל את התורה" and held["licence"] == "Public Domain"
    assert sources.confirm("[s1]", "  The Torah should have   commenced, with the verse ", READ)[0]  # nor spacing, nor case
    assert sources.confirm("s1", "the torah should have commenced", READ)[0]
    for cites, quote, why in [("s1", "ראשי תיבות איל רמז לאילו של יצחק", "the quoted words are not in Rashi on Genesis 1:1:1"),
                              ("s1", "לא היה צריך להתחיל את המשנה", "the quoted words are not in"),  # one word changed
                              ("s9", "לא היה צריך להתחיל את התורה", "'s9' is not one of the sources that were given"),
                              ("s1", "אמר", "too short to check"),
                              ("", "לא היה צריך להתחיל את התורה", "a quotation with no source named"),
                              ("", "", "no source was cited"),
                              ("s2", "לא היה צריך להתחיל את התורה", "the quoted words are not in Baal HaTurim")]:  # the wrong source
        citation, problem = sources.confirm(cites, quote, READ)
        assert citation is None and why in problem, (cites, quote, problem)
    assert sources.confirm("s1", "לא היה צריך להתחיל את התורה", [])[0] is None  # nothing was read: nothing is confirmed


def test_sources_are_chosen_and_shown_with_their_ids():
    def link(ref, category, he, title=None, date="[1100]", anchor="Genesis 1:1", text=""):
        return {"ref": ref, "category": category, "he": he, "text": text, "anchorRef": anchor, "compDate": date,
                "collectiveTitle": {"en": title or ref.split(" on ")[0]}, "heLicense": "Public Domain"}
    replies = {"Genesis 1:1": [link("Rashi on Genesis 1:1:1", "Commentary", ["<b>בראשית</b>", "אמר רבי יצחק"], text="Rabbi Isaac said"),
                               link("Steinsaltz on Genesis 1:1", "Commentary", "ביאור חדש", date="[1990]"),
                               link("Siddur Ashkenaz, Shacharit", "Liturgy", "ברוך שאמר"),
                               link("Obscure Book 4:2", "Commentary", "דבר בגימטריא כך וכך"),
                               link("Empty on Genesis 1:1", "Commentary", "")],
               "Genesis 1:2": [link("Bereshit Rabbah 2:1", "Midrash", "והארץ היתה תהו", title="Bereshit Rabbah", anchor="Genesis 1:2")]}
    asked = []
    found = sources.fetch(["Genesis 1:1-2"], get=lambda ref: asked.append(ref) or replies[ref])
    assert asked == ["Genesis 1:1", "Genesis 1:2"]  # a verse at a time
    assert [s["ref"] for s in found] == ["Obscure Book 4:2", "Rashi on Genesis 1:1:1", "Bereshit Rabbah 2:1"]
    assert [s["id"] for s in found] == ["s1", "s2", "s3"] and found[0]["letters"] and not found[1]["letters"]
    assert found[1]["hebrew"] == "בראשית אמר רבי יצחק" and found[1]["url"] == "https://www.sefaria.org/Rashi_on_Genesis_1.1.1"
    shown = sources.listing(found)
    assert "[s2] Rashi on Genesis 1:1:1 (Commentary; on Genesis 1:1)\n  בראשית אמר רבי יצחק\n  English: Rabbi Isaac said" in shown
    assert "Steinsaltz" not in shown and "Siddur" not in shown  # too recent; not a kind of source used here
    # if Sefaria cannot be reached the run goes on, and says so
    def broken(ref):
        raise sources.SourcesUnavailable("Sefaria could not be read for " + ref)
    said = []
    assert REAL_SOURCES(["Genesis 1:1"], said.append, broken) == []
    assert said == ["sources: Sefaria could not be read for Genesis 1:1; going on without them"]
    assert REAL_SOURCES(["Genesis 1:1-2"], said.append, lambda ref: replies[ref]) and "sources: 3 read from Sefaria" in said[-1]
    with pytest.raises(sources.SourcesUnavailable):
        sources.fetch(["Genesis 1:1"], get=broken)


def with_sources(candidates, exegesis=None, read=READ, **settings):
    llm = Scripted(propose=[{"candidates": candidates}], judge=[judged({f"a{n}": 9 - n for n in range(1, len(candidates) + 1)})],
                   exegesis=[exegesis or EXEGESIS])
    said = []
    result = generate("Genesis 1:1", llm, Settings(rounds=0, sources=True, **settings), log=said.append,
                      fetch_sources=lambda references, log: read)
    return result, llm, said


def test_a_known_teaching_is_confirmed_against_the_source_it_cites():
    cited = {**proposal("Heaven and earth", 'hechrachi(torah("Genesis 1:1")) = 2701', standing="known", source="Rashi"),
             "cites": "s1", "quote": "לא היה צריך להתחיל את התורה"}
    exegesis = {**EXEGESIS, "exegesis": "Rashi asks why the Torah begins here. The midrash answers.",
                "citations": [{"cites": "s1", "quote": "Rabbi Isaac said: The Torah should have commenced", "says": "Rashi asks why the Torah opens with creation."},
                              {"cites": "s3", "quote": "מילים שאינן במקור כלל ועיקר", "says": "An invented line."}]}
    result, llm, said = with_sources([cited], exegesis)
    told = {call["stage"]: call for call in llm.asked}
    # the proposer and the writer of the exegesis are shown the sources; the judge is told what was confirmed
    for stage in ("propose", "exegesis"):
        assert "Traditional sources linked to the passage, from Sefaria." in told[stage]["user"]
        assert "[s1] Rashi on Genesis 1:1:1 (Commentary; on Genesis 1:1)" in told[stage]["user"]
    assert "They are the only sources you can cite" in told["propose"]["system"]
    assert "Do not name any book or sage that you \ncannot cite".replace("\n", "") in told["exegesis"]["system"]
    assert ("NOTE FROM THE SOURCES: citation confirmed. These words are in Rashi on Genesis 1:1:1: "
            "“לא היה צריך להתחיל את התורה”") in told["judge"]["user"]
    assert "confirmed in Rashi on Genesis 1:1:1 (source s1)" in told["exegesis"]["user"]
    chosen = result.candidates[0]
    assert chosen.citation["ref"] == "Rashi on Genesis 1:1:1" and chosen.citation_problem == ""
    # of the two citations in the exegesis one is real and one is not; the midrash is named with nothing behind it
    assert [c["ref"] for c in result.exegesis["citations"]] == ["Rashi on Genesis 1:1:1"]
    assert result.exegesis["dropped"] == [{"cites": "s3", "quote": "מילים שאינן במקור כלל ועיקר",
                                           "problem": "the quoted words are not in Bereshit Rabbah 1:1"}]
    assert result.exegesis["unanchored"] == ["midrash"]
    assert any("1 citations confirmed, 1 dropped; named without a citation: midrash" in line for line in said)
    written = report.markdown(result)
    assert ("*Known or new.* A known teaching, confirmed in [Rashi on Genesis 1:1:1](https://www.sefaria.org/"
            "Rashi_on_Genesis_1.1.1), which has the words: “לא היה צריך להתחיל את התורה”") in written
    assert "## Sources" in written and written.index("## Sources") > written.index("## Exegesis")
    assert ("- **[Rashi on Genesis 1:1:1](https://www.sefaria.org/Rashi_on_Genesis_1.1.1).** Rashi asks why the Torah "
            "opens with creation. “Rabbi Isaac said: The Torah should have commenced”") in written
    assert "1 citation the model offered did not pass the check and was left out." in written
    assert "The exegesis names midrash without a confirmed quotation." in written
    assert "- `hechrachi` (מספר הכרחי): [Pardes Rimmonim 30.8, reckoning 3](https://www.sefaria.org/Pardes_Rimmonim_30.8)" in written
    assert "- Sources:" not in written and "Each quotation below" not in written  # the record and the section stay short
    # where the prose names a source that was confirmed, the name links to it; the midrash, unconfirmed, does not
    assert ("[Rashi](https://www.sefaria.org/Rashi_on_Genesis_1.1.1) asks why the Torah begins here. The midrash "
            "answers.") in written
    saved = result.to_json()
    assert saved["sources"]["read"][0] == {"id": "s1", "ref": "Rashi on Genesis 1:1:1", "title": "Rashi", "kind": "Commentary",
                                           "on": "Genesis 1:1", "url": "https://www.sefaria.org/Rashi_on_Genesis_1.1.1",
                                           "licence": "Public Domain", "letters": False}


def test_a_source_named_from_memory_is_reported_as_unconfirmed():
    wrong_words = {**proposal("Heaven and earth", 'hechrachi(torah("Genesis 1:1")) = 2701', standing="known",
                              source="the Baal HaTurim on Genesis 1:1"), "cites": "s2", "quote": "ראשי תיבות של בראשית ברא אלהים"}
    result, llm, said = with_sources([wrong_words])
    chosen = result.candidates[0]
    assert chosen.citation is None and chosen.citation_problem == "the quoted words are not in Baal HaTurim on Genesis 1:1:1"
    judge, exegesis = (next(c for c in llm.asked if c["stage"] == stage) for stage in ("judge", "exegesis"))
    assert "NOTE FROM THE SOURCES: not confirmed (the quoted words are not in Baal HaTurim on Genesis 1:1:1)." in judge["user"]
    assert "no source for that was confirmed, so do not attribute it to any named source" in exegesis["user"]
    assert any("1 of the proposals name a source that was not confirmed" in line for line in said)
    written = report.markdown(result)
    assert ("*Known or new.* Said to be a known teaching, but not confirmed. The model names the Baal HaTurim on "
            "Genesis 1:1. No source for it was found among those read, so treat the attribution as the model's "
            "recollection.") in written
    # a new theorem cites nothing, and whatever it put in those fields is ignored
    fresh = {**proposal("Heaven and earth", 'hechrachi(torah("Genesis 1:1")) = 2701'), "cites": "s1", "quote": "לא היה צריך להתחיל את התורה"}
    result, llm, _ = with_sources([fresh])
    assert result.candidates[0].citation is None and "NOTE FROM THE SOURCES" not in next(c for c in llm.asked if c["stage"] == "judge")["user"]
    assert "*Known or new.* No earlier source known for this specific proposition." in report.markdown(result)
    # when Sefaria cannot be read, nothing is confirmed, and the reason is given
    result, _, _ = with_sources([wrong_words], read=[])
    assert result.candidates[0].citation_problem == "no sources could be read for this passage"
    assert "- Sources:" not in report.markdown(result)


def test_what_a_motivation_names_must_be_cited_whether_the_theorem_is_known_or_new():
    # a new theorem whose motivation leans on Rashi (cited, and really there), on a midrash (cited with words that
    # are not in it) and on Ramban (named and not cited at all)
    fresh = {**proposal("Heaven and earth", 'hechrachi(torah("Genesis 1:1")) = 2701'),
             "motivation": "Rashi asks why the Torah begins with creation. The midrash and Ramban each answer.",
             "citations": [{"cites": "s1", "quote": "לא היה צריך להתחיל את התורה", "says": "Rashi asks why the Torah starts here."},
                           {"cites": "s3", "quote": "בראשית ברא בשביל התורה שנקראת ראשית", "says": "An invented line."}]}
    result, llm, said = with_sources([fresh])
    chosen = result.candidates[0]
    assert chosen.standing == "new" and chosen.citation is None
    assert [c["ref"] for c in chosen.citations] == ["Rashi on Genesis 1:1:1"] and chosen.citations[0]["says"] == "Rashi asks why the Torah starts here."
    assert chosen.dropped == [{"cites": "s3", "quote": "בראשית ברא בשביל התורה שנקראת ראשית",
                               "problem": "the quoted words are not in Bereshit Rabbah 1:1"}]
    assert chosen.unanchored == ["Ramban", "midrash"]
    assert any("1 of the motivations name a source without a confirmed quotation" in line for line in said)
    told = {call["stage"]: call for call in llm.asked}
    assert "The same holds for the motivation and the statement of every theorem, new ones as much as known ones." in told["propose"]["system"]
    for note in ["NOTE FROM THE SOURCES: quotations confirmed for the motivation: Rashi on Genesis 1:1:1 “לא היה צריך להתחיל את התורה”",
                 "NOTE FROM THE SOURCES: 1 quotation(s) offered for the motivation were not found in the source named: "
                 "the quoted words are not in Bereshit Rabbah 1:1",
                 "NOTE FROM THE SOURCES: the statement or motivation names Ramban, midrash with no confirmed quotation behind the name."]:
        assert note in told["judge"]["user"], note
    assert "Count that against the \nproposal, whether it is known or new".replace("\n", "") in told["judge"]["system"]
    written = report.markdown(result)
    assert "*Known or new.* No earlier source known for this specific proposition." in written
    assert ("- **[Rashi on Genesis 1:1:1](https://www.sefaria.org/Rashi_on_Genesis_1.1.1).** Rashi asks why the Torah "
            "starts here. “לא היה צריך להתחיל את התורה”") in written
    # in the paragraph itself Rashi, confirmed, is a link; the midrash and Ramban, not confirmed, are plain words
    assert ("*Why it was proposed.* [Rashi](https://www.sefaria.org/Rashi_on_Genesis_1.1.1) asks why the Torah begins "
            "with creation. The midrash and Ramban each answer.") in written
    assert "1 citation the model offered did not pass the check and was left out." in written
    assert ("The paragraph on why it was proposed names Ramban, midrash without a confirmed quotation. Read that as "
            "the model's recollection, not as a citation.") in written
    # in a refinement round the proposer is shown the notes and told what to do about them
    llm = Scripted(propose=[{"candidates": [fresh]}], refine=[{"candidates": [fresh]}],
                   judge=[judged({"a1": 5}), judged({"b1": 5})], exegesis=[EXEGESIS])
    generate("Genesis 1:1", llm, Settings(rounds=1, sources=True), fetch_sources=lambda references, log: READ)
    refine = next(call["user"] for call in llm.asked if call["stage"] == "refine")
    assert "names Ramban, midrash with no confirmed quotation behind the name" in refine
    assert "either cite it under citations with its exact words or rewrite the motivation without the name" in refine
    # the same quotation, given for the theorem, the motivation and the exegesis, is listed once, with what it says
    known = {**proposal("Heaven and earth", 'hechrachi(torah("Genesis 1:1")) = 2701', standing="known", source="Rashi"),
             "cites": "s1", "quote": "לא היה צריך להתחיל את התורה",
             "citations": [{"cites": "s1", "quote": "לא היה צריך  להתחיל את התורה", "says": "Rashi asks why."}]}
    exegesis = {**EXEGESIS, "citations": [{"cites": "s1", "quote": "לא היה צריך להתחיל את התורה", "says": "Rashi again."}]}
    written = report.markdown(with_sources([known], exegesis)[0])
    assert written.count("- **[Rashi on Genesis 1:1:1]") == 1 and "Rashi asks why. “לא היה צריך" in written
    # with the sources switched off nothing is checked and nothing is flagged
    llm = Scripted(propose=[{"candidates": [fresh]}], judge=[judged({"a1": 5})], exegesis=[EXEGESIS])
    quiet = generate("Genesis 1:1", llm, Settings(rounds=0))
    assert quiet.candidates[0].unanchored == [] and quiet.candidates[0].citations == [] and "NOTE FROM THE SOURCES" not in llm.asked[1]["user"]


def test_each_method_is_linked_to_the_ramaks_own_chapter():
    found = {m["operation"]: m for m in sources.methods(
        'permutation(ענג, נגע) and atbash(?x) = ?y and hechrachi(חסד) = 72 and initials("אל מלך נאמן") = אמן '
        'and mishkal(אברהם, ?z) and occurs(?z, torah("Numbers")) and hechrachi(word(torah("Genesis 1:1"), 3)) = 86')}
    assert list(found) == ["permutation", "atbash", "hechrachi", "initials", "mishkal"]  # each once, no pointers to the text
    assert found["hechrachi"]["where"] == "Pardes Rimmonim 30.8, reckoning 3"
    assert found["permutation"]["url"] == "https://www.sefaria.org/Pardes_Rimmonim_30.1"
    assert found["atbash"]["url"] == "https://www.sefaria.org/Pardes_Rimmonim_30.5" and found["atbash"]["family"] == "temurah"
    assert all(m["url"].startswith("https://www.sefaria.org/Pardes_Rimmonim_30.") for m in found.values())


def test_sources_on_the_command_line(tmp_path, monkeypatch):
    made, asked = [], []

    def scripted():
        made.append(Scripted(propose=[{"candidates": [TRUE]}], judge=[judged({"a1": 7})], exegesis=[EXEGESIS]))
        return made[-1]
    monkeypatch.setattr(cli, "Claude", scripted)
    monkeypatch.setattr(sources, "load", lambda references, log: asked.append(references) or READ)
    assert cli.main(["Genesis 1:1", "--rounds", "0", "--no-explore", "--out", str(tmp_path / "a"), "--quiet"]) == 0
    assert asked == [["Genesis 1:1"]] and "[s1] Rashi on Genesis 1:1:1" in made[-1].asked[0]["user"]
    saved = json.loads(next((tmp_path / "a").iterdir()).joinpath("run.json").read_text())
    assert saved["settings"]["sources"] is True and len(saved["sources"]["read"]) == 3
    assert cli.main(["Genesis 1:1", "--rounds", "0", "--no-explore", "--no-sources", "--out", str(tmp_path / "b"), "--quiet"]) == 0
    assert len(asked) == 1 and "Traditional sources" not in made[-1].asked[0]["user"]
    saved = json.loads(next((tmp_path / "b").iterdir()).joinpath("run.json").read_text())
    assert saved["settings"]["sources"] is False and saved["sources"] is None
    assert "- Sources:" not in next((tmp_path / "b").iterdir()).joinpath("report.md").read_text()


def test_a_source_is_linked_where_the_prose_names_it():
    rashi = {"ref": "Rashi on Genesis 1:1:1", "title": "Rashi", "kind": "Commentary", "url": "https://x/rashi"}
    rabbah = {"ref": "Bereshit Rabbah 1:1", "title": "Bereshit Rabbah", "kind": "Midrash", "url": "https://x/br1"}
    second = {"ref": "Bereshit Rabbah 1:4", "title": "Bereshit Rabbah", "kind": "Midrash", "url": "https://x/br4"}
    ramban = {"ref": "Ramban on Genesis 1:1:1", "title": "Ramban", "kind": "Commentary", "url": "https://x/ramban"}
    linked = report._linked("Rashi says one thing. Later Rashi says another. The midrash adds a third, and a second "
                            "midrash a fourth. Nachmanides differs; Rashbam is silent.", [rashi, rashi, rabbah, second, ramban])
    assert linked == ("[Rashi](https://x/rashi) says one thing. Later Rashi says another. The [midrash](https://x/br1) "
                      "adds a third, and a second [midrash](https://x/br4) a fourth. [Nachmanides](https://x/ramban) "
                      "differs; Rashbam is silent.")
    assert report._linked("Bereshit Rabbah teaches this.", [rabbah]) == "[Bereshit Rabbah](https://x/br1) teaches this."
    assert report._linked("Nothing is named here.", [rashi]) == "Nothing is named here."  # cited, never named: no link
    assert report._linked("Rashi speaks.", []) == "Rashi speaks." and report._linked("Rashis and Rashi-like", [rashi]) != ""
    assert report._linked("The Rashis of the world.", [rashi]) == "The Rashis of the world."  # a longer word is not the name


def test_the_record_names_the_library_with_a_link():
    assert report._library("masorah") == "[masorah](https://masorah.dev)"
    assert report._library("no-such-library-anywhere") == "no-such-library-anywhere"


# -- resources: reference material the model can choose to load while proposing --------------------------------------

NAMES = "seventy-two-names"


def test_a_resource_is_a_file_with_a_title_a_sentence_and_its_text():
    assert resources.names() == [NAMES] and resources.title(NAMES) == "The seventy-two names"
    assert resources.about(NAMES) == ("The seventy-two three-letter names of God (שם בן ע״ב) that the Kabbalah reads from "
                                      "Exodus 14:19-21, in order.")
    assert resources.menu() == f"- {NAMES}: {resources.about(NAMES)}"
    text = resources.load(NAMES)
    assert "## How the names are derived" in text and "Each has exactly 72 letters." in text
    table = [line.strip("| ").split(" | ") for line in text.splitlines() if line.startswith("| ") and line[2].isdigit()]
    assert [int(number) for number, _ in table] == list(range(1, 73))
    # the table was written from remez, and this is the one place that says it still agrees with the text
    assert [name for _, name in table] == str(remez.proving.evaluate('shem_72(torah("Exodus 14:19-21"))')[0]).split()
    assert resources.tool()["input_schema"]["properties"]["name"]["enum"] == [NAMES]
    with pytest.raises(ValueError, match="there is no resource named 'no-such'"):
        resources.load("no-such")


def of_the_names():
    return {**proposal("The fifth name is Moses rearranged", "permutation(מהש, משה)", kind="tzeruf"),
            "motivation": "The fifth of the seventy-two names has the letters of Moses' own name.",
            "resources": [NAMES]}


def test_the_model_may_load_a_resource_when_it_proposes_and_build_on_it():
    llm = Scripted(loads={"propose": [NAMES]}, propose=[{"candidates": [of_the_names()]}],
                   refine=[{"candidates": [of_the_names()]}], judge=[judged({"a1": 9}), judged({"b1": 9})],
                   exegesis=[EXEGESIS])
    said = []
    result = generate("Genesis 1:1", llm, Settings(rounds=1), log=said.append)  # no flag, and not the verses of the names
    told = {call["stage"]: call for call in llm.asked}
    # the proposer is told what there is, in its fixed instructions, and is given the tool; nothing is loaded for it
    assert f"- {NAMES}: The seventy-two three-letter names of God" in told["propose"]["system"]
    assert "You can load any of them with the load_resource tool" in told["propose"]["system"]
    assert [tool["name"] for tool in told["propose"]["tools"]] == ["load_resource"]
    assert "| 5 | מהש |" not in told["propose"]["user"] and "| 5 | מהש |" not in told["propose"]["system"]
    # it asked, and was given the table and how the names are derived: nothing else
    assert told["propose"]["got"] == [resources.load(NAMES)]
    assert "  the model loaded the resource: The seventy-two names" in said
    assert result.resources == [{"name": NAMES, "title": "The seventy-two names",
                                 "url": "https://github.com/timhwang/drash/blob/main/src/drash/resources/seventy-two-names.md"}]
    # what it loaded is shown again to the refiner, and to the writer of the exegesis because the proved theorem
    # builds on it; either may use it without citing
    assert f"  builds on the resources: {NAMES}" in told["refine"]["user"]
    for stage in ("refine", "exegesis"):
        assert "Resources loaded earlier in this study. They are taken as they stand and need no citation." in told[stage]["user"]
        assert "| 5 | מהש |" in told[stage]["user"] and "| 72 | מום |" in told[stage]["user"]
    assert told["refine"]["tools"] and told["exegesis"]["tools"] is None and told["judge"]["tools"] is None
    assert "it needs no citation" in told["exegesis"]["system"]
    assert result.theorem["proved"] and result.candidates[0].unanchored == []
    assert ("- Resources: [The seventy-two names](https://github.com/timhwang/drash/blob/main/src/drash/resources/"
            "seventy-two-names.md)") in report.markdown(result)


def test_a_resource_the_model_does_not_load_is_never_shown():
    result, llm = run([TRUE], {"a1": 9}, reference="Exodus 14:19-21")  # the very verses of the names: still its choice
    assert result.resources == [] and "- Resources:" not in report.markdown(result)
    assert not any("| 5 | מהש |" in call["user"] or "Resources loaded earlier" in call["user"] for call in llm.asked)
    # the explorer may load one too, free of charge, and then the proposer is shown it without asking
    llm = Scripted(loads={"explore": [NAMES]}, explore=[{"calls": [("kernel_evaluate", {"term": "hechrachi(מהש)"})], "notes": "345."}],
                   propose=[{"candidates": [TRUE]}], judge=[judged({"a1": 9})], exegesis=[EXEGESIS])
    result = generate("Genesis 1:1", llm, Settings(rounds=0, explore=3))
    told = {call["stage"]: call for call in llm.asked}
    assert told["explore"]["tools"][-1]["name"] == "load_resource" and told["explore"]["free"] == ("load_resource",)
    assert f"- {NAMES}: The seventy-two three-letter names" in told["explore"]["system"]
    assert "Loading is free: it does not count as one of your tool calls." in told["explore"]["system"]
    assert told["explore"]["got"] == [resources.load(NAMES)] and len(result.exploration["calls"]) == 1
    assert "Resources loaded earlier in this study." in told["propose"]["user"] and "| 5 | מהש |" in told["propose"]["user"]
    # but the theorem that was proved does not build on it: the writer is not shown it and the report does not name it
    assert result.theorem["proved"] and result.candidates[0].resources == []
    assert "| 5 | מהש |" not in told["exegesis"]["user"] and "Resources loaded earlier" not in told["exegesis"]["user"]
    assert result.resources == [] and "- Resources:" not in report.markdown(result)
    # it may load one when refining instead, and a name that is not a resource gets an answer, not an error
    llm = Scripted(loads={"refine": ["no-such", NAMES, NAMES]}, propose=[{"candidates": [TRUE]}],
                   refine=[{"candidates": [TRUE]}], judge=[judged({"a1": 9}), judged({"b1": 9})], exegesis=[EXEGESIS])
    result = generate("Genesis 1:1", llm, Settings(rounds=1))
    told = {call["stage"]: call for call in llm.asked}
    assert told["refine"]["got"][0].startswith("there is no resource named 'no-such'")
    assert told["refine"]["got"][1] == told["refine"]["got"][2] == resources.load(NAMES)
    assert "Resources loaded earlier" not in told["refine"]["user"] and result.resources == []
    # a proposal that names a resource the model never loaded is not believed
    llm = Scripted(propose=[{"candidates": [of_the_names()]}], judge=[judged({"a1": 9})], exegesis=[EXEGESIS])
    result = generate("Genesis 1:1", llm, Settings(rounds=0))
    assert result.theorem["proved"] and result.resources == [] and "- Resources:" not in report.markdown(result)


# -- drash submit: sending a run to the shared library, as a step of its own ------------------------------------------

def test_a_run_says_how_to_send_it_and_submit_sends_the_latest(tmp_path, monkeypatch, capsys):
    script = dict(propose=[{"candidates": [TRUE]}], judge=[judged({"a1": 7})], exegesis=[EXEGESIS])
    monkeypatch.setattr(cli, "Claude", lambda: Scripted(**script))
    out = tmp_path / "runs"
    assert cli.main(["Genesis 1:1", "--rounds", "0", "--no-explore", "--out", str(out), "--quiet"]) == 0
    assert f"to add it to the shared library, if you want it there: drash submit --out {out}" in capsys.readouterr().err
    # a run that proves nothing has nothing to send, and says nothing about sending
    monkeypatch.setattr(cli, "Claude", lambda: Scripted(propose=[{"candidates": [FALSE]}], judge=[judged({"a1": 7})]))
    assert cli.main(["Genesis 1:2", "--rounds", "0", "--no-explore", "--out", str(out), "--quiet"]) == 2
    assert "drash submit" not in capsys.readouterr().err
    proved = cli.latest(out)
    assert proved is not None and (proved / "theorem.kab").is_file() and len(list(out.iterdir())) == 2

    sent = []

    def fake_submit(shelf_, path, exegesis=None, title=None, passage=None, dry_run=False, wait=False, log=print):
        sent.append({"to": shelf_.name, "path": pathlib.Path(path), "exegesis": exegesis, "title": title,
                     "passage": passage, "dry_run": dry_run, "wait": wait})
        log("submitted" if not dry_run else "would submit")
        return {"number": 5, "file": "theorems/0005-heaven-and-earth.kab", "url": "https://github.com/x/y/pull/9",
                "state": "prepared" if dry_run else "merged", "pull_request": 9}
    monkeypatch.setattr(cli.libraries, "submit", fake_submit)

    # the list shows both runs, newest first, and which one a bare `drash submit` would send
    unproved = next(run for run in out.iterdir() if run != proved)
    assert cli.main(["submit", "--out", str(out), "--list"]) == 0 and sent == []
    listed = capsys.readouterr().out
    assert listed.startswith("runs not yet sent, newest first (1 to 1 of 1)\n")
    assert (f"  1  Heaven and earth  [Genesis 1:1]\n     {proved.name} · not sent  <- a plain drash submit sends this one"
            in listed)
    assert unproved.name not in listed
    assert f"to send one: drash submit NUMBER --out {out}" in listed and "--page" not in listed

    # a dry run shows what would go, sends nothing, and leaves no mark. The latest run proved nothing, and it says so
    assert cli.main(["submit", "--out", str(out), "--dry-run"]) == 0
    shown = capsys.readouterr().out
    assert (f"note: your latest run ({unproved.name}) proved nothing. This is the most recent run that proved a "
            "theorem:") in shown
    assert f"from {proved}" in shown and "  Heaven and earth" in shown and "  Genesis 1:1" in shown
    assert "  theorem heaven_and_earth : hechrachi(torah(\"Genesis 1:1\")) = 2701" in shown
    assert sent[-1]["dry_run"] and not (proved / cli.SUBMITTED).exists()

    # the real thing: the latest proved run, its report as the exegesis, waiting for the outcome
    assert cli.main(["submit", "--out", str(out)]) == 0
    assert sent[-1] == {"to": "masorah", "path": proved / "theorem.kab", "exegesis": proved / "report.md", "title": None,
                        "passage": None, "dry_run": False, "wait": True}
    assert "it will be at https://masorah.dev/0005-heaven-and-earth.html in a minute or two" in capsys.readouterr().out
    assert json.loads((proved / cli.SUBMITTED).read_text())["url"] == "https://github.com/x/y/pull/9"

    # entries are permanent, so the same run is not sent twice by accident
    assert cli.main(["submit", "--out", str(out)]) == 1 and len(sent) == 2
    refusal = capsys.readouterr().err
    assert "this run was already sent, as theorems/0005-heaven-and-earth.kab" in refusal and "drash submit --list" in refusal
    # once sent it leaves the default list, and is found under "sent" and "all", without a number
    assert cli.main(["submit", "--out", str(out), "--list"]) == 0
    assert capsys.readouterr().out == f"no run is waiting to be sent\n(1 already in the library: drash submit --list sent --out {out})\n"
    for which in ("sent", "all"):
        assert cli.main(["submit", "--out", str(out), "--list", which]) == 0
        assert f"  ·  Heaven and earth  [Genesis 1:1]\n     {proved.name} · sent as 0005-heaven-and-earth\n" in capsys.readouterr().out + "\n"
    assert cli.main(["submit", "--out", str(out), "--again", "--no-wait", "--passage", "Genesis 1:1-2"]) == 0
    assert sent[-1]["wait"] is False and sent[-1]["passage"] == "Genesis 1:1-2"

    # a sent run can still be named, by its folder or by its name inside --out; it no longer has a number
    assert cli.main(["submit", str(proved), "--dry-run"]) == 0 and cli.main(["submit", proved.name, "--out", str(out), "--dry-run"]) == 0
    capsys.readouterr()
    assert cli.main(["submit", "1", "--out", str(out)]) == 1
    assert "there is no run number 1: no run is waiting to be sent; see drash submit --list" in capsys.readouterr().err
    capsys.readouterr()
    assert cli.main(["submit", str(unproved)]) == 1 and "proved no theorem, so there is nothing to send" in capsys.readouterr().err
    assert cli.main(["submit", "no-such-run", "--out", str(out)]) == 1 and "there is no run at no-such-run" in capsys.readouterr().err
    assert cli.main(["submit", "--out", str(tmp_path / "empty")]) == 1
    assert "has proved a theorem; run drash on a passage first" in capsys.readouterr().err
    assert cli.main(["submit", "--out", str(tmp_path / "empty"), "--list"]) == 0
    assert capsys.readouterr().out.strip() == "no run is waiting to be sent"

    # a theorem the library already holds, however it got there, is not sent again
    monkeypatch.setattr(shelf, "load", lambda *arguments, **options: a_shelf(("Heaven and earth", 'hechrachi(torah("Genesis 1:1")) = 2701')))
    before = len(sent)
    assert cli.main(["submit", str(proved), "--dry-run"]) == 1 and len(sent) == before
    assert "the library already holds this theorem, as 0001 (Heaven and earth). Nothing was sent." in capsys.readouterr().err
    monkeypatch.setattr(shelf, "load", lambda *arguments, **options: None)

    # what the library refuses is reported plainly
    def refused(*arguments, **options):
        raise cli.libraries.LibraryError("true.kab: not submitted, because the kernel did not prove it")
    monkeypatch.setattr(cli.libraries, "submit", refused)
    assert cli.main(["submit", str(proved), "--again"]) == 1 and "error: true.kab: not submitted" in capsys.readouterr().err


def test_the_list_is_numbered_and_shown_five_at_a_time(tmp_path, monkeypatch, capsys):
    out = tmp_path / "runs"
    for number in range(1, 13):  # twelve runs, the twelfth the newest; every third proved nothing
        run = out / f"202612{number:02d}120000-genesis-1-1"
        run.mkdir(parents=True)
        (run / "report.md").write_text("# report\n")
        if number % 3:
            (run / "theorem.kab").write_text(f"-- Title: Theorem {number}\n-- Passage: Genesis 1:{number}\n\n"
                                             f"theorem t{number} : hechrachi(חסד) = {70 + number}\nby decide\n")
    (out / "20261211120000-genesis-1-1" / cli.SUBMITTED).write_text(json.dumps({"file": "theorems/0007-theorem-11.kab"}))
    library = a_shelf(("Seventy-eight", "hechrachi(חסד) = 78"))  # run 8's theorem got into the library another way
    held = shelf.known(library)
    assert len(cli.proved(out)) == 8 and cli.latest(out).name.startswith("20261211")
    assert [run.name[6:8] for run in cli.unsent(out, held)] == ["10", "07", "05", "04", "02", "01"]

    # by default: only what is not in the library yet, numbered from the newest, five to a page
    first = cli.listing(out, held=held)
    assert first.startswith("runs not yet sent, newest first (1 to 5 of 6)\n")
    assert [line.split()[0] for line in first.splitlines()[1:11:2]] == ["1", "2", "3", "4", "5"]
    assert "  1  Theorem 10  [Genesis 1:10]\n     20261210120000-genesis-1-1 · not sent\n" in first
    assert "Theorem 11" not in first and "Theorem 8" not in first
    assert f"to send one: drash submit NUMBER --out {out}      older: drash submit --list --page 2 --out {out}" in first
    assert first.endswith(f"(2 already in the library: drash submit --list sent --out {out})")
    second = cli.listing(out, page=2, held=held)
    assert second.startswith("runs not yet sent, newest first (6 to 6 of 6)\n") and "  6  Theorem 1  [Genesis 1:1]" in second
    assert "--page 3" not in second and cli.listing(out, page=9, held=held) == second
    assert cli.listing(out, page=0, held=held) == first

    # sent: what is there already, however it got there; these have no number, for there is nothing to send
    there = cli.listing(out, held=held, show="sent")
    assert there.startswith("runs already in the library, newest first (1 to 2 of 2)\n")
    assert "  ·  Theorem 11  [Genesis 1:11]\n     20261211120000-genesis-1-1 · sent as 0007-theorem-11\n" in there
    assert "  ·  Theorem 8  [Genesis 1:8]\n     20261208120000-genesis-1-1 · already in the library as 0001 (Seventy-eight)\n" in there
    assert "drash submit NUMBER" not in there and there.endswith(f"(6 not sent yet: drash submit --list --out {out})")

    # all: both together in order of time, the unsent ones keeping the numbers they have in the default list
    whole = cli.listing(out, held=held, show="all")
    assert whole.startswith("all runs that proved a theorem, newest first (1 to 5 of 8)\n")
    assert [line.split()[0] for line in whole.splitlines()[1:11:2]] == ["·", "1", "·", "2", "3"]
    assert f"older: drash submit --list all --page 2 --out {out}" in whole

    # the numbers are the ones submit takes, and on the command line the list takes the same three words
    sent = []
    monkeypatch.setattr(shelf, "load", lambda *arguments, **options: library)
    monkeypatch.setattr(cli.libraries, "submit", lambda shelf_, path, **options: sent.append(pathlib.Path(path)) or
                        {"number": 9, "file": "theorems/0009-x.kab", "url": "u",
                         "state": "prepared" if options.get("dry_run") else "merged"})
    assert cli.main(["submit", "2", "--out", str(out), "--dry-run"]) == 0
    assert sent == [out / "20261207120000-genesis-1-1" / "theorem.kab"] and "  Theorem 7\n" in capsys.readouterr().out
    assert cli.main(["submit", "7", "--out", str(out)]) == 1
    assert "there is no run number 7: the list of unsent runs goes from 1 to 6" in capsys.readouterr().err
    for words, opening in [(["--list"], "runs not yet sent"), (["--list", "unsent", "--page", "2"], "runs not yet sent, newest first (6 to 6"),
                           (["--list", "sent"], "runs already in the library"), (["--list", "all"], "all runs that proved a theorem")]:
        assert cli.main(["submit", "--out", str(out)] + words) == 0
        assert capsys.readouterr().out.startswith(opening), words
    with pytest.raises(SystemExit):
        cli.main(["submit", "--list", "everything"])

    # at a terminal the list waits: Enter for the next page, b to go back, a number to choose, q to leave
    def session(*typed, show="unsent", page=1):
        answers, shown = list(typed), []

        def ask(prompt):
            shown.append(prompt)
            if not answers:
                raise EOFError
            return answers.pop(0)
        return cli.browse(out, held, show, page, ask=ask, say=shown.append), shown
    chosen, shown = session("", "b", "", "6")
    assert chosen == "6"
    assert [line.split(" (")[1][:6] for line in shown if str(line).startswith("runs not yet sent")] == ["1 to 5", "6 to 6", "1 to 5", "6 to 6"]
    assert "[Enter] next five · [number] send that run · [q] quit: " in shown  # the first page
    assert "[b] back · [number] send that run · [q] quit: " in shown  # the last
    assert not any("drash submit NUMBER" in str(line) for line in shown)  # the prompt says it instead
    assert session("q")[0] is None and session("", "")[0] is None and session()[0] is None  # q, Enter at the end, end of input
    chosen, shown = session("9", "zebra", "2")
    assert chosen == "2" and "there is no run number 9; the unsent runs are numbered 1 to 6" in shown
    assert "type a number from the list, Enter, or q" in shown
    chosen, shown = session("1", show="sent")  # nothing to send from here except by the unsent runs' numbers
    assert chosen == "1" and "[number] send that run · [q] quit: " in shown

    # from the command: choose in the list, look once more, and only then is it sent
    monkeypatch.setattr(cli, "_interactive", lambda: True)
    typed = iter(["", "6", "n"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(typed))
    sent.clear()
    assert cli.main(["submit", "--out", str(out), "--list"]) == 0 and sent == []
    told = capsys.readouterr().out
    assert "  Theorem 1\n" in told and "nothing was sent" in told
    typed = iter(["2", "y"])
    assert cli.main(["submit", "--out", str(out), "--list"]) == 0
    assert sent == [out / "20261207120000-genesis-1-1" / "theorem.kab"]
    typed = iter(["q"])
    assert cli.main(["submit", "--out", str(out), "--list", "all"]) == 0 and len(sent) == 1


# -- building on theorems already proved: drash --build-on ---------------------------------------------------------

MERCY = ("-- Title: Mercy and father\n-- Passage: Genesis 1:1\n\n"
         "theorem mercy : hechrachi(חסד) = 72 and hechrachi(אב) = 3\n")
FURTHER = proposal("Mercy, and love beside it", "hechrachi(חסד) = 72 and hechrachi(אהבה) = ?n")
RESTATED = proposal("Mercy again", "hechrachi(אב) = 3 and hechrachi(חסד) = 72")
BUILDING = "Theorems to build on. This study was asked to build on these theorems. Each is already proved."


def written(folder, text=MERCY, name="mercy.kab"):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text(text, encoding="utf-8")
    return path


def test_a_theorem_to_build_on_is_an_entry_of_the_library_or_a_file(tmp_path):
    held = a_shelf(("Heaven and earth", 'hechrachi(torah("Genesis 1:1")) = 2701'),
                   ("Israel", 'permutation(ישראל,"לי ראש") and permutation(ישראל, "שיר אל")'))
    held["contents"][1]["file"] = "theorems/0002-israel-rearranged.kab"
    mine = written(tmp_path)
    found = lemmas.resolve(["2", "masorah/0002-israel-rearranged", "0001-x", str(mine)], held, "masorah", "https://masorah.dev")
    assert [lemma["label"] for lemma in found] == ["masorah 0002", "masorah 0001", "mercy.kab"]  # one named twice, once
    assert found[0] == {"given": "2", "label": "masorah 0002", "title": "Israel", "passage": "Genesis 1:1",
                        "import": "masorah/0002-israel-rearranged", "prefix": "israel_rearranged",
                        "url": "https://masorah.dev/0002-israel-rearranged.html", "local": False,
                        "theorems": [{"name": "t", "statement": 'permutation(ישראל, "לי ראש") and permutation(ישראל, "שיר אל")'}]}
    assert found[2] == {"given": str(mine), "label": "mercy.kab", "title": "Mercy and father", "passage": "Genesis 1:1",
                        "import": str(mine.resolve()), "prefix": "mercy", "url": "", "local": True,
                        "theorems": [{"name": "mercy", "statement": "hechrachi(חסד) = 72 and hechrachi(אב) = 3"}]}
    assert lemmas.import_line(found[0]) == 'import "masorah/0002-israel-rearranged"'
    assert lemmas.import_line(found[2]) == f'import "{mine.resolve()}"'
    assert lemmas.listing(found[1:]) == ('- masorah 0001: Heaven and earth [Genesis 1:1]\n'
                                         '    states: hechrachi(torah("Genesis 1:1")) = 2701\n'
                                         '- mercy.kab: Mercy and father [Genesis 1:1]\n'
                                         '    states: hechrachi(חסד) = 72 and hechrachi(אב) = 3\n'
                                         '      part 1: hechrachi(חסד) = 72\n'
                                         '      part 2: hechrachi(אב) = 3')
    assert lemmas.parts(found[2:]) == {"hechrachi(חסד) = 72": "mercy.kab (Mercy and father)",
                                       "hechrachi(אב) = 3": "mercy.kab (Mercy and father)"}
    # two files of the same name: the second is cited by a name of its own
    twin = written(tmp_path / "other", "theorem love : hechrachi(אהבה) = 13\n")
    both = lemmas.resolve([str(mine), str(twin)])
    assert [lemma["prefix"] for lemma in both] == ["mercy", "lemma2"] and both[1]["title"] == "mercy"
    assert lemmas.import_line(both[1]) == f'import "{twin.resolve()}" as lemma2'
    assert lemmas.resolve(None) == [] and lemmas.resolve([]) == []
    # what cannot be built on is refused, with why, before anything is asked of the model
    for given, manifest, why in (
            ("9", held, "the library masorah has no such entry; it has entries 1 to 2"),
            ("2", None, "the library masorah is needed to find it, and it could not be read"),
            (str(tmp_path / "nope.kab"), held, "cannot read it"),
            (str(written(tmp_path, "theorem wrong : hechrachi(חסד) = 73\n", "wrong.kab")), None, "the kernel does not prove wrong"),
            (str(written(tmp_path, "def x := חסד\ntheorem t : hechrachi(x) = 72\n", "defs.kab")), None,
             "makes definitions of its own"),
            (str(written(tmp_path, "theorem t : hechrachi(חסד = 72\n", "broken.kab")), None, "line 1")):
        with pytest.raises(lemmas.LemmaError, match=re.escape(why)):
            lemmas.resolve([given], manifest)


def test_a_proof_cites_what_it_restates_and_the_kernel_checks_it(tmp_path):
    mine = written(tmp_path)
    found = lemmas.resolve([str(mine)])
    held = lemmas.parts(found)
    proved = prove("hechrachi(חסד) = 72 and hechrachi(אהבה) = ?n", held, found)
    assert proved["proved"] and proved["statement"] == "hechrachi(חסד) = 72 and hechrachi(אהבה) = 13"
    assert proved["proof"] == "split(part(mercy.mercy, 1), decide)"
    assert proved["imports"] == [f'import "{mine.resolve()}"'] and proved["cites"] == ["mercy.kab"]
    assert proved["certificate"]["proved"] and proved["certificate"]["uses"] == ["mercy.mercy"]
    assert "This is part 1 of the theorem “mercy.mercy”, established earlier" in proved["readable"]
    # the whole of it, in brackets as a model may well write it: cited whole where remez keeps the brackets
    # (after 0.6.3), and part by part where it does not
    whole = prove("(hechrachi(חסד) = 72 and hechrachi(אב) = 3) and hechrachi(אהבה) = 13", held, found)
    assert whole["proved"] and whole["cites"] == ["mercy.kab"]
    assert whole["proof"] in ("split(mercy.mercy, decide)", "split(part(mercy.mercy, 1), part(mercy.mercy, 2), decide)")
    # a goal that says nothing more than the earlier theorem proves nothing new
    again = prove("hechrachi(אב) = 3 and hechrachi(חסד) = 72", held, found)
    assert not again["proved"] and again["repeats"] == "mercy.kab (Mercy and father)"
    # a theorem that restates nothing is proved as it always was, and cites nothing
    for apart in (prove("hechrachi(אהבה) = 13", held, found), prove("hechrachi(אהבה) = 13")):
        assert apart["proved"] and apart["proof"] == "decide" and apart["imports"] == [] and apart["cites"] == []
    # a theorem of one claim is cited whole; the rewriting alone proves nothing, the kernel's check does
    one = lemmas.resolve([str(written(tmp_path, "theorem love : hechrachi(אהבה) = 13\n", "one.kab"))])
    claim = "hechrachi(אהבה) = 13 and hechrachi(אחד) = 13"
    proof, cited = lemmas.cite(claim, "decide", one)
    assert proof == "split(one.love, decide)" and cited == one and lemmas.check(claim, proof, cited).proved
    assert not lemmas.check("hechrachi(אהבה) = 14 and hechrachi(אחד) = 13", proof, cited).proved
    assert lemmas.cite("hechrachi(אחד) = 13", "decide", one) == ("decide", [])
    assert lemmas.flat("split(split(decide, witness(4, decide)), decide)") == "split(decide, witness(4, decide), decide)"
    # remez up to 0.6.3 writes "(P and Q) and R" without its brackets; the proof is then flattened to fit
    bracketed = prove("(permutation(שכם, שמך) and hechrachi(אחד) = 13) and hechrachi(אהבה) = 13")
    assert bracketed["proved"] and bracketed["proof"] in ("split(witness([1, 3, 2], decide), decide, decide)",
                                                          "split(split(witness([1, 3, 2], decide), decide), decide)")


def test_a_study_builds_on_the_theorems_it_is_pointed_at(tmp_path):
    mine = written(tmp_path)
    found = lemmas.resolve([str(mine)])
    llm = Scripted(propose=[{"candidates": [RESTATED, FURTHER]}], judge=[judged({"a1": 9, "a2": 5})], exegesis=[EXEGESIS])
    said = []
    result = generate("Genesis 1:1", llm, Settings(rounds=0, explore=2), log=said.append, build_on=found)
    told = {call["stage"]: call for call in llm.asked}
    for stage in ("explore", "propose", "judge"):  # every stage is shown them, and told what to do with them
        assert BUILDING in told[stage]["user"] and "- mercy.kab: Mercy and father [Genesis 1:1]" in told[stage]["user"]
        assert "      part 1: hechrachi(חסד) = 72" in told[stage]["user"]
    assert "Look for what could carry them further" in told["explore"]["user"]
    assert "spelled exactly as above and joined by 'and' to what is new, with no brackets round it" in told["propose"]["user"]
    assert "A proposal that has nothing to do with any of them should score low." in told["judge"]["user"]
    assert "building on: mercy.kab (Mercy and father)" in said and "  the proof cites mercy.kab" in said
    # the better-scored proposal only restates the earlier theorem, so it is never attempted
    assert [(c.id, c.status) for c in result.candidates] == [("a2", "proved"), ("a1", "in library")]
    assert result.candidates[1].outcome == "already in the library as mercy.kab (Mercy and father)"
    assert result.theorem["proof"] == "split(part(mercy.mercy, 1), decide)" and result.theorem["cites"] == ["mercy.kab"]
    assert result.building == [{**found[0], "cited": True}]
    assert "This study was asked to build on these theorems, which were proved before it" in told["exegesis"]["user"]
    assert "The proof cites mercy.kab: the new theorem rests on what was proved there" in told["exegesis"]["user"]
    page = report.markdown(result)
    assert f'```\nimport "{mine.resolve()}"\ntheorem : hechrachi(חסד) = 72 and hechrachi(אהבה) = 13\n' in page
    assert "The proof cites mercy.kab, Mercy and father. Those parts are taken from the earlier proofs" in page
    assert "- Builds on: mercy.kab, Mercy and father (cited in the proof)\n" in page
    # the theorem's file imports what it cites, and the kernel proves it from that file alone
    kept = report.theorem_file(result)
    assert f'\n\nimport "{mine.resolve()}"\n\ntheorem mercy_and_love_beside_it : ' in kept
    checked = remez.check_source(kept)
    assert [c.proved for c in checked] == [True] and checked[0].uses == ["mercy.mercy"]
    folder = report.save(result, tmp_path / "runs")
    assert json.loads((folder / "run.json").read_text(encoding="utf-8"))["building"][0]["cited"] is True

    # an entry of the library is shown apart from the ones to steer clear of, and a theorem may leave it uncited
    held = a_shelf(("Heaven and earth", 'hechrachi(torah("Genesis 1:1")) = 2701'), ("Mercy", "hechrachi(חסד) = 72"))
    entry = lemmas.resolve(["1"], held, "masorah", "https://masorah.dev")
    llm = Scripted(propose=[{"candidates": [proposal("Love", "hechrachi(אהבה) = 13")]}], judge=[judged({"a1": 5})],
                   exegesis=[EXEGESIS])
    result = generate("Genesis 1:1", llm, Settings(rounds=0), library=held, build_on=entry)
    propose = llm.asked[0]["user"]
    assert "- masorah 0001: Heaven and earth [Genesis 1:1]" in propose and "- 0002 Mercy [Genesis 1:1]" in propose
    assert "- 0001 Heaven and earth" not in propose  # not among those it is told not to propose again
    assert result.theorem["cites"] == [] and result.theorem["imports"] == [] and result.building[0]["cited"] is False
    assert "The proof does not cite them." in llm.asked[-1]["user"]
    page = report.markdown(result)
    assert ("- Builds on: [masorah 0001, Heaven and earth](https://masorah.dev/0001-x.html) (not cited in the proof)\n"
            in page) and "The proof cites" not in page and "import" not in report.theorem_file(result)

    # and a study that is pointed at nothing says nothing of any of this
    result, llm = run([TRUE], {"a1": 9})
    assert not any(BUILDING in call["user"] for call in llm.asked) and result.building == []
    assert "- Builds on:" not in report.markdown(result)


def test_the_command_line_builds_on_theorems_alone_or_with_a_passage(tmp_path, monkeypatch, capsys):
    mine = written(tmp_path)
    out = tmp_path / "runs"
    script = dict(propose=[{"candidates": [FURTHER]}], judge=[judged({"a1": 7})], exegesis=[EXEGESIS])
    monkeypatch.setattr(cli, "Claude", lambda: Scripted(**script))
    # alone: the study reads the passage the theorem is about
    assert cli.main(["--build-on", str(mine), "--rounds", "0", "--no-explore", "--out", str(out)]) == 0
    said = capsys.readouterr()
    assert "Genesis 1:1: 1 verses" in said.err and "building on: mercy.kab (Mercy and father)" in said.err
    assert "- Builds on: mercy.kab, Mercy and father (cited in the proof)" in said.out
    # with a passage of its own, that passage is read
    monkeypatch.setattr(cli, "Claude", lambda: Scripted(**script))
    assert cli.main(["Genesis 1:2", "--build-on", str(mine), "--rounds", "0", "--no-explore", "--out", str(out), "--quiet"]) == 0
    # theorems that name no passage: the whole Torah, the model choosing what to read with the theorems before it
    bare = written(tmp_path, "theorem love : hechrachi(אהבה) = 13\n", "love.kab")
    asked = Scripted(focus=[{"passages": [{"ref": "Genesis 22:1-3", "reason": "love"}], "terms": []}],
                     propose=[{"candidates": [TRUE]}], judge=[judged({"a1": 7})], exegesis=[EXEGESIS])
    monkeypatch.setattr(cli, "Claude", lambda: asked)
    assert cli.main(["--build-on", str(bare), "--rounds", "0", "--no-explore", "--out", str(out), "--quiet"]) == 0
    assert asked.asked[0]["stage"] == "focus" and BUILDING in asked.asked[0]["user"]
    assert "Choose passages where they can be carried further." in asked.asked[0]["user"]
    capsys.readouterr()
    # one that cannot be found stops the run before the model is asked anything
    assert cli.main(["Genesis 1:1", "--build-on", "3", "--out", str(out)]) == 1
    assert "error: --build-on 3: the library masorah is needed to find it, and it could not be read" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        cli.main([])
    assert "theorems to --build-on" in capsys.readouterr().err

    # a proof that cites a file of one's own cannot go to the library, which does not hold that file
    monkeypatch.setattr(cli.libraries, "submit", lambda *arguments, **options: pytest.fail("nothing should be sent"))
    citing = next(folder for folder in sorted(out.iterdir()) if "genesis-1-1" in folder.name)
    assert cli.main(["submit", str(citing)]) == 1
    assert f"this theorem's proof cites {mine.resolve()}, which is not in masorah" in capsys.readouterr().err
