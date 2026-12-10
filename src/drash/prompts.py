"""What the model is told at each stage.

The system prompts are fixed text (the claim-language guide is generated from
the library, in a fixed order), so they are cached across the calls of a run.
Everything that varies goes in the user message.
"""
from __future__ import annotations

import functools
import json

from remez import proving

KINDS = ["tzeruf", "temurah", "gematria", "notarikon", "vowels", "mixed"]

# -- schemas ------------------------------------------------------------------

def _object(properties: dict) -> dict:
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


_STRING = {"type": "string"}
_SCORE = {"type": "integer", "enum": [1, 2, 3, 4, 5]}

CANDIDATE = _object({
    "title": {**_STRING, "description": "A short name for the theorem."},
    "goal": {**_STRING, "description": "The claim in the formal language. It may contain ?holes."},
    "statement": {**_STRING, "description": "The same claim in one plain English sentence."},
    "motivation": {**_STRING, "description": "Two to four sentences: why this is worth investigating theologically."},
    "passage": {**_STRING, "description": "The verse or verses it is about, as a reference."},
    "kind": {"type": "string", "enum": KINDS},
})
CANDIDATES = _object({"candidates": {"type": "array", "items": CANDIDATE}})

FOCUS = _object({"passages": {"type": "array", "items": _object({
    "ref": {**_STRING, "description": "A reference inside the segment, at most about 40 verses."},
    "reason": {**_STRING, "description": "One sentence: why this passage."}})}})

JUDGEMENT = _object({
    "id": _STRING,
    "theological_interest": _SCORE, "groundedness": _SCORE, "specificity": _SCORE,
    "formal_soundness": _SCORE, "robustness": _SCORE,
    "critique": {**_STRING, "description": "Two or three sentences: the main strength and the main weakness."},
    "suggestion": {**_STRING, "description": "One concrete change that would make it better, or 'keep as is'."},
})
JUDGEMENTS = _object({"judgements": {"type": "array", "items": JUDGEMENT}})

EXEGESIS = _object({
    "exegesis": {**_STRING, "description": "The reflection itself, at most 150 words."},
    "what_was_shown": {**_STRING, "description": "One sentence: exactly what the proof establishes, and no more."},
})

#: How much each of the judge's scores counts toward a candidate's overall score.
WEIGHTS = {"theological_interest": 0.35, "formal_soundness": 0.20, "groundedness": 0.15,
           "specificity": 0.15, "robustness": 0.15}

# -- the claim language, as the model needs to know it -------------------------

@functools.lru_cache(maxsize=1)
def language_guide() -> str:
    words = proving.vocabulary()
    lines = ["# The formal language", "",
             "A claim is written in a small formal language and checked by a proof kernel. The kernel computes "
             "letter operations exactly; it never takes a claim on trust.", "",
             "## Texts and values",
             '- A Hebrew word is written bare: חסד. Several words go in quotes: "אל מלך נאמן". Consonants only, no vowels.',
             '- A place in the Torah: torah("Genesis 1:1"), torah("Exodus 14:19-21"), torah("Leviticus 19"), torah("Deuteronomy").',
             "- Numbers are written plainly: 72. Lists: [2, 3, 1]. Arithmetic on numbers: + - *.",
             "- word(x, n) is the n-th word of a text; verse(x, n) its n-th verse; length(x) its number of letters.", "",
             "## Functions", "A setting is written name=value after the text, e.g. shemi(יהוה, milui=yod).", ""]
    for family in ("structure", "tzeruf", "temurah", "gematria", "notarikon", "vowels"):
        lines.append(f"### {family}")
        for f in (f for f in words["functions"] if f["family"] == family):
            settings = ", ".join(s["name"] + "=" + ("…" if s["required"] else json.dumps(s["default"]).strip('"'))
                                 + (f" ({'|'.join(s['choices'])})" if s["choices"] else "") for s in f["settings"])
            takes = ", ".join("text" if kind == "written" else kind for kind in f["takes"])
            returns = "text" if f["returns"] == "written" else f["returns"]
            lines.append(f"- {f['name']}({takes}{', ' + settings if settings and takes else settings}) → {returns}. {f['doc']}")
        lines.append("")
    lines += ["## Claims",
              "- Compare two terms: =, !=, <, <=, >, >=.",
              "- Join claims: and, or, not.",
              "- Range over a list: exists x in LIST, CLAIM   and   forall x in LIST, CLAIM.",
              "  Lists: a..b, [x, y], words(text), verses(text), orders(n), reckonings, tables.",
              *[f"- {claim['doc']}" for claim in words["claims"]], "",
              "## Holes: asking the prover to find something",
              "Write ?name where something is to be found, and the prover fills it in:",
              '- a word:      hechrachi(?x) = 248 and occurs(?x, torah("Genesis"))',
              "- a number:    hechrachi(אברהם) = ?n",
              "- a setting:   wheel(אב, offset=?k) = תש",
              "- a function:  ?f(יהוה) = מצפץ      (some single operation that does this)",
              "The same hole used twice means the same thing both times: ?f(ענג) = ?f(נגע).",
              "A word hole is filled only with single words that occur in the text named by occurs(?x, …), "
              "or anywhere in the Torah if there is none.",
              "A hole can be filled by the very word you started from, which shows nothing. Rule that out in "
              "the goal: mishkal(אברהם, ?x) and ?x != אברהם.", "",
              "## What makes a claim provable",
              "- A claim with no holes is proved only if it is exactly true. Take numbers from the study sheet; "
              "do not compute them yourself. If you are not sure of a value, leave a hole for it.",
              "- Text equality is exact spelling. Results are written with final letters (ך ם ן ף ץ) at the end "
              "of a word and nowhere else, so write expected results that way.",
              "- A claim about every word or verse of a long text is checked case by case and is fine.",
              "- The prover cannot search for whole phrases, only single words; and it cannot fill a hole "
              "inside arithmetic."]
    return "\n".join(lines)


