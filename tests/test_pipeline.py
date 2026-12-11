"""The pipeline, exercised with a scripted stand-in for the model: no network, no cost."""
import json

import remez
import pytest

from drash import cli, passage, prompts, report, shelf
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

    def explore(self, stage, system, user, tools, run_tool, *, model, effort, limit):
        """Makes the scripted tool calls (for real, up to the limit) and returns the scripted notes."""
        self.asked.append({"stage": stage, "system": system, "user": user, "tools": tools, "model": model, "limit": limit})
        scripted = self.script[stage].pop(0) if self.script.get(stage) else {"calls": [], "notes": ""}
        calls = [{"tool": name, "input": arguments, "result": run_tool(name, arguments)}
                 for name, arguments in scripted["calls"][:limit]]
        return {"notes": scripted["notes"], "calls": calls}

    def stages(self):
        return [call["stage"] for call in self.asked]


def proposal(title, goal, kind="gematria", standing="new", source=""):
    return {"title": title, "goal": goal, "statement": f"{title} in plain words.", "motivation": f"Why {title} matters.",
            "passage": "Genesis 1:1", "kind": kind, "standing": standing, "source": source}


def judged(scores_by_id, novelty=None, substance=None, unfaithful=()):
    return {"judgements": [{"id": cid, "interest": s, "substance": (substance or {}).get(cid, s),
                            "novelty": (novelty or {}).get(cid, s), "faithful": cid not in unfaithful,
                            "critique": f"critique of {cid}", "suggestion": f"suggestion for {cid}"}
                           for cid, s in scores_by_id.items()]}


REAL_LOAD = shelf.load


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """The command line fetches the shared library; in tests there is none unless a test supplies one."""
    monkeypatch.setattr(shelf, "load", lambda *arguments, **options: None)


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
    assert "NOTE FROM THE PARSER" in refine["user"] and "overall 2.00" in refine["user"]
    assert [len(round_) for round_ in result.history] == [2, 2] and result.history[0][0]["id"] == "a1"
    assert result.chosen == "b1" and result.candidates[0].overall == 5.0


def test_the_judge_sees_parser_notes_but_no_verdicts():
    _, llm = run([FALSE, BROKEN, TRUE], {"a1": 3, "a2": 3, "a3": 3})
    judge = next(call for call in llm.asked if call["stage"] == "judge")
    assert "NOTE FROM THE PARSER" in judge["user"]  # that a goal is malformed is fair to tell
    assert "the left side is 72" not in judge["user"]  # whether a goal is true is not
    assert "You are not asked whether the theorem is true" in judge["system"]
    assert "not a Torah scholar" in judge["system"] and "not a Torah scholar" in prompts.proposer_system()
    assert "not a Torah scholar" in prompts.EXEGESIS_SYSTEM
    assert "Do not add caveats" in prompts.EXEGESIS_SYSTEM and "modest" not in prompts.EXEGESIS_SYSTEM


def test_scores_are_weighted_and_unjudged_proposals_rank_last():
    llm = Scripted(propose=[{"candidates": [TRUE, TRUE]}], exegesis=[EXEGESIS], judge=[{"judgements": [
        {"id": "a2", "interest": 5, "substance": 1, "novelty": 1, "faithful": True, "critique": "c",
         "suggestion": "s"}]}])
    result = generate("Genesis 1:1", llm, Settings(rounds=0))
    assert result.candidates[0].id == "a2" and result.candidates[0].overall == pytest.approx(2.6)  # 0.40×5 + 0.60×1
    assert result.candidates[0].scores == {"interest": 5, "substance": 1, "novelty": 1}
    assert result.candidates[1].overall == 0 and result.candidates[1].critique == "(not judged)"
    for weights in prompts.WEIGHTS.values():
        assert sum(weights.values()) == pytest.approx(1.0) and set(weights) == set(prompts.WEIGHTS["either"])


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
    assert saved["chosen"] == "a1" and saved["candidates"][0]["scores"]["substance"] == 4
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


def preferring(prefer, novelty):
    llm = Scripted(propose=[{"candidates": [KNOWN, FRESH]}], judge=[judged({"a1": 4, "a2": 3}, novelty)], exegesis=[EXEGESIS])
    return generate("Genesis 17:1-8", llm, Settings(rounds=0, novelty=prefer)), llm


