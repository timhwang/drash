"""What the model is told at each stage.

The system prompts are fixed text (the claim-language guide is generated from
the library, in a fixed order), so they are cached across the calls of a run.
Everything that varies goes in the user message.
"""
from __future__ import annotations

import functools
import json
import re

from remez import proving

from . import resources as kept

KINDS = ["tzeruf", "temurah", "gematria", "notarikon", "vowels", "mixed"]

# -- schemas ------------------------------------------------------------------

def _object(properties: dict) -> dict:
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


_STRING = {"type": "string"}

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
    "cites": {**_STRING, "description": "For a known teaching: the id of the one source, among those given, that "
                                        "teaches it (for example s12). Empty if none of them does, or none were given."},
    "quote": {**_STRING, "description": "The words of that source that carry the teaching: a short run of consecutive "
                                        "words copied from it unchanged, in the source's own language. Empty if "
                                        "cites is empty."},
    "citations": {"type": "array", "description": "One for each book or sage that the statement or the motivation "
                                                  "names, whether the theorem is known or new. Empty if they name "
                                                  "none, or no sources were given.",
                  "items": _object({
                      "cites": {**_STRING, "description": "The id of the source, among those given (for example s12)."},
                      "quote": {**_STRING, "description": "The words of the source relied on: a short run of "
                                                          "consecutive words copied from it unchanged, in its own language."},
                      "says": {**_STRING, "description": "One plain sentence, for a general reader: what the source "
                                                         "says at this place."}})},
    "resources": {"type": "array", "items": _STRING,
                  "description": "The names of the resources this theorem builds on, among those you loaded. "
                                 "Empty if it builds on none."},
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
    "score": {"type": "integer", "enum": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
              "description": "How much it deserves to be the theorem this study proves, under the stated emphasis."},
    "faithful": {"type": "boolean", "description": "Whether the formal goal says what the plain statement says."},
    "critique": {**_STRING, "description": "Two or three sentences: the main strength and the main weakness."},
    "suggestion": {**_STRING, "description": "One concrete change that would make it better, or 'keep as is'."},
})
JUDGEMENTS = _object({"judgements": {"type": "array", "items": JUDGEMENT}})

EXEGESIS = _object({
    "exegesis": {**_STRING, "description": "The reflection itself, in plain language, at most 200 words."},
    "what_was_shown": {**_STRING, "description": "One plain sentence: what the proof establishes."},
    "citations": {"type": "array", "description": "One for each named source the reflection draws on. Empty if it "
                                                  "names none, or no sources were given.",
                  "items": _object({
                      "cites": {**_STRING, "description": "The id of the source, among those given (for example s12)."},
                      "quote": {**_STRING, "description": "The words of the source relied on: a short run of "
                                                          "consecutive words copied from it unchanged, in its own language."},
                      "says": {**_STRING, "description": "One plain sentence, for a general reader: what the source "
                                                         "says at this place."}})},
})

#: What a study puts first, chosen with --style.  There are two independent choices.  One is about depth:
#: "simple" or "deep".  The other is about the tradition: "new" or "known".  A style names one of each, one
#: alone, or neither ("default").  The two words of a pair are opposites and cannot be combined.
DEPTHS = ("simple", "deep")
TRADITIONS = ("new", "known")
#: Every style, as it is written: the words in a fixed order, joined by a comma.
STYLES = ("default",) + DEPTHS + TRADITIONS + tuple(f"{depth},{tradition}" for depth in DEPTHS for tradition in TRADITIONS)

#: How many of a set of proposals may be a plain rearrangement of one word into another (except in the simple style).
PLAIN_REARRANGEMENTS = 2


def parts(style: str | None) -> tuple[str | None, str | None]:
    """The (depth, tradition) a style names; None where it leaves the choice open.

    The words may be separated by commas, plus signs or spaces, in either order: "simple,new", "new+simple".
    """
    words = [word for word in re.split(r"[,+\s]+", (style or "default").strip().lower()) if word]
    unknown = [word for word in words if word not in ("default",) + DEPTHS + TRADITIONS]
    if unknown:
        raise ValueError(f"style: '{unknown[0]}' is not one of default, {', '.join(DEPTHS + TRADITIONS)}")
    if "default" in words and len(set(words)) > 1:
        raise ValueError("style: default means no emphasis, so it cannot be combined with another")
    chosen = []
    for pair in (DEPTHS, TRADITIONS):
        named = [word for word in pair if word in words]
        if len(named) > 1:
            raise ValueError(f"style: {pair[0]} and {pair[1]} are opposites; choose one")
        chosen.append(named[0] if named else None)
    return chosen[0], chosen[1]