_EXAMPLES = """## Examples of well-formed goals
- mishkal(אברהם, במדבר)
- permutation(ענג, נגע) and hechrachi(ענג) = 123
- initials("אל מלך נאמן") = אמן
- hechrachi(torah("Genesis 1:1")) = ?n
- mishkal(אברהם, ?x) and ?x != אברהם and occurs(?x, torah("Numbers"))
- hechrachi(?x) = hechrachi(word(torah("Genesis 1:1"), 3)) and ?x != אלהים and occurs(?x, torah("Genesis 1"))
- exists k in 0..21, wheel(word(torah("Genesis 1:1"), 1), offset=k) = ?x
- ?f(word(torah("Exodus 3:14"), 5)) = hechrachi(יהוה)
- forall v in verses(torah("Exodus 14:19-21")), length(v) = 72
- not occurs(ענג, torah("Torah"))"""

# -- system prompts ------------------------------------------------------------

@functools.lru_cache(maxsize=1)
def proposer_system() -> str:
    return f"""You are helping with a study of the Torah by the letter methods of R. Moshe Cordovero (the Ramak): \
tzeruf (rearranging letters), temurah (exchanging letters by a table), gematria (the value of a spelling), and \
notarikon (reading letters by position). Your part is to propose theorems: precise claims about a passage that \
would be theologically interesting to investigate.

Each theorem you propose will later be handed to a prover and a proof kernel. So a proposal has two halves that \
must fit together: a formal goal the machine can check, and a reason a reader of the Torah would care whether it \
holds. A proposal with a striking reason and an ill-formed goal is useless; so is a valid goal about nothing.

What makes a good proposal:
- It grows out of this passage: its key words, its names, its repetitions, its place in the story.
- It is specific. It names the words and the operation, and its truth is not obvious in advance.
- It favours the stronger relations. The Ramak ranks rearrangement above substitution, and substitution above \
equal number; equal value with equal length (mishkal) above equal value alone. A chain of several operations \
that ends in a small reduced number can be found between almost any two words, and shows little.
- It is honest about what is not yet known. Where you do not know a value, leave a hole and let the prover find \
it. An open question ("which word of this chapter shares the value of this name?") is a fine theorem to propose.
- The set as a whole is varied: different verses, different families of operation, different kinds of question.

Write the motivation as a thoughtful reader would, drawing on the plain sense of the passage and on the \
tradition where it is relevant. Do not claim in the motivation that the theorem is true; that is for the kernel.

{language_guide()}

{_EXAMPLES}"""


JUDGE_SYSTEM = f"""You are the judge in a study of the Torah by the letter methods of R. Moshe Cordovero. Another \
writer has proposed theorems about a passage. Each has a formal goal, which a proof kernel will later check, and \
a motivation. Score each proposal so that the best one to investigate can be chosen and the others improved.

Score each from 1 (poor) to 5 (excellent) on:
- theological_interest: would establishing it tell a serious reader something about the passage, its themes, or \
its place in the tradition? Mere numerical curiosity scores low.
- groundedness: does it arise from this passage's own words and concerns, and is the motivation accurate about \
the text and the tradition?
- specificity: is it a definite, non-trivial claim whose truth is not obvious in advance? A claim that would \
hold of any text, or that restates a definition, scores low.
- formal_soundness: is the goal well formed in the language below, does it say what the plain statement says, \
and can a prover plausibly settle it? If the notes say the goal does not parse, this is 1.
- robustness: if it holds, is it more than a coincidence? Rearrangement and exact equality of text are strong; \
equal value with equal length is moderate; equal value alone is weak; reduced values and long chains of \
operations are very weak. A hole that many words could fill is weak unless the set itself is the point.

Be exacting. Most proposals should not score 5 on anything. In the critique say what is best and what is \
weakest; in the suggestion give one concrete change. You are not asked whether the theorem is true: do not \
compute values to settle it, and do not reward or punish a proposal for your guess about the outcome.

{language_guide()}"""


