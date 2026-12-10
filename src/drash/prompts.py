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
    "statement": {**_STRING, "description": "The same claim in one or two plain English sentences, for a reader who "
                                             "knows no Hebrew: give the meaning of each Hebrew word in passing."},
    "motivation": {**_STRING, "description": "Three to five sentences, in plain language for a general reader: why "
                                              "this is worth investigating theologically."},
    "passage": {**_STRING, "description": "The verse or verses it is about, as a reference."},
    "kind": {"type": "string", "enum": KINDS},
    "standing": {"type": "string", "enum": ["known", "new"],
                 "description": "known: it states or tests a teaching already in the tradition. "
                                "new: you cannot place it in any source."},
    "source": {**_STRING, "description": "For a known teaching, where it comes from, in a few plain words. "
                                         "For a new one, leave this empty."},
})
CANDIDATES = _object({"candidates": {"type": "array", "items": CANDIDATE}})

FOCUS = _object({
    "passages": {"type": "array", "items": _object({
        "ref": {**_STRING, "description": "A reference inside the segment, at most about 40 verses."},
        "reason": {**_STRING, "description": "One sentence: why this passage."}})},
    "terms": {"type": "array", "items": {**_STRING, "description": "One Hebrew word, consonants only."},
              "description": "Up to eight Hebrew words to look up across the whole segment. May be empty."},
})

JUDGEMENT = _object({
    "id": _STRING,
    "theological_interest": _SCORE, "groundedness": _SCORE, "specificity": _SCORE,
    "formal_soundness": _SCORE, "robustness": _SCORE, "novelty": _SCORE,
    "critique": {**_STRING, "description": "Two or three sentences: the main strength and the main weakness."},
    "suggestion": {**_STRING, "description": "One concrete change that would make it better, or 'keep as is'."},
})
JUDGEMENTS = _object({"judgements": {"type": "array", "items": JUDGEMENT}})

EXEGESIS = _object({
    "exegesis": {**_STRING, "description": "The reflection itself, in plain language, at most 200 words."},
    "what_was_shown": {**_STRING, "description": "One plain sentence: what the proof establishes."},
})

PREFERENCES = ("either", "new", "known")

#: How much each of the judge's scores counts toward a candidate's overall score, for each
#: preference between new findings and known teachings.  Each row adds up to 1.
WEIGHTS = {
    "either": {"theological_interest": 0.30, "formal_soundness": 0.20, "novelty": 0.15, "robustness": 0.15,
               "groundedness": 0.10, "specificity": 0.10},
    "new": {"theological_interest": 0.25, "formal_soundness": 0.15, "novelty": 0.30, "robustness": 0.15,
            "groundedness": 0.10, "specificity": 0.05},
    "known": {"theological_interest": 0.35, "formal_soundness": 0.20, "novelty": 0.0, "robustness": 0.15,
              "groundedness": 0.15, "specificity": 0.15},
}

_WANTED = {
    "either": "Both kinds are welcome here: known teachings worth confirming, and new connections.",
    "new": "New findings are wanted here. Most of the theorems should be new: connections you cannot place in any "
           "source, not restatements of familiar teachings. Favour goals with holes, where the prover searches "
           "the text, because a new fact has to be found there and cannot be recalled.",
    "known": "The aim here is to test teachings already in the tradition. Propose theorems that state known "
             "readings precisely, each with its source.",
}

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

Sometimes the study starts from a question a reader has asked. Then every theorem you propose should bear on \
that question: a precise claim about the text whose truth would help answer it or deepen it.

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

Known and new. Some theorems state or test a teaching already in the tradition: a midrash, a commentator's \
remark, a familiar gematria. Others are new: connections you cannot place in any source. Say which each is. For \
a known teaching set standing to "known" and name its source. For a new one set standing to "new" and leave the \
source empty. Be straight about it: do not present a familiar teaching as new, and do not invent a source for \
a new idea. A new theorem is usually best written with a hole, because a new fact has to be found in the text \
by the prover; you cannot recall it.