def test_preference_decides_whether_a_new_finding_outranks_a_known_teaching():
    novelty = {"a1": 1, "a2": 4}  # the known one is otherwise stronger, the fresh one is novel
    order = lambda prefer: [c.id for c in preferring(prefer, novelty)[0].candidates]
    assert order("known") == ["a1", "a2"]  # novelty counts for nothing
    assert order("new") == ["a2", "a1"]  # novelty counts for most
    assert order("either") == ["a1", "a2"]
    either = preferring("either", novelty)[0].candidates
    assert either[0].overall == pytest.approx(0.80 * 4 + 0.20 * 1) and either[1].overall == pytest.approx(0.80 * 3 + 0.20 * 4)
    assert preferring("new", novelty)[0].chosen == "a2"
    with pytest.raises(ValueError):
        generate("Genesis 1:1", Scripted(), Settings(novelty="novel"))
    with pytest.raises(ValueError, match="style must be one of deep, simple"):
        generate("Genesis 1:1", Scripted(), Settings(style="plain"))


def test_every_stage_is_told_what_is_wanted_and_what_is_claimed():
    _, llm = preferring("new", {"a1": 1, "a2": 5})
    propose, judge, exegesis = (next(c for c in llm.asked if c["stage"] == stage) for stage in ("propose", "judge", "exegesis"))
    assert "New findings are wanted here" in propose["user"] and "Favour goals with holes" in propose["user"]
    assert "said to be: a known teaching (a midrash, Bereshit Rabbah)" in judge["user"] and "said to be: new" in judge["user"]
    assert "Judge that for yourself" in judge["system"] and "Novelty is not merit" in judge["system"]
    assert "do not invent a source" in propose["system"]
    assert "It is a new connection" in exegesis["user"] and "do not attribute it to the tradition" in exegesis["user"]
    _, llm = preferring("known", {"a1": 1, "a2": 5})
    assert "test teachings already in the tradition" in llm.asked[0]["user"]
    assert "It states a teaching already in the tradition: a midrash, Bereshit Rabbah." in llm.asked[-1]["user"]


def test_the_report_says_whether_the_theorem_is_known_or_new():
    assert "*Known or new.* A known teaching: a midrash, Bereshit Rabbah." in report.markdown(preferring("known", None)[0])
    new = report.markdown(preferring("new", {"a1": 1, "a2": 5})[0])
    assert "*Known or new.* New: the model knows of no earlier source for it." in new and "- Looking for: new findings" in new
    both = report.markdown(preferring("either", None)[0])
    assert "- Looking for: known teachings and new findings alike\n- Style: deep, reaching beyond one word" in both


def test_a_source_is_kept_only_for_a_known_teaching(tmp_path, monkeypatch):
    muddled = proposal("Muddled", "hechrachi(חסד) = 72", standing="new", source="some book")
    llm = Scripted(propose=[{"candidates": [muddled]}], judge=[judged({"a1": 3})], exegesis=[EXEGESIS])
    result = generate("Genesis 1:1", llm, Settings(rounds=0))
    assert (result.candidates[0].standing, result.candidates[0].source) == ("new", "")
    script = dict(propose=[{"candidates": [FRESH]}], judge=[judged({"a1": 4})], exegesis=[EXEGESIS])
    monkeypatch.setattr(cli, "Claude", lambda: Scripted(**script))
    assert cli.main(["Genesis 17:1-8", "--novelty", "new", "--rounds", "0", "--out", str(tmp_path), "--quiet"]) == 0
    saved = json.loads(next(tmp_path.glob("*/run.json")).read_text(encoding="utf-8"))
    assert saved["settings"]["novelty"] == "new" and saved["settings"]["style"] == "deep" and saved["candidates"][0]["scores"]["novelty"] == 4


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
    assert "- Library: masorah, 2 entries consulted so as not to repeat them (signed 2026-12-10T21:06:49Z)" in \
        report.markdown(result)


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


# -- the judge's three scores, and its one yes-or-no ------------------------------------------------------------------