EXEGESIS_SYSTEM = """You write brief reflections on results in the study of the Torah by the letter methods of \
R. Moshe Cordovero. You are given a passage, a theorem about it that a proof kernel has checked, the proof in \
plain words, and what the result depends on.

Write a short reflection, at most 150 words, on what this result might mean religiously and spiritually. Write \
as a careful teacher would: grounded in the passage and the tradition, modest about what a letter operation can \
show, and clear about the difference between what was computed and what is interpretation. Do not overstate. If \
the result depends on a choice (a spelling, a convention, an edition of the text), or if many words share the \
relation, let that temper what you say. Do not restate the proof; the reader has it.

Then, separately, say in one sentence exactly what the proof establishes and no more."""


FOCUS_SYSTEM = """You are helping with a study of the Torah by the letter methods of R. Moshe Cordovero. The \
segment to be studied is too long to read closely in one sitting. You are shown an outline, one line per \
chapter. Choose up to three passages, each at most about 40 verses, that you judge most promising for finding \
theologically interesting theorems about letters, names and numbers: places where a name is given or changed, a \
key term is repeated, or the text itself draws attention to its wording. Prefer passages from different parts \
of the segment."""

# -- user messages --------------------------------------------------------------

def reading(passage) -> str:
    if passage.whole:
        return f"The passage is {passage.reference}.\n\nStudy sheet (words with their ordinary values):\n\n{passage.sheet}"
    return (f"The segment under study is {passage.reference} ({passage.verses:,} verses). It is too long to read "
            f"whole, so these passages from it were chosen for close reading: {', '.join(passage.reading)}. "
            f"Theorems may be about those passages, and may also refer to any other part of the segment by "
            f"reference.\n\nStudy sheet (words with their ordinary values):\n\n{passage.sheet}")


def propose(passage, count: int) -> str:
    return f"{reading(passage)}\n\nPropose {count} theorems about it."


def focus(passage) -> str:
    return (f"The segment is {passage.reference}: {passage.verses:,} verses, {passage.letters:,} letters.\n\n"
            f"Outline:\n\n{passage.outline}\n\nChoose the passages to read closely.")


def _proposal(candidate) -> str:
    lines = [f"[{candidate.id}] {candidate.title}", f"  goal: {candidate.goal}", f"  in plain words: {candidate.statement}",
             f"  about: {candidate.passage}   kind: {candidate.kind}", f"  motivation: {candidate.motivation}"]
    if candidate.problems:
        lines.append("  NOTE FROM THE PARSER: " + "; ".join(candidate.problems))
    return "\n".join(lines)


def judge(passage, candidates: list) -> str:
    return (f"{reading(passage)}\n\nThe proposals:\n\n" + "\n\n".join(_proposal(c) for c in candidates)
            + "\n\nJudge every proposal, using its id.")


def refine(passage, candidates: list, count: int) -> str:
    reviewed = []
    for c in candidates:
        scores = ", ".join(f"{name.replace('_', ' ')} {value}" for name, value in (c.scores or {}).items())
        reviewed.append(f"{_proposal(c)}\n  scores: {scores}   overall {c.overall:.2f}\n  critique: {c.critique}"
                        f"\n  suggestion: {c.suggestion}")
    return (f"{reading(passage)}\n\nYour earlier proposals, with a judge's scores (1 to 5) and comments:\n\n"
            + "\n\n".join(reviewed)
            + f"\n\nNow give an improved set of {count} theorems. Keep a proposal that is already strong, word for "
              f"word. Repair one that has a fixable flaw, especially a goal the parser rejected. Replace one "
              f"that is weak at the root with something better. The aim is a set whose best member is as good "
              f"as it can be.")


def exegesis(passage, candidate, theorem: dict) -> str:
    extra = []
    if theorem.get("filled"):
        extra.append("The prover filled in: " + ", ".join(f"{hole} = {value}" for hole, value in theorem["filled"].items()))
    if theorem.get("solutions", 1) > 1:
        extra.append(f"In all, {theorem['solutions']}{'' if theorem.get('complete', True) else ' or more'} different "
                     "fillings make the claim true; this is one of them.")
    extra += theorem.get("notes", [])
    return (f"The passage: {candidate.passage} (within {passage.reference}).\n\n"
            f"The theorem, as proposed: {candidate.title}. {candidate.statement}\n"
            f"Why it was proposed: {candidate.motivation}\n\n"
            f"The theorem as proved (formal): {theorem['statement']}\n\n"
            f"The proof in plain words:\n{theorem['readable']}\n\n"
            + ("\n".join(extra) + "\n\n" if extra else "")
            + "Write the reflection.")