def style_name(style: str | None) -> str:
    """A style as it is written everywhere: "default", "simple", "new", "simple,new" and so on."""
    return ",".join(part for part in parts(style) if part) or "default"


#: What the proposer is told is wanted, for each choice.
_WANTED_DEPTH = {
    None: "",
    "deep": "Depth is wanted here. Every theorem should reach beyond one word set against another: join several "
            "independent facts that point the same way, say how rare a relation is, or make a claim about every "
            "verse or every word of a passage. Do not propose a plain rearrangement of one word into another on "
            "its own.",
    "simple": "Simple theorems are wanted here. Each should state one clear relation between two words or phrases "
              "of the passage: a rearrangement of letters, a substitution by one table, or an equal value. A "
              "clause saying where the second word occurs is welcome; do not join several separate facts into "
              "one theorem. The limit on plain rearrangements does not apply here: they are what is asked for. "
              "Favour the stronger relations: rearrangement above substitution, substitution above equal value, "
              "and equal value with equal length above equal value alone.",
}
_WANTED_TRADITION = {
    None: "Known teachings worth confirming and new connections are both welcome here.",
    "new": "New findings are wanted here. Most of the theorems should be new: connections you cannot place in any "
           "source, not restatements of familiar teachings. Favour goals with holes, where the prover searches "
           "the text, because a new fact has to be found there and cannot be recalled.",
    "known": "The aim here is to test teachings already in the tradition. Propose theorems that state known "
             "readings precisely, each with its source.",
}

#: What the judge is told to put first, for each choice.  Its instructions on interest and substance are the
#: same for every style (they are in JUDGE_SYSTEM); these two lines are all that differ.
_JUDGE_DEPTH = {
    None: "No particular emphasis. Weigh the strength of the relation and the reach of the claim together.",
    "deep": "Depth. Put first the theorems that reach furthest: several independent facts that point the same "
            "way, a claim about a whole passage (every, none, the only, exactly this many), a link that says how "
            "rare it is. A single relation between two words should score low here, however clean it is.",
    "simple": "Simplicity. Put first one clean relation between two words or phrases, judged by the strength of "
              "that relation: rearrangement and exact equality of text strongest, then equal value with equal "
              "length, then equal value alone. Do not mark a proposal down for being a single relation. Mark down "
              "one that piles several separate facts together, and one that needs a chain of operations.",
}
_JUDGE_TRADITION = {
    None: "No particular emphasis. Known teachings and new connections are both welcome. That a connection is "
          "not found in the tradition is a modest point in its favour.",
    "new": "New findings. Put first the connections you cannot place in any source you know. A restatement of a "
           "familiar teaching should score low here however well it is made; one that tests or extends a known "
           "idea sits in the middle. Novelty is not merit on its own: an unnoticed coincidence is still a "
           "coincidence.",
    "known": "Known teachings. The aim is to test readings already in the tradition. Put first a proposal that "
             "states a known teaching precisely and names a real source for it. Being new earns nothing here, and "
             "a proposal with no basis in the tradition should score low. Mark down a source that looks invented.",
}
_BOTH = ("Both parts apply together. Put first the proposals that meet both; one that meets only one of them "
         "sits in the middle.")

#: What the explorer is told, in addition, for the choices that change where it should look.
_EXPLORE = {
    "deep": " Depth is wanted in this study. So look for several facts about the same words, for the shape of "
            "the passage as a whole, and for how rare each link is.",
    "simple": " Simple theorems are wanted in this study: single moves that connect two words. So look for "
              "one-step links between the passage's key words and other words of the Torah (prover_link with "
              "depth 1 searches for these, and says how rare each is), and for what a key word becomes under each "
              "substitution. Leave the structure of the passage aside.",
}


def wanted(style: str | None) -> str:
    """What the proposer is told is wanted under a style."""
    depth, tradition = parts(style)
    return " ".join(line for line in (_WANTED_DEPTH[depth], _WANTED_TRADITION[tradition]) if line)