Who reads the result: the statement and the motivation are printed in a report for a curious general \
reader, someone who is not a Torah scholar and reads no Hebrew. Write both for that reader.
- Say what each Hebrew word means the first time it appears ("אברהם, Abraham").
- Explain any idea the reader may not have met, in a clause: what a midrash is (an early rabbinic \
interpretation), what gematria is (reading a word as the sum of its letters' numbers), who a named sage or \
what a named book is.
- Say briefly what is happening in the passage, so the theorem has a setting.
- Prefer ordinary words to technical ones. If you cite a traditional source, say in a few words what it says, \
and do not lean on the citation alone.
Draw on the plain sense of the passage and on the tradition where it is relevant. Do not claim in the \
motivation that the theorem is true; that is for the kernel.

{language_guide()}

{_EXAMPLES}"""


JUDGE_SYSTEM = f"""You are the judge in a study of the Torah by the letter methods of R. Moshe Cordovero. Another \
writer has proposed theorems about a passage. Each has a formal goal, which a proof kernel will later check, and \
a motivation. Score each proposal so that the best one to investigate can be chosen and the others improved.

Sometimes the proposals were made in answer to a reader's question, which you will be shown. Then judge \
theological interest and groundedness in relation to it: a proposal that does not bear on the question scores \
low on both, however interesting it is otherwise.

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

- novelty: is this a connection not already found in the tradition? 1 restates a well-known teaching; 3 tests \
a known idea in a new way, or extends it; 5 is a connection you cannot place in any source you know. The \
proposer labels each proposal known or new. Judge that for yourself: if a proposal labelled new is in fact a \
familiar teaching, score it low and say so, and if a named source looks invented, say so. Novelty is not merit \
on its own. An unnoticed connection may be unnoticed because it is a coincidence, and robustness is where you \
record that. A proposal carrying a note from the library is already proved and kept by this study: its novelty \
is 1, and the suggestion should point toward something the library does not hold.

The statement and the motivation will be printed for a general reader who is not a Torah scholar and reads \
no Hebrew. If either leaves a Hebrew word untranslated, uses a term without explaining it, or leans on a \
citation without saying what the source says, count that against groundedness and say so in the suggestion.

Be exacting. Most proposals should not score 5 on anything. In the critique say what is best and what is \
weakest; in the suggestion give one concrete change. You are not asked whether the theorem is true: do not \
compute values to settle it, and do not reward or punish a proposal for your guess about the outcome.

{language_guide()}"""


EXEGESIS_SYSTEM = """You write brief reflections on results in the study of the Torah by the letter methods of \
R. Moshe Cordovero, a sixteenth-century kabbalist. You are given a passage, a theorem about it that a proof \
kernel has checked, and the proof in plain words. Sometimes you are also given the question the study set out \
from; then the reflection should speak to that question.

Write a short reflection, at most 200 words, on what this result means religiously and spiritually.

Your reader is curious and intelligent but is not a Torah scholar and reads no Hebrew. Write so that this \
reader can follow every sentence:
- Begin by saying, in a sentence or two, what is happening in the passage.
- Give the meaning of each Hebrew word the first time you use it.
- Explain in a clause any idea the reader may not know: a midrash, gematria, a covenant, who a sage was.
- Use ordinary words and short sentences. Leave out anything that needs a footnote.

Write as a good teacher would to a newcomer: warm and concrete. Present the reading and what it opens up. Do \
not add caveats. Do not assess how strong the evidence is, do not discuss the limits of the method or what the \
check left unexamined, and do not hedge the reflection with qualifications or warnings. The reader has the proof \
beside the reflection and can weigh the argument for themselves. The one thing to hold to is accuracy: say what \
the letters show as what the letters show, and what the tradition teaches as what the tradition teaches. Do \
not restate the proof.

Then, separately, say in one plain sentence what the proof establishes."""


FOCUS_SYSTEM = """You are helping with a study of the Torah by the letter methods of R. Moshe Cordovero. The \
segment to be studied is too long to read closely in one sitting. You are shown an outline, one line per \
chapter, and sometimes a question a reader has asked.

Choose up to three passages, each at most about 40 verses, to read closely. If there is a question, choose the \
passages that bear on it most directly. If there is none, choose those most promising for finding \
theologically interesting theorems about letters, names and numbers: places where a name is given or changed, a \
key term is repeated, or the text itself draws attention to its wording. Prefer passages from different parts \
of the segment.

You may also list up to eight Hebrew words to be looked up across the whole segment: key terms and names whose \
occurrences would help. For each, you will be told how often and where it occurs, and its value. Give single \
words, consonants only."""

# -- user messages --------------------------------------------------------------

def reading(passage) -> str:
    if passage.whole:
        return f"The passage is {passage.reference}.\n\nStudy sheet (words with their ordinary values):\n\n{passage.sheet}"
    return (f"The segment under study is {passage.reference} ({passage.verses:,} verses). It is too long to read "
            f"whole, so these passages from it were chosen for close reading: {', '.join(passage.reading)}. "
            f"Theorems may be about those passages, and may also refer to any other part of the segment by "
            f"reference.\n\nStudy sheet (words with their ordinary values):\n\n{passage.sheet}")


def _asked(question: str | None) -> str:
    return f"The question this study starts from: {question}\n\n" if question else ""


def _lookup(passage) -> str:
    return f"\n\nWords looked up across {passage.reference}:\n\n{passage.lookup}" if passage.lookup else ""


def _library(shown: str) -> str:
    if not shown:
        return ""
    return ("\n\nAlready proved, and kept in the shared library of this study. Do not propose any of these again, "
            "whole or in part, or the same claim in other words. A theorem that goes further than one of them is "
            "welcome.\n\n" + shown)


def propose(passage, count: int, question: str | None = None, prefer: str = "either", library: str = "") -> str:
    aim = f"Propose {count} theorems that bear on the question." if question else f"Propose {count} theorems about it."
    return f"{_asked(question)}{reading(passage)}{_lookup(passage)}{_library(library)}\n\n{aim} {_WANTED[prefer]}"


def focus(passage, question: str | None = None) -> str:
    return (f"{_asked(question)}The segment is {passage.reference}: {passage.verses:,} verses, "
            f"{passage.letters:,} letters.\n\nOutline:\n\n{passage.outline}\n\n"
            "Choose the passages to read closely, and any words to look up.")


def _proposal(candidate) -> str:
    lines = [f"[{candidate.id}] {candidate.title}", f"  goal: {candidate.goal}", f"  in plain words: {candidate.statement}",
             f"  about: {candidate.passage}   kind: {candidate.kind}",
             "  said to be: " + (f"a known teaching ({candidate.source or 'no source given'})"
                                 if candidate.standing == "known" else "new"),
             f"  motivation: {candidate.motivation}"]
    if candidate.problems:
        lines.append("  NOTE FROM THE PARSER: " + "; ".join(candidate.problems))
    if candidate.repeats:
        lines.append(f"  NOTE FROM THE LIBRARY: this goal is already proved and kept, as entry {candidate.repeats}. "
                     "It repeats finished work and will not be attempted.")
    return "\n".join(lines)


def judge(passage, candidates: list, question: str | None = None) -> str:
    return (f"{_asked(question)}{reading(passage)}\n\nThe proposals:\n\n" + "\n\n".join(_proposal(c) for c in candidates)
            + "\n\nJudge every proposal, using its id.")


def refine(passage, candidates: list, count: int, question: str | None = None, prefer: str = "either",
           library: str = "") -> str:
    reviewed = []
    for c in candidates:
        scores = ", ".join(f"{name.replace('_', ' ')} {value}" for name, value in (c.scores or {}).items())
        reviewed.append(f"{_proposal(c)}\n  scores: {scores}   overall {c.overall:.2f}\n  critique: {c.critique}"
                        f"\n  suggestion: {c.suggestion}")
    return (f"{_asked(question)}{reading(passage)}{_lookup(passage)}{_library(library)}\n\n"
            f"Your earlier proposals, with a judge's scores (1 to 5) and comments:\n\n"
            + "\n\n".join(reviewed)
            + f"\n\n{_WANTED[prefer]}"
            + f"\n\nNow give an improved set of {count} theorems. Keep a proposal that is already strong, word for "
              f"word. Repair one that has a fixable flaw, especially a goal the parser rejected. Replace one the library "
              f"already holds with something it does not. Replace one "
              f"that is weak at the root with something better. The aim is a set whose best member is as good "
              f"as it can be.")


def exegesis(passage, candidate, theorem: dict, question: str | None = None) -> str:
    extra = []
    if theorem.get("filled"):
        extra.append("The prover filled in: " + ", ".join(f"{hole} = {value}" for hole, value in theorem["filled"].items()))
    if theorem.get("solutions", 1) > 1:
        extra.append(f"In all, {theorem['solutions']}{'' if theorem.get('complete', True) else ' or more'} different "
                     "fillings make the claim true; this is one of them.")
    extra += theorem.get("notes", [])
    return (f"{_asked(question)}The passage: {candidate.passage} (within {passage.reference}).\n\n"
            f"The theorem, as proposed: {candidate.title}. {candidate.statement}\n"
            + ("It states a teaching already in the tradition" + (f": {candidate.source}" if candidate.source else "")
               if candidate.standing == "known" else
               "It is a new connection, not one taken from an earlier source, so do not attribute it to the "
               "tradition; the report already says it is new, so there is no need to remark on that")
            + ".\n"
            f"Why it was proposed: {candidate.motivation}\n\n"
            f"The theorem as proved (formal): {theorem['statement']}\n\n"
            f"The proof in plain words:\n{theorem['readable']}\n\n"
            + ("\n".join(extra) + "\n\n" if extra else "")
            + "Write the reflection.")