def test_substance_is_scored_and_a_plain_rearrangement_can_lose_to_a_theorem_that_reaches_further():
    plain = proposal("Delight rearranged", "permutation(ענג, נגע)", "tzeruf")
    further = proposal("Seven and twenty-eight",
                       'word_count(torah("Genesis 1:1")) = 7 and length(torah("Genesis 1:1")) = 28', "mixed")
    scores = {"a1": 4, "a2": 4}  # equal in everything else
    llm = Scripted(propose=[{"candidates": [plain, further]}], judge=[judged(scores, substance={"a1": 1, "a2": 5})],
                   exegesis=[EXEGESIS])
    result = generate("Genesis 1:1", llm, Settings(rounds=0))
    assert [c.id for c in result.candidates] == ["a2", "a1"] and result.chosen == "a2"
    assert result.candidates[0].scores == {"interest": 4, "substance": 5, "novelty": 4}
    assert result.candidates[0].overall - result.candidates[1].overall == pytest.approx(0.40 * 4)
    assert prompts.JUDGEMENT["required"] == ["id", "interest", "substance", "novelty", "faithful", "critique", "suggestion"]
    for name in ("- interest:", "- substance:", "- novelty:", "- faithful:"):
        assert name in prompts.JUDGE_SYSTEM
    assert f"At most {prompts.PLAIN_REARRANGEMENTS} of the set may be plain rearrangements" in prompts.proposer_system()
    for line in prompts._EXAMPLES.splitlines():  # every example the model is shown is a goal that parses
        if line.startswith("- "):
            assert syntax_problems(line[2:]) == [], line


def test_a_goal_that_does_not_say_what_its_statement_says_is_ranked_below_those_that_do():
    llm = Scripted(propose=[{"candidates": [TRUE, OPEN]}], refine=[{"candidates": [OPEN]}],
                   judge=[judged({"a1": 5, "a2": 2}, unfaithful={"a1"}), judged({"b1": 3})], exegesis=[EXEGESIS])
    result = generate("Genesis 1:1-3", llm, Settings(rounds=1))
    first_round = result.history[0]
    assert [(c["id"], c["faithful"], c["overall"]) for c in first_round] == [("a1", False, 5.0), ("a2", True, 2.0)]
    refine = next(call["user"] for call in llm.asked if "Your earlier proposals" in call["user"])
    assert refine.count("NOTE FROM THE JUDGE: the goal does not say what the plain statement says.") == 1
    assert "or one the judge says does not match its statement" in refine
    # ranked: the faithful one first whatever the scores; the other can still be tried if that fails
    ranked = rank([c for c in map(lambda d: type("C", (), d)(), first_round)])
    assert [c.id for c in ranked] == ["a2", "a1"]
    llm = Scripted(propose=[{"candidates": [TRUE, OPEN]}], judge=[judged({"a1": 5, "a2": 2}, unfaithful={"a1"})],
                   exegesis=[EXEGESIS])
    assert generate("Genesis 1:1-3", llm, Settings(rounds=0)).chosen == "a2"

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
    assert "kernel_vocabulary" not in names and len(names) == 56  # nor the one that only lists the language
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

    with pytest.raises(ModelRefused, match="declined the explore request \\(cyber\\)"):
        Claude(client=FakeAPI(said(stop="refusal", category="cyber"))).explore(
            "explore", "S", "U", tools, lambda *a: {}, model="m", effort="low", limit=2)
    with pytest.raises(ModelCutOff):
        Claude(client=FakeAPI(said(("t1", "double", {"n": 1}), stop="max_tokens"))).explore(
            "explore", "S", "U", tools, lambda *a: pytest.fail("a cut-off call must not run"), model="m", effort="low",
            limit=2)



# -- style: deep theorems or simple ones -----------------------------------------------------------------------------