def emphasis(style: str | None) -> str:
    """What the judge is told to put first under a style: one line on depth, one on the tradition."""
    depth, tradition = parts(style)
    lines = [f"- On depth: {_JUDGE_DEPTH[depth]}", f"- On the tradition: {_JUDGE_TRADITION[tradition]}"]
    if depth and tradition:
        lines.append(_BOTH)
    return "\n".join(lines)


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
- not occurs(ענג, torah("Torah"))

Goals that reach further than one word against another:
- shemi(יהוה) = hechrachi(אדם)
  (a reckoning beyond the ordinary value: the letters' names, spelled out, are counted)
- atbash(?x) = ?y and occurs(?x, torah("Genesis 2")) and occurs(?y, torah("Genesis 2")) and ?x != ?y
  (a substitution that lands on another word of the same chapter; the prover searches for the pair)
- mishkal(ישראל, ?x) and occurs(?x, torah("Genesis 33")) and (forall w in words(torah("Genesis 32:25-33")), hechrachi(w) != hechrachi(ישראל) or w = ישראל)
  (a link, together with the claim that nothing else in the passage shares the value: the theorem says how rare it is)
- word_count(torah("Genesis 1:1")) = 7 and length(torah("Genesis 1:1")) = 28 and hechrachi(word(torah("Genesis 1:1"), 3)) = ?n
  (several independent facts about one verse, proved together)
- verse_initials(torah("Genesis 1:1-5")) = ?x
  (the shape of a whole passage, not of one word)
- word_count(verse(torah("Numbers 6:24-26"), 1)) = 3 and word_count(verse(torah("Numbers 6:24-26"), 2)) = 5 and word_count(verse(torah("Numbers 6:24-26"), 3)) = 7
  (a pattern that runs through every verse of a passage)"""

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
- It has depth. A theorem that only says one word's letters rearrange into another's is the easiest kind to \
find and the shallowest to read. At most {PLAIN_REARRANGEMENTS} of the set may be plain rearrangements. The others should \
reach further, in one of these ways: join two or three independent facts that point the same way; say how rare \
a relation is (no other word in the passage has this value, this is the only place the word occurs); make a \
claim about every verse or every word of a passage; use a substitution that lands exactly on another word of \
the text; use the reckonings beyond the ordinary value (the letters' names, the squares, the running sums) \
where there is a reason for that reckoning; or describe the shape of a passage (its word and letter counts, the \
first or last letters of its verses, letters at equal intervals).
- It is not arbitrary. The Ramak ranks rearrangement above substitution, and substitution above equal number; \
equal value with equal length (mishkal) above equal value alone. A chain of several operations that ends in a \
small reduced number can be found between almost any two words, and shows little. Depth comes from facts that \
each stand up, not from a longer chain.
- It is honest about what is not yet known. Where you do not know a value, leave a hole and let the prover find \
it. An open question ("which word of this chapter shares the value of this name?") is a fine theorem to propose.
- The set as a whole is varied: different verses, different families of operation, different kinds of question.

Findings. You may be given findings from an exploration of the passage with the letter tools: values, \
substitutions and searches that were computed, not guessed. Build on them. They are the way to propose a theorem \
you could not have seen by eye, with its numbers already right. A theorem may also use what the findings do not \
cover; then leave a hole for anything you have not been given.

Sources. You may be given traditional sources that are linked to the passage, fetched from the library \
Sefaria, each with an id. They are the only sources you can cite. A theorem that states or tests a known \
teaching must point to the source that teaches it: put that source's id in cites, and in quote copy the words \
of the source that carry the teaching, a short run of consecutive words, unchanged, in the source's own \
language. The citation is checked mechanically: the id must be one you were given and the quoted words must be \
in that source. A citation that fails the check is thrown out, and the report then says the teaching could not \
be confirmed. Never cite a source for something it does not say, and never alter a quotation to fit. If you \
believe a teaching is known and none of the given sources teaches it, leave cites and quote empty and say in \
source where you believe it comes from: it will be reported as unconfirmed, which is the honest result.

The same holds for the motivation and the statement of every theorem, new ones as much as known ones. They \
are printed for the reader, so they may name a book or a sage (Rashi, a midrash, the Talmud, the Zohar, any \
commentator) only if you list it under citations: the id of a given source, the words you rely on copied from \
it unchanged, and one plain sentence on what it says there. Each is checked the same way. Do not name any book \
or sage in a motivation or a statement that you cannot cite from the sources given: say what the passage \
itself shows instead, or speak in your own voice. For a new theorem the sources can show what the tradition \
has said about these words; never suggest that one of them makes the new connection. The \
sources that work on letters and numbers are the most useful to you: they show what the tradition has already \
noticed about these very words.

Resources. This study keeps reference material on things the tradition has built, each under a name:
{kept.menu()}
You can load any of them with the load_resource tool before you answer. Loading is free. Load one when it \
could bear on the passage or the question, and leave it when it could not. If you load one, you may build \
theorems on it and speak of it in a statement or a motivation. What a resource says is taken as it stands: it \
needs no citation. For each theorem, list under resources the ones it builds on; the report names them for \
the theorem that is proved.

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

Sometimes the proposals were made in answer to a reader's question, which you will be shown. Then a proposal \
that does not bear on the question scores low, however interesting it is otherwise.

Give each proposal one score from 1 to 10: how much it deserves to be the theorem this study proves and writes \
up. Two things make a proposal good, and you weigh them together.

Interest. Would establishing it tell a serious reader something about this passage, its themes, or its place \
in the tradition, and does it grow out of the passage's own words and concerns? Mere numerical curiosity is \
weak. So is a claim that could be attached to any passage, and a motivation that is inaccurate about the text or \
the tradition.

Substance. Is it more than a coincidence, and more than one word set against another by a single move? This \
has two sides. How strong the relation is: rearrangement and exact equality of text are strong; equal value with \
equal length is moderate; equal value alone is weak; reduced values and long chains of operations are very weak; \
a hole that many words could fill is weak unless the set itself is the point. And how far the claim reaches: a \
plain rearrangement of one word into another, or one equal value between two words, reaches least; two \
independent observations joined, or a substitution or a fuller reckoning used with a reason for choosing it, \
reach further; several independent facts that point the same way, a link that says how rare it is (nothing else \
in the passage does this), or a claim about a whole passage (every, none, the only, exactly this many) reach \
furthest. Reach is not length: a long chain of operations with no reason behind each step is weak.

The emphasis. Every study states an emphasis, in the message with the proposals. It has two parts. One \
is about depth: whether to put first the theorems that reach furthest, or a single clean relation, or \
neither. The other is about the tradition: whether to put first new findings, or known teachings, or \
neither. Follow both parts. Interest counts the same under every emphasis; what the emphasis changes is how \
reach and standing in the tradition are weighed. The same proposal should score differently under a \
different emphasis.

Known and new. The proposer labels each proposal as a known teaching or as new, and names a source for a known \
one. Judge that for yourself: if a proposal labelled new is in fact a familiar teaching, or a named source looks \
invented, say so in the critique. How much being new counts is set by the emphasis. A proposal carrying a note \
from the library is already proved and kept by this study: score it 1, and let the suggestion point toward \
something the library does not hold.

Sources. A proposal that claims a known teaching may carry a note from the sources. "Citation confirmed" means \
only that the quoted words were found in the named text: judge for yourself, from the quotation, whether that \
text really teaches what the proposal says it does, and say so if it does not. "Not confirmed" means the \
proposer named a source from memory, or cited one that does not contain the words: treat the attribution as \
unproven. Where the emphasis is on known teachings, an unconfirmed attribution scores low, and a confirmed one \
that fits scores high. A note may also say that the statement or the motivation names a book or a sage with no \
confirmed quotation behind the name, or that a quotation offered was not found. Count that against the \
proposal, whether it is known or new, and say in the suggestion to cite the source properly or to stop naming it.

Use the whole scale. 1 or 2: not worth attempting. 3 or 4: weak. 5 or 6: sound but unremarkable. 7 or 8: strong. \
9 or 10: exceptional, and rare. The scores decide the order in which the theorems are tried, so do not give two \
proposals the same score unless you truly cannot separate them.

And answer one question with true or false:
- faithful: does the formal goal say what the plain statement says, no more and no less, in a form a prover \
can settle? Answer false if the goal claims something different from the statement, leaves out a part of what \
the statement asserts, or the notes say it does not parse; then say in the suggestion what to change. This is \
not a judgement of whether the theorem is true.

The statement and the motivation will be printed for a general reader who is not a Torah scholar and reads \
no Hebrew. If either leaves a Hebrew word untranslated, uses a term without explaining it, or leans on a \
citation without saying what the source says, count that against the score and say so in the suggestion.

Be exacting. In the critique say what is best and what is weakest; in the suggestion give one concrete change. \
You are not asked whether the theorem is true: do not compute values to settle it, and do not reward or punish a \
proposal for your guess about the outcome.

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

Sources. You may be given traditional sources linked to the passage, fetched from the library Sefaria, each \
with an id. When the reflection says what a named book or sage teaches (Rashi, a midrash, the Talmud, the Zohar, \
any commentator), that teaching must be in one of these sources, and you must list it under citations: its id, \
the words you rely on copied from it unchanged, and one plain sentence on what it says there. Each citation is \
checked against the text, and one that fails is removed and reported. Do not name any book or sage that you \
cannot cite from the sources given. Where you have no source, speak for yourself, or say plainly that this is \
what the letters show; do not write "the tradition teaches" or "the sages say" for something you cannot cite. \
If the theorem is a new connection, the sources are background on the passage: do not suggest that any of them \
makes the connection. If no sources are given, name none.

Resources. You may be given a resource that the theorem builds on, such as the seventy-two \
names. What it says is taken as it stands: you may use it in the reflection, and it needs no citation.

Then, separately, say in one plain sentence what the proof establishes."""


EXPLORER_SYSTEM = f"""You are exploring a passage of the Torah with the letter tools of R. Moshe Cordovero (the \
Ramak), ahead of a writer who will propose theorems about it. The writer cannot calculate. Whatever is to be \
proposed beyond what the eye can see, such as the value of a word under another reckoning, what a substitution \
turns a word into, where else a value or a word occurs, what the first letters of the verses spell, has to be \
found by you now, with the tools.

What to look for: facts that a serious reader of the passage would care about, and that go further than one \
word's letters rearranging into another's. Start from what matters in the passage: its names, its key verbs, \
what is repeated, what is strange. Then use the tools on those.
- Substitutions (the temurah tools): does a key word, exchanged by Atbash, Albam or another table, become a \
word that is itself in the passage or elsewhere in the Torah?
- Reckonings beyond the ordinary value (the gematria tools): the letters' names spelled out, the squares, the \
running sums. gematria_find lists the words of a passage that share a value.
- Position (the notarikon tools): first, last and middle letters of the words of a phrase or the verses of a \
passage; letters at equal intervals.
- Structure: how many words and letters a verse or passage has, and whether that number is itself a word's value.
- Rarity: when you find a link, find out how rare it is. prover_link reports how many of the Torah's words stand \
in the same relation. A link shared by few is worth far more than one shared by many, and "no other word in this \
passage has this value" is a fact a theorem can state.
- prover_solve fills the ?blanks of a goal and proves the result; use it to search ("which word of this chapter \
has the value of this name?"). kernel_evaluate gives the value of any term.

Resources. This study keeps reference material on things the tradition has built, each under a name:
{kept.menu()}
You can load any of them with the load_resource tool. Loading is free: it does not count as one of your tool \
calls. Load one when it could bear on the passage or the question, and then use the tools on what it holds. \
The writer is shown whatever you load.

Work economically: you have a limited number of tool calls, so think about what is most likely to matter before \
each one, and follow up on what looks promising instead of sampling widely. Several independent facts about the \
same words are worth more than many unrelated ones.

When you are done, write your findings as a short list. For each: what was found, with the exact Hebrew and the \
exact numbers the tools returned; how rare it is, if you checked; and one clause on why a reader of this passage \
might care. Say plainly what you looked for and did not find. Do not report anything you did not compute. The \
writer's theorems are written in a claim language whose functions have the tools' names without the family \
prefix (gematria_hechrachi is hechrachi, temurah_atbash is atbash, notarikon_initials is initials), so name the \
operation you used."""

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


def _findings(findings: str) -> str:
    if not findings:
        return ""
    return ("\n\nFindings from exploring the passage with the letter tools. The tool results are computed and can "
            "be relied on; the notes are the explorer's own reading of them.\n\n" + findings)


def _sources(shown: str) -> str:
    if not shown:
        return ""
    return ("\n\nTraditional sources linked to the passage, from Sefaria. These are the only sources you can cite, "
            "by id, quoting their words exactly. Each is shown in part.\n\n" + shown)


def _resources(loaded: str) -> str:
    """The resources the model loaded earlier in the run, shown again so that it need not load them twice."""
    if not loaded:
        return ""
    return ("\n\nResources loaded earlier in this study. They are taken as they stand and need no citation.\n\n"
            + loaded)


#: What each stage is told about the theorems a study was asked to build on (``drash --build-on``).
_BUILDING = {
    "focus": "Choose passages where they can be carried further.",
    "explore": "Look for what could carry them further: the same words elsewhere, the same method on the words "
               "beside them, what else the passage says of the things they name.",
    "propose": "Propose theorems that go further than these: extend one, sharpen it, or join it to something new "
               "in the text that bears on it. A new theorem rests on one of them formally when its goal contains "
               "that theorem's statement, or one of its parts, spelled exactly as above and joined by 'and' to what "
               "is new, with no brackets round it. That part is then cited from the earlier proof and not worked "
               "out again. Do this wherever the new theorem truly depends on the earlier one. A goal that only "
               "restates them, adding nothing, is not attempted.",
    "judge": "A proposal serves this study when it goes further than one of them. One whose goal contains an "
             "earlier statement or part exactly, joined to something new, rests on it formally: count that in its "
             "favour only if the new part truly bears on the old one, and not if the two are merely set side by "
             "side. A proposal that has nothing to do with any of them should score low.",
}


def _building(shown: str, stage: str) -> str:
    """The theorems the study was asked to build on, and what this stage is to do with them."""
    if not shown:
        return ""
    return ("\n\nTheorems to build on. This study was asked to build on these theorems. Each is already proved.\n\n"
            f"{shown}\n\n{_BUILDING[stage]}")


def propose(passage, count: int, question: str | None = None, style: str = "default", library: str = "",
            findings: str = "", sources: str = "", resources: str = "", building: str = "") -> str:
    aim = f"Propose {count} theorems that bear on the question." if question else f"Propose {count} theorems about it."
    return (f"{_asked(question)}{reading(passage)}{_lookup(passage)}{_findings(findings)}{_sources(sources)}"
            f"{_resources(resources)}{_library(library)}{_building(building, 'propose')}\n\n{aim} {wanted(style)}")


def explore(passage, limit: int, question: str | None = None, library: str = "", style: str = "default",
            building: str = "") -> str:
    aim = ("Explore it with the tools for facts that bear on the question." if question
           else "Explore it with the tools for facts worth building theorems on.")
    return (f"{_asked(question)}{reading(passage)}{_lookup(passage)}{_library(library)}"
            f"{_building(building, 'explore')}\n\n{aim}"
            f"{_EXPLORE.get(parts(style)[0], '')} "
            f"You have at most {limit} tool calls. Then write your findings.")


def focus(passage, question: str | None = None, building: str = "") -> str:
    return (f"{_asked(question)}The segment is {passage.reference}: {passage.verses:,} verses, "
            f"{passage.letters:,} letters.\n\nOutline:\n\n{passage.outline}{_building(building, 'focus')}\n\n"
            "Choose the passages to read closely, and any words to look up.")


def _proposal(candidate) -> str:
    lines = [f"[{candidate.id}] {candidate.title}", f"  goal: {candidate.goal}", f"  in plain words: {candidate.statement}",
             f"  about: {candidate.passage}   kind: {candidate.kind}",
             "  said to be: " + (f"a known teaching ({candidate.source or 'no source given'})"
                                 if candidate.standing == "known" else "new"),
             f"  motivation: {candidate.motivation}"]
    if candidate.resources:
        lines.append(f"  builds on the resources: {', '.join(candidate.resources)}")
    if candidate.citation:
        lines.append(f"  NOTE FROM THE SOURCES: citation confirmed. These words are in {candidate.citation['ref']}: "
                     f"“{candidate.citation['quote']}”")
    elif candidate.standing == "known" and candidate.citation_problem:
        lines.append(f"  NOTE FROM THE SOURCES: not confirmed ({candidate.citation_problem}).")
    if candidate.citations:
        lines.append("  NOTE FROM THE SOURCES: quotations confirmed for the motivation: "
                     + "; ".join(f"{c['ref']} “{c['quote']}”" for c in candidate.citations))
    if candidate.dropped:
        lines.append(f"  NOTE FROM THE SOURCES: {len(candidate.dropped)} quotation(s) offered for the motivation were not "
                     "found in the source named: " + "; ".join(d["problem"] for d in candidate.dropped))
    if candidate.unanchored:
        lines.append("  NOTE FROM THE SOURCES: the statement or motivation names " + ", ".join(candidate.unanchored)
                     + " with no confirmed quotation behind the name.")
    if candidate.problems:
        lines.append("  NOTE FROM THE PARSER: " + "; ".join(candidate.problems))
    if candidate.repeats:
        lines.append(f"  NOTE FROM THE LIBRARY: this goal is already proved and kept, as entry {candidate.repeats}. "
                     "It repeats finished work and will not be attempted.")
    return "\n".join(lines)


def judge(passage, candidates: list, question: str | None = None, style: str = "default", building: str = "") -> str:
    return (f"{_asked(question)}{reading(passage)}{_building(building, 'judge')}"
            f"\n\nThe emphasis of this study:\n{emphasis(style)}"
            "\n\nThe proposals:\n\n" + "\n\n".join(_proposal(c) for c in candidates)
            + "\n\nJudge every proposal, using its id.")


def refine(passage, candidates: list, count: int, question: str | None = None, style: str = "default",
           library: str = "", findings: str = "", sources: str = "", resources: str = "", building: str = "") -> str:
    reviewed = []
    for c in candidates:
        unfaithful = "" if c.faithful else "\n  NOTE FROM THE JUDGE: the goal does not say what the plain statement says."
        reviewed.append(f"{_proposal(c)}\n  score: {c.score} out of 10{unfaithful}"
                        f"\n  critique: {c.critique}\n  suggestion: {c.suggestion}")
    return (f"{_asked(question)}{reading(passage)}{_lookup(passage)}{_findings(findings)}{_sources(sources)}"
            f"{_resources(resources)}{_library(library)}{_building(building, 'propose')}\n\n"
            f"Your earlier proposals, with a judge's score (1 to 10) and comments:\n\n"
            + "\n\n".join(reviewed)
            + f"\n\n{wanted(style)}"
            + f"\n\nNow give an improved set of {count} theorems. Keep a proposal that is already strong, word for "
              f"word. Repair one that has a fixable flaw, especially a goal the parser rejected, one the judge says does not match its statement, or a citation the sources did not confirm (cite the right source with its exact words, or drop the claim that it is known). Where a note says the motivation names a book or a sage without a confirmed quotation, either cite it under citations with its exact words or rewrite the motivation without the name. Replace one the library "
              f"already holds with something it does not. Replace one "
              f"that is weak at the root with something better. The aim is a set whose best member is as good "
              f"as it can be.")


def exegesis(passage, candidate, theorem: dict, question: str | None = None, sources: str = "",
             resources: str = "", building: str = "") -> str:
    extra = []
    if building:
        cited = theorem.get("cites") or []
        extra.append("This study was asked to build on these theorems, which were proved before it:\n\n" + building
                     + "\n\n" + (f"The proof cites {', '.join(cited)}: the new theorem rests on what was proved there, "
                                   "and adds to it. " if cited else "The proof does not cite them. ")
                     + "Say what the new theorem adds to what was already proved.")
    if theorem.get("filled"):
        extra.append("The prover filled in: " + ", ".join(f"{hole} = {value}" for hole, value in theorem["filled"].items()))
    if theorem.get("solutions", 1) > 1:
        extra.append(f"In all, {theorem['solutions']}{'' if theorem.get('complete', True) else ' or more'} different "
                     "fillings make the claim true; this is one of them.")
    extra += theorem.get("notes", [])
    return (f"{_asked(question)}The passage: {candidate.passage} (within {passage.reference}).\n\n"
            f"The theorem, as proposed: {candidate.title}. {candidate.statement}\n"
            + (f"It states a teaching already in the tradition, confirmed in {candidate.citation['ref']} "
               f"(source {candidate.citation['id']}), which has the words “{candidate.citation['quote']}”"
               if candidate.standing == "known" and candidate.citation else
               "It was proposed as a known teaching, but no source for that was confirmed, so do not attribute "
               "it to any named source"
               if candidate.standing == "known" else
               "It is a new connection, not one taken from an earlier source, so do not attribute it to the "
               "tradition; the report already says it is new, so there is no need to remark on that")
            + ".\n"
            f"Why it was proposed: {candidate.motivation}\n\n"
            f"The theorem as proved (formal): {theorem['statement']}\n\n"
            f"The proof in plain words:\n{theorem['readable']}\n\n"
            + ("\n".join(extra) + "\n\n" if extra else "")
            + (_sources(sources).lstrip("\n") + "\n\n" if sources else "No sources are given: name none.\n\n")
            + (_resources(resources).lstrip("\n") + "\n\n" if resources else "")
            + "Write the reflection.")
