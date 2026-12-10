"""The pipeline, exercised with a scripted stand-in for the model: no network, no cost."""
import json

import remez
import pytest

from drash import cli, passage, prompts, report
from drash.llm import Usage
from drash.pipeline import Settings, generate, prove, rank, syntax_problems


class Scripted:
    """Answers each stage from a script, and remembers what it was asked."""

    def __init__(self, **script):
        self.script = {stage: list(replies) for stage, replies in script.items()}
        self.asked = []
        self.usage = Usage()

    def ask(self, stage, system, user, schema, *, model, effort):
        self.asked.append({"stage": stage, "system": system, "user": user, "schema": schema, "model": model})
        return self.script[stage].pop(0)

    def stages(self):
        return [call["stage"] for call in self.asked]


def proposal(title, goal, kind="gematria"):
    return {"title": title, "goal": goal, "statement": f"{title} in plain words.", "motivation": f"Why {title} matters.",
            "passage": "Genesis 1:1", "kind": kind}


def judged(scores_by_id):
    return {"judgements": [{"id": cid, "theological_interest": s, "groundedness": s, "specificity": s,
                            "formal_soundness": s, "robustness": s, "critique": f"critique of {cid}",
                            "suggestion": f"suggestion for {cid}"} for cid, s in scores_by_id.items()]}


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
    for expected in ["## The theorem: Heaven and earth", "theorem : hechrachi(torah(\"Genesis 1:1\")) = 2701",
                     "Checked by the proof kernel", "Written by an AI model", "A short reflection.",
                     "**What was shown, and no more:** That two numbers are equal.", "goal did not parse"]:
        assert expected in text, expected


def test_a_theorem_that_fails_gives_way_to_the_next_best():
    result, llm = run([FALSE, TRUE], {"a1": 5, "a2": 3})
    assert [(c.id, c.status) for c in result.candidates] == [("a1", "not proved"), ("a2", "proved")]
    assert "the left side is 72, the right side is 73" in result.candidates[0].outcome
    assert "not proved: false" in report.markdown(result)


def test_a_goal_that_does_not_parse_is_never_attempted_whatever_its_score():
    result, _ = run([BROKEN, TRUE], {"a1": 5, "a2": 1})
    assert [c.id for c in result.candidates] == ["a2", "a1"] and result.chosen == "a2"
    assert result.candidates[1].status == "malformed" and "expected" in result.candidates[1].outcome


def test_when_nothing_is_proved_nothing_is_claimed():
    llm = Scripted(propose=[{"candidates": [FALSE, BROKEN]}], judge=[judged({"a1": 4, "a2": 4})])
    result = generate("Genesis 1:1", llm, Settings(rounds=0))
    assert result.theorem is None and result.exegesis is None and llm.stages() == ["propose", "judge"]
    text = report.markdown(result)
    assert "## No theorem was proved" in text and "Nothing is claimed about this passage" in text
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
    assert "NOTE FROM THE PARSER" in refine["user"] and "overall 2.00" in refine["user"]
    assert [len(round_) for round_ in result.history] == [2, 2] and result.history[0][0]["id"] == "a1"
    assert result.chosen == "b1" and result.candidates[0].overall == 5.0


def test_the_judge_sees_parser_notes_but_no_verdicts():
    _, llm = run([FALSE, BROKEN, TRUE], {"a1": 3, "a2": 3, "a3": 3})
    judge = next(call for call in llm.asked if call["stage"] == "judge")
    assert "NOTE FROM THE PARSER" in judge["user"]  # that a goal is malformed is fair to tell
    assert "the left side is 72" not in judge["user"]  # whether a goal is true is not
    assert "You are not asked whether the theorem is true" in judge["system"]


def test_scores_are_weighted_and_unjudged_proposals_rank_last():
    llm = Scripted(propose=[{"candidates": [TRUE, TRUE]}], exegesis=[EXEGESIS], judge=[{"judgements": [
        {"id": "a2", "theological_interest": 5, "groundedness": 1, "specificity": 1, "formal_soundness": 1,
         "robustness": 1, "critique": "c", "suggestion": "s"}]}])
    result = generate("Genesis 1:1", llm, Settings(rounds=0))
    assert result.candidates[0].id == "a2" and result.candidates[0].overall == pytest.approx(2.4)
    assert result.candidates[1].overall == 0 and result.candidates[1].critique == "(not judged)"
    assert sum(prompts.WEIGHTS.values()) == pytest.approx(1.0)


# -- long segments -----------------------------------------------------------------------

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
    assert "The model read these passages closely: Genesis 17:1-8" in report.markdown(result)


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
    assert certificate.proved and certificate.name == "abraham_s_peers"
    saved = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    assert saved["chosen"] == "a1" and saved["candidates"][0]["scores"]["robustness"] == 4
    assert saved["text"]["edition"].startswith("UXLC") and saved["settings"]["rounds"] == 0


def test_command_line(tmp_path, monkeypatch, capsys):
    script = dict(propose=[{"candidates": [TRUE]}], judge=[judged({"a1": 4})], exegesis=[EXEGESIS])
    monkeypatch.setattr(cli, "Claude", lambda: Scripted(**script))
    assert cli.main(["Genesis 1:1", "--rounds", "0", "--out", str(tmp_path)]) == 0
    out = capsys.readouterr()
    assert "## The theorem: Heaven and earth" in out.out and "attempting to prove: Heaven and earth" in out.err
    assert len(list(tmp_path.iterdir())) == 1
    monkeypatch.setattr(cli, "Claude", lambda: Scripted(propose=[{"candidates": [FALSE]}], judge=[judged({"a1": 4})]))
    assert cli.main(["Genesis 1:1", "--rounds", "0", "--out", str(tmp_path), "--quiet"]) == 2  # nothing proved
    assert cli.main(["Psalms 1", "--out", str(tmp_path)]) == 1  # not in the Torah
    assert "unknown book" in capsys.readouterr().err
    assert rank([]) == []