def test_the_simple_style_changes_what_is_asked_for_and_how_it_is_weighed():
    plain = proposal("Delight rearranged", "permutation(ענג, נגע)", "tzeruf")
    further = proposal("Seven and twenty-eight",
                       'word_count(torah("Genesis 1:1")) = 7 and length(torah("Genesis 1:1")) = 28', "mixed")
    scores, substance = {"a1": 4, "a2": 3}, {"a1": 1, "a2": 5}  # the plain one is more interesting, the other reaches further

    def study(explore=0, **settings):
        llm = Scripted(explore=[EXPLORED], propose=[{"candidates": [plain, further]}], refine=[{"candidates": [plain]}],
                       judge=[judged(scores, substance=substance), judged({"b1": 4})], exegesis=[EXEGESIS])
        return generate("Genesis 1:1", llm, Settings(rounds=1, explore=explore, **settings)), llm

    deep, asked = study()
    overall = lambda result: {c["id"]: c["overall"] for c in result.history[0]}
    assert overall(deep) == {"a1": pytest.approx(0.4 * 4 + 0.4 * 1 + 0.2 * 4), "a2": pytest.approx(0.4 * 3 + 0.4 * 5 + 0.2 * 3)}
    assert all("Simple theorems are wanted" not in call["user"] and "wants simple theorems" not in call["user"]
               for call in asked.asked)
    assert "- Style: deep, reaching beyond one word against another" in report.markdown(deep)

    simple, asked = study(explore=4, style="simple")
    assert overall(simple) == overall(deep)  # the same scores weigh the same: style does not touch the weights
    # what changes is what is asked for, and that the judge is told to read substance as strength, not reach
    by_stage = {call["stage"]: call["user"] for call in asked.asked if call["stage"] != "judge"}
    judge = next(call["user"] for call in asked.asked if call["stage"] == "judge")
    assert "This study wants simple theorems: one relation between two words or phrases." in judge
    assert "Do not mark a proposal down for being a single relation" in judge
    for stage in ("propose", "refine"):
        assert "Simple theorems are wanted here." in by_stage[stage]
        assert "The limit on plain rearrangements does not apply here" in by_stage[stage]
        assert "Both kinds are welcome here" in by_stage[stage]  # what is said about novelty is still said
    assert "Simple theorems are wanted in this study: single moves that connect two words." in by_stage["explore"]
    assert "prover_link with depth 1" in by_stage["explore"]
    assert "- Looking for: known teachings and new findings alike\n- Style: simple, one relation between two words" in \
        report.markdown(simple)


def test_novelty_and_style_are_set_independently():
    assert prompts.NOVELTY == ("either", "new", "known") == tuple(prompts.WEIGHTS) and prompts.STYLES == ("deep", "simple")
    assert not hasattr(prompts, "weights")  # the weights are WEIGHTS[novelty] and nothing else
    # a run can be both: simple theorems, and new ones; novelty sets the weights whatever the style
    scores, novel = {"a1": 4, "a2": 3}, {"a1": 1, "a2": 5}
    for style in prompts.STYLES:
        llm = Scripted(propose=[{"candidates": [KNOWN, FRESH]}], judge=[judged(scores, novel)], exegesis=[EXEGESIS])
        ranked = generate("Genesis 17:1-8", llm, Settings(rounds=0, novelty="new", style=style)).candidates
        assert [(c.id, c.overall) for c in ranked] == [("a2", pytest.approx(0.30 * 3 + 0.35 * 3 + 0.35 * 5)),
                                                       ("a1", pytest.approx(0.30 * 4 + 0.35 * 4 + 0.35 * 1))]
    llm = Scripted(propose=[{"candidates": [FRESH]}], judge=[judged({"a1": 4})], exegesis=[EXEGESIS])
    result = generate("Genesis 17:1-8", llm, Settings(rounds=0, novelty="new", style="simple"))
    asked = llm.asked[0]["user"]
    assert "New findings are wanted here." in asked and "Simple theorems are wanted here." in asked
    text = report.markdown(result)
    assert "- Looking for: new findings\n- Style: simple, one relation between two words" in text


def test_style_and_novelty_on_the_command_line(tmp_path, monkeypatch, capsys):
    made = []

    def scripted():
        made.append(Scripted(propose=[{"candidates": [TRUE]}], judge=[judged({"a1": 4})], exegesis=[EXEGESIS]))
        return made[-1]
    monkeypatch.setattr(cli, "Claude", scripted)
    assert cli.main(["Genesis 1:1", "--style", "simple", "--novelty", "known", "--rounds", "0", "--out", str(tmp_path),
                     "--quiet"]) == 0
    saved = json.loads(next(tmp_path.iterdir()).joinpath("run.json").read_text())
    assert (saved["settings"]["style"], saved["settings"]["novelty"]) == ("simple", "known")
    asked = made[-1].asked[1]["user"]  # asked[0] is the exploration
    assert "Simple theorems are wanted here." in asked and "test teachings already in the tradition" in asked
    with pytest.raises(SystemExit):
        cli.main(["Genesis 1:1", "--style", "plain"])
    capsys.readouterr()
    with pytest.raises(SystemExit):  # the old option says where it went
        cli.main(["Genesis 1:1", "--prefer", "new"])
    assert "--prefer is now two options: --novelty (either, new, known) and --style (deep, simple)" in capsys.readouterr().err
