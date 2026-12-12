# Drash

An AI-driven exegesis generator for the Torah. Give it a passage, a question,
or both. Claude proposes theorems that would be theologically interesting to
investigate, a judge model scores them and the set is refined, and then the
best one is handed to [remez](https://github.com/timhwang/remez) to be proved, checked, and explained in
plain English. A very short exegesis of the result closes the report.

```bash
pip install drash
```

Drash is on [PyPI](https://pypi.org/project/drash/), and installing it also
installs [remez](https://pypi.org/project/remez/). Results that have been
submitted to the shared library can be read at
[masorah.dev](https://masorah.dev).

*Drash* (דרש, "exposition") is the third of the four traditional levels of
reading the Torah: the level of searching a verse for what it teaches. Its
companion library is named for the second level, *remez* ("hint"), the home of
gematria and notarikon. Remez supplies the hints and checks them; drash asks
what they might mean.

```bash
drash "Genesis 17:1-8"
drash --question "Why is Jacob renamed Israel?"
```

The idea behind the design is a division of labour:

| | Decides | How |
|---|---|---|
| **The model** | What is *worth* investigating, and what a result might *mean* | Claude, through the API |
| **The kernel** | What is *true* | The proof kernel of remez |

The model is never asked whether a theorem holds, and nothing it says about a
theorem's truth is used. A theorem appears in a report as proved only if the
kernel accepted a proof of it.

## What a run does

```mermaid
flowchart TD
    P["a passage, a question, or both"] --> T["Claude explores it with remez's tools"]
    T -- "computed findings" --> A["Claude proposes theorems"]
    A --> S["each goal is checked for syntax"]
    S --> J["a judge scores every proposal"]
    J -- "scores and comments" --> R["Claude refines the set"]
    R --> S
    J --> K["rank by score"]
    K --> V["prover and kernel attempt the best"]
    V -- "not proved" --> V2["attempt the next best"]
    V -- "proved" --> E["proof in plain English"]
    V2 -- "proved" --> E
    E --> X["Claude writes a short exegesis"]
```

1. **Read.** The passage is loaded with a study sheet: every word beside its
   ordinary value, so the model does not do arithmetic in its head. A long
   segment, or the whole Torah, is not read in full: the model chooses which
   passages to read closely and which words to look up across the text. The
   traditional sources linked to those verses (commentaries, midrash, Talmud,
   Kabbalah) are fetched from [Sefaria](https://www.sefaria.org), with their
   text.
2. **Explore.** Claude is given remez's tools and a budget of calls, and works
   on the passage with them: what a word is worth under another reckoning, what
   a substitution turns it into, where else a value occurs, how rare a link is.
   What the tools return is computed, so the next stage can build on facts it
   could not have seen by eye.
3. **Propose.** Claude is shown the findings, the sources, and what the shared library already holds, and proposes theorems that are not in it. A theorem that restates a known teaching must cite one of the sources and quote it, and the quotation is checked against the source's text. Each has a formal goal in the claim
   language of remez, a motivation in prose, and a label saying whether it is
   a known teaching or a new finding. A goal may contain holes (`?x`) for the
   prover to fill, so "which word of this chapter shares the value of this
   name?" is a valid theorem to propose. While exploring or proposing, Claude
   can also load a [resource](#resources-reference-material-the-model-can-load) kept
   with drash, such as the seventy-two names, and build on it.
4. **Judge.** A judge gives each proposal one score from 1 to 10, under the
   emphasis the run's style sets, and says whether the formal goal matches the
   plain statement. The judge is
   told which goals failed to parse. It is not told, and is told not to guess,
   which are true.
5. **Refine.** The scores and comments go back to the proposer, which keeps,
   repairs or replaces each proposal. This repeats for `--rounds` rounds.
6. **Prove.** The proposals are tried in rank order. The prover fills any holes
   and finds witnesses; the kernel checks the result. If the best fails, the
   next is tried, up to `--attempts`. If none is proved, the report says so and
   claims nothing.
7. **Explain.** The proved theorem is retold in plain English by
   remez's narrator, and Claude writes a reflection of at most 200 words on
   what it means, with one sentence stating what was proved. The reflection
   presents the reading and does not argue with it: it carries no caveats
   about the strength of the evidence or the limits of the method. The proof
   stands beside it, and weighing the argument is left to the reader. It may
   name a book or a sage only by citing one of the fetched sources, and each
   citation is checked the same way.

The statement, the motivation and the reflection are written for a general
reader: someone who is not a Torah scholar and reads no Hebrew. Hebrew words
are translated where they first appear and unfamiliar ideas are explained in
passing.

## An example

From a real run that started from a question
([full report](examples/why-is-jacob-renamed-israel/report.md)):

```bash
drash --question "Why is Jacob renamed Israel?"
```

The model chose to read Genesis 32:23-33 (the wrestling at the Jabbok), 35:9-15
(the second renaming) and 25:19-34 (Jacob's birth and the birthright), and had
eight words looked up across the Torah, among them ישראל and יעקב.

> **The theorem: Israel rearranged: 'a head to me' and 'song of God'.** The five
> letters of ישראל (Israel) can be rearranged to spell לי ראש (li rosh, 'to me, a
> head'). They can also be rearranged to spell שיר אל (shir El, 'a song of God').

```
theorem : permutation(ישראל, "לי ראש") and permutation(ישראל, "שיר אל")
by split(witness([5, 1, 3, 4, 2], decide), witness([2, 1, 3, 4, 5], decide))
```

> **Exegesis.** Jacob spends a night wrestling a mysterious being by a river. At
> dawn he will not let go until he is blessed, and he receives a new name:
> Israel, explained as "you have striven with God." His old name, Jacob, comes
> from the word for "heel". […] Rearranged, the five letters of Israel spell li
> rosh, "to me, a head." The firstborn's place Jacob once bought quietly is now
> written into his very name. […] Spiritually this is a picture of change that
> does not erase the past but reorders it, so that struggle becomes standing,
> and standing becomes praise.

## Styles: what a study puts first

Every run looks for the same two things in a theorem: that a reader of the
passage would care about it, and that it is more than a coincidence. `--style`
says where the emphasis falls. It is two independent choices:

| Choice | Word | The proposer is asked for | The judge puts first |
|---|---|---|---|
| Depth | `simple` | One clear relation between two words: a rearrangement, a substitution, an equal value | One clean relation, judged by its strength |
| | `deep` | Theorems that join several facts, say how rare a link is, or speak of a whole passage | The theorems that reach furthest |
| Tradition | `new` | Mostly new connections, written as open goals for the prover to search | Connections it cannot place in any source |
| | `known` | Known readings, stated precisely, each with its source | A known teaching stated precisely, with a real source |

Give one word, or one from each choice joined by a comma:

```bash
drash "Genesis 22:1-14" --style simple        # depth chosen, tradition left open
drash "Genesis 22:1-14" --style new           # tradition chosen, depth left open
drash "Genesis 22:1-14" --style simple,new    # both: a single clean relation nobody has pointed out
drash "Genesis 22:1-14" --style deep,known    # both: a known teaching, tested from several sides
```

- **The two words of a choice are opposites.** `simple,deep` and `new,known`
  are refused.
- **A choice left open has no emphasis.** With no `--style` at all (or
  `--style default`), neither has: known and new are both welcome, and
  strength and reach are weighed together.
- **The order does not matter.** `new,simple` is the same as `simple,new`, and
  so is `--style new --style simple`.
- **These are emphases, not filters.** Under any of them a proposal of another
  kind can still win if it is clearly the best.

The binding of Isaac (Genesis 22:1-14), run once with no style, once with
each single word and once with each combination
([the nine reports](examples/genesis-22-by-style/)):

| Style | What was proved | Proposals |
|---|---|---|
| `default` | **The ram, hidden until it is seen.** The first letters of Abraham's answer אלהים יראה לו ("God will see to it") spell איל, "ram"; the word itself appears nowhere until verse 13, where the ram is seen | 4 to 7 clauses each |
| `new` | **"Abraham, Abraham" weighs the same as the knife.** The angel's double call has the value of המאכלת ("the knife"), and no other word or pair of neighbouring words there does | 5 of 6 labelled new |
| `known` | **The Place is the Name squared.** The squares of the letters of the four-letter Name add up to the value of מקום ("place"), the word for what Abraham sees from afar | 6 of 6 labelled known, each with a source |
| `deep` | **The ram hidden in Abraham's answer, unnamed until it appears.** The same finding as the default, stated with the position of each word | 5 to 8 clauses each |
| `simple` | **Moriah is made of "the mountains".** The letters of המריה ("Moriah") rearrange into ההרים ("the mountains"), and both words are in verse 2 | 2 or 3 clauses each |
| `simple,new` | **The test and the bush.** The letters of נסה ("tested", as in "God tested Abraham") rearrange into סנה ("bush"), the burning bush of Moses' last blessing | 2 or 3 clauses each; 5 of 6 labelled new |
| `simple,known` | **The knife holds the word "eat".** The middle letters of המאכלת ("the knife") spell אכל ("eat"), the reading Rashi brings from the midrash | 1 clause each; 6 of 6 labelled known, each with a source |
| `deep,new` | **The God who commands and the angel who stops share one number.** מלאך ("angel") and האלהים ("God") both come to 91, the sum of two names of God; no other word in the passage does; and the four-letter Name is absent until the angel calls | 4 to 6 clauses each; 5 of 6 labelled new |
| `deep,known` | **"The two of them went together", only twice.** The same three words close verses 6 and 8, on either side of Isaac's question, and "together" appears nowhere else in the scene, as Rashi observes | 6 to 11 clauses each; 6 of 6 labelled known, each with a source |

In the combined runs each choice did its own work: the depth word set how
much a theorem says, and the tradition word set where it comes from.

The depth choice also changes where the exploration looks. With `simple` it is
pointed at one-step links between the passage's key words and other words of
the Torah, which is how a substitution that lands on a real word gets found.
With `deep` it is pointed at several facts about the same words and at the
shape of the passage. The tradition choice does not change the exploration.
`--style simple --no-explore` is the cheapest way to run drash.

**Known and new.** Whatever the style, the proposer says of each theorem
whether it states something the tradition already teaches or something new.
For a known teaching it must cite a source and quote it, and the quotation is
checked against the text (see [Sources](#sources-citations-checked-against-the-text)).
The report carries one of three results:

> *Known or new.* A known teaching, confirmed in [Ibn Ezra on Genesis 22:1:1](https://www.sefaria.org/Ibn_Ezra_on_Genesis_22.1.1), which has the words: “כי הסמ"ך תחת שי"ן, והה"א תחת האל"ף”

> *Known or new.* Said to be a known teaching, but not confirmed. The model names the Baal HaTurim on Genesis 22:8. No source for it was found among those read, so treat the attribution as the model's recollection.

> *Known or new.* No earlier source known for this specific proposition.

The last means the model knows of no source and cited none. It can miss one, so
treat the label as a lead to check. New findings also fail more often, since a new fact has to
be found in the text and cannot be recalled; that is why they are best
proposed as open goals, and why a run may fall through to its second or third
candidate.

## How proposals are scored

The judge gives each proposal **one score from 1 to 10**: how much it deserves
to be the theorem this study proves and writes up. It also answers one
yes-or-no question. The score sets the order in which theorems are tried.

### What the judge looks for

The same two things, whatever the style.

**Interest.** Would establishing this tell a serious reader something about
the passage, its themes, or its place in the tradition? Does it grow out of the
passage's own words and concerns?

- **Strong:** a claim tied to what matters in the passage, such as a name
  being changed, a word that is repeated, or a phrase the commentators have
  puzzled over, with a motivation that explains why it matters.
- **Weak:** a numerical curiosity with no bearing on what the passage is
  about, or a claim that could be attached to any passage.
- **Also counts against it:** a motivation that is inaccurate about the text or
  the tradition; a Hebrew word left untranslated, a term left unexplained, or a
  source cited without saying what it says, since the report is written for a
  general reader.
- **With a question,** a proposal that does not bear on it scores low however
  interesting it is otherwise.

**Substance.** Is it more than a coincidence, and more than one word set
against another by a single move? This has two sides.

How strong the relation is, following the Ramak's ranking:

| Strength | Relation |
|---|---|
| Strong | The same letters in another order; exact equality of text |
| Moderate | Equal value with equal length |
| Weak | Equal value alone |
| Very weak | Reduced values; long chains of operations; a blank that many words could fill |

How far the claim reaches:

- **Least:** a plain rearrangement of one word into another, or one equal value
  between two words, with nothing more.
- **Further:** two independent observations joined, or a substitution or fuller
  reckoning used with a reason for choosing it.
- **Furthest:** several independent facts that point the same way; a link that
  says how rare it is (nothing else in the passage does this); or a claim about
  a whole passage: every, none, the only, exactly this many.

Reach is not length. A long chain of operations with no reason behind each
step is weak, however many steps it has.

### The emphasis

The judge's instructions on interest and substance never change. What changes
with `--style` is the emphasis: two lines in its brief, one for each choice.
Each line is one of three.

| On depth | What the judge is told |
|---|---|
| left open | No particular emphasis. Weigh the strength of the relation and the reach of the claim together |
| `simple` | Put first one clean relation, judged by its strength. Do not mark it down for being single; mark down piled-up facts and chains of operations |
| `deep` | Put first the theorems that reach furthest. A single relation between two words scores low, however clean |

| On the tradition | What the judge is told |
|---|---|
| left open | No particular emphasis. Known and new are both welcome; being new is a modest point in favour |
| `new` | Put first what it cannot place in any source. A familiar teaching scores low however well made. An unnoticed coincidence is still a coincidence |
| `known` | Put first a known teaching stated precisely, with a real source. Being new earns nothing, and an invented source is marked down |

When both are chosen the judge is also told that they apply together: the
proposals to put first are those that meet both, and one that meets only one
sits in the middle. Interest is never part of the emphasis. It counts the same
in every run.

**Does it work?** To check that the emphasis changes the judge's behaviour and
not just its wording, the same seven proposals for Genesis 17:1-8 were judged
twice with no style and twice under each single word. Each cell shows the two
scores:

| Proposal | Kind | default | new | known | deep | simple |
|---|---|---|---|---|---|---|
| The old name stands at the exact centre of the speech | several facts, new | **8 / 8** | **8 / 8** | 2 / 3 | 7 / 7 | 6 / 5 |
| Ninety-nine words, and a verse worth 1+2+…+100 | several facts, new | 5 / 7 | 7 / 7 | 3 / 4 | **8 / 8** | 2 / 3 |
| Every verse begins with "and", except God's "I" | whole passage, new | 4 / 6 | 5 / 6 | 1 / 3 | 5 / 5 | 4 / 3 |
| The heh of "multitude", and Sarai's yod | value, known | 7 / 5 | 3 / 3 | **9 / 9** | 6 / 6 | 3 / 4 |
| Abraham hidden in "when they were created" | rearrangement, known | 6 / 4 | 4 / 2 | 8 / 8 | 4 / 5 | **8 / 8** |
| What matches "whole" in weight and length? | open search, new | 4 / 3 | 4 / 5 | 4 / 3 | 2 / 3 | 5 / 5 |
| "Whole" and "dead" share their letters | rearrangement, new | 3 / 3 | 3 / 4 | 2 / 2 | 3 / 2 | 7 / 6 |

Each style's first choice was the same on both runs, and three of the four
words chose differently from the default. Two runs of the same style differed
by 0.8 of a point on average; different styles differed by 2.3.

The same seven proposals, judged twice under each combination:

| Proposal | Kind | simple,new | simple,known | deep,new | deep,known |
|---|---|---|---|---|---|
| The old name stands at the exact centre of the speech | several facts, new | **7 / 8** | 4 / 3 | **8 / 8** | 5 / 5 |
| Ninety-nine words, and a verse worth 1+2+…+100 | several facts, new | 4 / 4 | 3 / 3 | 7 / 7 | 6 / 6 |
| Every verse begins with "and", except God's "I" | whole passage, new | 5 / 6 | 4 / 3 | 6 / 6 | 4 / 4 |
| The heh of "multitude", and Sarai's yod | value, known | 3 / 2 | 7 / 6 | 5 / 5 | **9 / 8** |
| Abraham hidden in "when they were created" | rearrangement, known | 4 / 3 | **9 / 9** | 2 / 2 | 7 / 7 |
| What matches "whole" in weight and length? | open search, new | 4 / 5 | 4 / 4 | 4 / 4 | 3 / 4 |
| "Whole" and "dead" share their letters | rearrangement, new | 6 / 7 | 5 / 5 | 3 / 3 | 2 / 2 |

Each combination's first choice was the same on both runs. Two runs of the
same combination differed by 0.4 of a point on average; different combinations
differed by 2.4. A proposal that meets both parts scores highest (the known
rearrangement under `simple,known`), one that meets neither scores lowest (the
same proposal under `deep,new`), and one that meets one part sits between. The
emphasis does not override interest: under `simple,new` the judge still put
the centre-of-the-speech finding first, a point above the new rearrangement.

### Does the goal match the statement?

Each proposal has a formal goal and a plain statement of it. The judge answers
yes or no: does the goal say what the statement says, no more and no less, in
a form the prover can settle?

- **No, if** the goal claims something different from the statement, leaves out
  part of what the statement asserts, or does not parse.
- **It is not part of the score.** A proposal that fails is ranked below every
  proposal that passes, and in a refinement round the proposer is told to
  repair it.
- **It is not a judgement of truth.** It asks only whether the two halves of
  the proposal say the same thing.

This matters because the report prints the plain statement beside the proof. If
the two differ, a reader would be told one thing was proved when another was.

### What to know about the score

- **It is a model's opinion.** The number comes from one request to the judge
  model, which sees all the proposals together. Run it again and it will differ
  by a point or so.
- **It says nothing about truth.** The judge is told not to work out whether a
  theorem holds. A high score means "worth trying", and the kernel then decides.
- **An incomplete reply is asked for again.** Now and then the judge returns
  scores for only some of the proposals. The whole set is then judged once
  more, since the scores are relative to each other.
- **Some things outrank it.** A goal that does not parse is never attempted. One
  already in the library is never attempted either. One that does not match
  its statement is tried only after those that do.
- **It is one number on purpose.** Earlier versions gave seven scores, then
  three, combined by weights. The scores moved together, the weights were
  guesses, and what changed the outcome was the judge's brief. A single score
  under a stated emphasis says the same thing without the false precision.

The score is used for two things: it is sent back to the proposer, with the
judge's comments, for the refinement round; and it sets the order in which
theorems are tried. The emphases are `_JUDGE_DEPTH` and `_JUDGE_TRADITION` in
[prompts.py](src/drash/prompts.py), and the rest of the judge's brief is
`JUDGE_SYSTEM` in the same file. Every proposal's score and comments are kept
in `run.json`.

## Setup

Python 3.10 or later.

```bash
pip install drash
```

That gives you the `drash` command, and installs
[remez](https://github.com/timhwang/remez), which drash uses as a library. To
work on drash itself, clone both repositories side by side and install them in
place:

```bash
python3 -m venv .venv
.venv/bin/pip install -e ../remez
.venv/bin/pip install -e .
```

For credentials, sign in once with the Anthropic CLI, or set an API key:

```bash
ant auth login   # or: export ANTHROPIC_API_KEY=...
```

## Using it

Start from a passage, from a question, from theorems already proved, or from
any of these together:

```bash
drash "Genesis 1:1-5"                                          # a passage
drash --question "Why is Jacob renamed Israel?"                # a question, across the whole Torah
drash "Genesis 32" --question "Why is Jacob renamed Israel?"   # a question, within one passage
drash Torah                                                    # everything, with no question
drash --build-on 6                                             # build on entry 6 of masorah
drash "Genesis 33" --build-on 6 -q "What does the name hide?"  # all three together
drash "Genesis 17" --style new                                 # look for connections not in the tradition
drash "Genesis 17" --style simple                              # one relation between two words, stated in a line
drash "Genesis 17" --style deep                                # several facts together, or the whole passage
drash "Genesis 17" --style simple,new                          # one of each choice, combined
```

With a question, every stage works toward it: the model chooses what to read
with the question in mind, proposes theorems that bear on it, the judge marks
down proposals that do not, and the reflection speaks to it.

| Option | Default | Meaning |
|---|---|---|
| `-q`, `--question TEXT` | none | An open question to start from. With no passage given, the whole Torah is the field |
| `--build-on THEOREM` | none | A theorem already proved, for the study to build on: an entry of masorah or a theorem file of your own. May be given more than once. See [below](#building-on-theorems-already-proved) |
| `--style KIND` | `default` | What the study puts first: `simple` or `deep`, `new` or `known`, or one of each joined by a comma (`simple,new`). See above |
| `--explore N` | 12 | Tool calls the model may make to explore the passage before proposing. See below |
| `--no-explore` | | Propose from the text alone, with no tools |
| `--library NAME` | `masorah` | The shared library to consult so that the run does not repeat it. See below |
| `--no-library` | | Do not consult a library |
| `--no-sources` | | Do not fetch the traditional sources from Sefaria. No source is then cited, and a teaching said to be known is reported as unconfirmed. See below |
| `--segulah` | off | Open the work with a segulah and append it to the report. See below |
| `--candidates N` | 6 | Theorems to propose |
| `--rounds N` | 1 | Rounds of refinement against the judge. 0 means propose, judge once, and go on |
| `--attempts N` | 3 | How many of the ranked theorems to try to prove before giving up |
| `--model ID` | `claude-opus-5-5` | The model that proposes, refines and writes the exegesis |
| `--judge-model ID` | `claude-opus-5-5` | The model that judges |
| `--effort LEVEL` | `high` | How hard the model thinks when proposing and judging |
| `--out DIR` | `runs` | Where the run's files go |

The command exits with status 0 if a theorem was proved, 2 if none was, and 1
on an error.

**Each run calls the API several times and is billed to your account.** The
example above took 6 calls and about 24,000 output tokens. More candidates and
more rounds cost more, roughly in proportion.

### Exploring with the tools

A model reading a passage can see that two words share their letters. It
cannot see what a word becomes under Atbash, or what its letters' names add up
to, or how many other words share its value. So left to itself it proposes what
it can see, and nearly every theorem comes out as a rearrangement.

Before proposing, drash therefore gives Claude the tools of remez and a budget
of tool calls, 12 by default. Claude decides what to compute, sees each result,
and follows up on what looks promising. When the budget is spent it writes up
its findings, and the proposer works from those.

**How the step runs.** It is a conversation between drash and Claude, in which
drash runs the tools on your machine:

1. **drash sends the opening message.** It holds the passage with its study
   sheet, the question if there is one, what the shared library already holds,
   and the definitions of 56 tools: remez's 52 exploring tools,
   `kernel_evaluate` and `kernel_prove`, and the prover's `solve` and `link`.
2. **Claude replies with tool calls.** It may ask for several at once, for
   example Atbash and Albam on the same names together with a search for words
   that share a value.
3. **drash runs each call** through remez and sends all the results back in one
   message. A long result is shortened. A call that fails comes back as an
   error that Claude can read and correct.
4. **Claude reads the results and chooses what to do next:** follow a lead,
   check how rare a link is, try something else, or stop.
5. **This repeats until the budget is spent or Claude stops asking.** The budget
   counts tool calls, not rounds: twelve calls asked for four at a time take
   three rounds. When no calls are left, the next request has the tools
   switched off, so Claude has to write up.
6. **Claude writes its findings:** what it found, with the exact Hebrew and
   numbers; how rare each is, if it checked; and what it looked for and did not
   find.

The proposer is then a fresh request to Claude, with no tools and no memory of
the conversation above. It is given two things from it: Claude's notes, and the
results the tools returned. The notes are a reading of the results; the results
are what was computed.

**What the explorer is told to look for.** Its instructions point it at the
things a reader cannot see by eye: substitutions that turn a key word into
another word of the text; reckonings beyond the ordinary value; the first, last
and spaced letters of words and verses; the size and shape of the passage; and,
for anything it finds, how rare it is. Which of these to try, and on which
words, is its own choice. The instructions are `EXPLORER_SYSTEM` in
[prompts.py](src/drash/prompts.py), and the loop is `explore` in
[llm.py](src/drash/llm.py).

On Genesis 17:1-8, earlier runs without the tools kept arriving at
rearrangements of single words. With them
([report](examples/genesis-17-explored/report.md)) the model counted the
passage, tried Atbash and Albam on its names (and found nothing), looked up
which verses share a value, and proposed six theorems of which one was a
rearrangement. The one proved:

> **The old name stands at the exact center of the speech.** Of the 99 words of
> Genesis 17:1–8, the 50th, the exact middle word with 49 words on each side,
> is אברם (Abram), in the phrase 'your name shall no longer be called Abram'.
> Three words later comes the new name אברהם (Abraham).

- **Nothing found this way is taken as proved.** The tools and the prover are
  for finding things. A theorem built on a finding goes to the kernel like any
  other, and the judge is not shown the findings.
- **It costs more.** Each round of tool calls is another request to the model,
  with the conversation so far. The run above made its 12 calls in three
  rounds and a fourth request to write up; in all it took 9 requests and about
  31,000 output tokens, against 6 and 24,000 for a run without exploring.
  `--explore 6` is cheaper, and `--no-explore` skips the stage.
- **It is recorded.** Every call, its arguments and a shortened result are in
  `run.json` under `exploration`, with the model's notes. The Record at the end
  of a report says how many calls were made.

### Not repeating what is already proved

[Masorah](https://github.com/timhwang/masorah) is the shared library of
theorems that have been proved and kept. Every run consults it, so that work
already done is not done again:

- **Before proposing**, drash brings its copy of the library up to date and
  verifies its signature. The model is shown the entries most relevant to the
  passage and told not to propose them again.
- **Before judging**, each proposal's goal is compared with the library. One
  that is already there is marked, the judge is told, and it goes to the bottom
  of the ranking and is never attempted.
- **Before a result is accepted**, it is compared again. This matters for a
  goal with blanks: if the prover's first way of filling them is already in the
  library, the next way is taken, and if every way is there, the proposal is
  set aside and the next one tried.

The comparison is exact, not a judgement. A claim repeats the library when
every part of it (each side of an "and") is, in the kernel's spelling, a part
of some theorem there. The same idea in different words, or with its two sides
the other way round, is not caught mechanically; for those drash relies on the
model having been shown the library. The Record at the end of a report says
how many entries were consulted.

If the library cannot be fetched, the copy already on the machine is used. If
there is none, the run goes ahead and says that repeats were not checked.
`--no-library` skips all of this.

### Building on theorems already proved

A study can be pointed at particular theorems and asked to go further than
they do. This works alone, or together with a passage and a question:

```bash
drash --build-on 6                                   # entry 6 of masorah, on the passage it is about
drash --build-on 0006-shechem-spells-your-name       # the same entry, by its file
drash "Genesis 33" --build-on 6 --build-on 1         # two entries, read against another passage
drash --build-on mine.kab -q "What does the name hide?"   # a theorem file of your own, and a question
```

A theorem to build on is an entry of the shared library, named by its number
or its file, or a `.kab` file on your machine. A file of your own is checked by
the kernel first, and the run stops if any theorem in it is not proved.

What is read:

- **With a passage or a question,** those decide what is read, as they always
  do.
- **With theorems alone,** the study reads the passage they are filed under,
  if they share one. If they name several passages, or none, the field is the
  whole Torah and the model chooses what to read with the theorems before it.

The theorems are used in two ways.

- **They steer every stage.** The explorer, the proposer, the refiner and the
  judge are shown each theorem with its statement and its parts. The model is
  asked for theorems that extend one, sharpen it, or join it to something new
  in the text. The judge marks down a proposal that has nothing to do with
  them. The entries named are left out of the list the model is told not to
  repeat.
- **The proof cites them.** When the theorem that is proved contains an
  earlier statement, or one of its parts, spelled exactly, that part of the
  proof is replaced by a citation of the earlier theorem. The kernel then
  checks the whole again with the earlier theorem's file imported and checked
  in full. The new theorem rests on the earlier one formally: its certificate
  says so, and its file begins with the import.

```
import "masorah/0006-shechem-spells-your-name"

theorem shechem_weighs : permutation(שכם, שמך) and occurs(שמך, torah("Genesis 32:28")) and hechrachi(שכם) = 360
by split(part(shechem_spells_your_name.shechem_spells_your_name, 1), part(shechem_spells_your_name.shechem_spells_your_name, 2), decide)
```

Things to know:

- **Citing adds no proving power.** Every claim in the language can be decided
  by computing it, so the cited parts could have been worked out again. What a
  citation adds is the record that one result rests on another.
- **The match is by exact spelling,** the kernel's own rule. A theorem that
  carries an earlier one further in other words is still proved, but it cites
  nothing, and the report says so.
- **Restating is not enough.** A goal whose every part is already in the
  theorems named, or in the library, is never attempted.
- **The citation is drash's, and the kernel's to accept.** The prover works
  every part out for itself. drash then swaps in the citation and has the
  kernel check the result. If the kernel refuses it, the proof stands as the
  prover wrote it.

The report's Record lists each theorem named under "Builds on", with whether
the proof cites it. `drash submit` sends a theorem that cites library entries
as it is, and the library checks the citation again. A theorem that cites a
file of your own cannot be sent, because the library does not hold that file:
send that theorem first, then run again with `--build-on` and its entry
number.

### Keeping a result: `drash submit`

A run only writes files on your machine. If it proved something you want to
keep in [masorah](https://masorah.dev), send it as a second step:

```bash
drash "Genesis 22:1-14"        # read the report it prints
drash submit                   # if you like it: send that run's theorem and exegesis to masorah
```

`drash submit` takes the latest run in `runs/` that proved a theorem. It shows
the title, the passage and the theorem, then hands `theorem.kab` and
`report.md` to `remez submit`: the file is checked on your machine, sent as a
pull request, checked again by the library, and merged if clean. It waits for
the outcome and prints where the entry will appear on the site.

| | |
|---|---|
| `drash submit --list` | List the runs not yet in the library, newest first and numbered, five at a time, and choose one to send |
| `drash submit --list sent` | List the runs whose theorem is already in the library |
| `drash submit --list all` | List both together |
| `drash submit 3` | Send run number 3 from the list |
| `drash submit --dry-run` | Show and check what would be sent, and send nothing |
| `drash submit RUN` | Send a particular run by its folder, or its name inside `runs/` |
| `drash submit --passage "Genesis 32:29"` | File the entry under a narrower passage than the run's |
| `drash submit --title "…"` | Give the entry another title |
| `drash submit --no-wait` | Do not wait to see whether it merged |
| `drash submit --to NAME` | Another library than masorah |

After several runs, a plain `drash submit` still sends just one: the most
recent that proved a theorem. If your very latest run proved nothing, it says
so before showing the older one it found. To send an earlier run, find its
number with `--list` and give it:

```
$ drash submit --list
runs not yet sent, newest first (1 to 5 of 10)
  1  The gate and the tenth  [Genesis 28:10-22]
     20261210215206-genesis-28-10-22 · not sent
  2  My Name plus Yah is 365, my Remembrance plus Vah is 248, and 248 is Abraham  [Exodus 3:13-15]
     20261210211556-exodus-3-13-15 · not sent
  …
(6 already in the library: drash submit --list sent)
[Enter] next five · [number] send that run · [q] quit: 2

from runs/20261210211556-exodus-3-13-15
  My Name plus Yah is 365, my Remembrance plus Vah is 248, and 248 is Abraham
  Exodus 3:13-15
  theorem … : word(torah("Exodus 3:15"), 23) = שמי and …
send this to masorah? It is permanent once merged. [y/N]:
```

In a terminal the list waits for you. Enter shows the next five, `b` goes
back, a number chooses that run, and `q` leaves. A run chosen this way is
shown once more and sent only if you answer `y`. `drash submit 2` does the
same without the list, and without asking.

When the output is not a terminal (piped to a file, or run by a script), the
list prints one page and stops; `--page N` picks the page.

Only runs that are not yet in the library are numbered, since those are the
ones there is something to send from. A run counts as in the library if this
command sent it, or if the library already holds its theorem by any route.
Under `--list all` the unsent runs keep the same numbers and the others show
a dot.

Number 1 is always the latest unsent run, so the numbers change whenever a
new run proves something or a run is sent: look at the list just before you
use one.

Entries are permanent, so the choice is left to you and nothing is sent
without this command. A run that has been sent is marked (`submitted.json` in
its folder) and is refused a second time unless you add `--again`. The library
is also asked whether it already holds the theorem, in case it got there
another way, and if it does nothing is sent. Submitting
needs `git` and the GitHub command line `gh`, signed in to an account that is
a collaborator on the library.

### Sources: citations checked against the text

A model knows the tradition from memory, and memory invents: a reading gets
attributed to a commentator who never wrote it. So drash does not let the
model's memory stand as a citation. It works the way the proofs do: the model
proposes, and something mechanical decides.

1. **The sources are fetched first.** For each verse read, drash asks
   [Sefaria](https://www.sefaria.org) for everything linked to it, with its
   text. It keeps commentaries, midrash, Talmud, Kabbalah and Hasidic works
   written before 1920, and chooses up to about fifty: first the ones that
   themselves work on letters and numbers (shown at the place where they do),
   then the standard commentators, then the great midrashim.
2. **The model may cite only from those.** Each source has an id, and a
   citation gives the id and copies out the words relied on. Three things have
   to be cited this way:
   - **where a known theorem comes from**: the one source that teaches it;
   - **every book or sage named in "Why it was proposed"** (and in the plain
     statement), for a new theorem as much as a known one;
   - **every book or sage named in the exegesis**, likewise for both kinds.

   A new theorem has no source of its own to cite, since it claims that none
   exists. Its motivation and exegesis can still draw on what the tradition
   says about the same words, and then they must cite it.
3. **Every citation is checked.** The id must be one that was shown, and the
   quoted words must appear in that source's text, in Hebrew or in its English.
   Vowel points, accents, punctuation and letter case are ignored; the words
   and their order are not. A quotation shorter than ten letters is not
   accepted.
4. **What fails is dropped and reported.** A theorem whose citation fails is
   reported as "said to be known, but not confirmed". A failed citation in the
   motivation or the exegesis is left out of the report, which says how many
   were. If either names a source with no confirmed quotation behind it, the
   report says so, and says which. The judge is told of every such gap and
   counts it against the proposal, and in a refinement round the proposer is
   told to cite the source properly or stop naming it.

In the report, wherever "Why it was proposed" or the exegesis names a source
that was confirmed, the name is a link to that source's page. A Sources section
after the exegesis then lists each quotation. From a real run with `--style known`
([full report](examples/genesis-22-with-sources/report.md)), which proved that
the letter exchange Ibn Ezra reports does turn נסה ("tested") into נשא
("lifted up"):

> - **[Ibn Ezra on Genesis 22:1:1](https://www.sefaria.org/Ibn_Ezra_on_Genesis_22.1.1).** Ibn Ezra reports that some read the samekh as standing for shin and the heh as standing for alef in the word "tested." “כי הסמ"ך תחת שי"ן, והה"א תחת האל"ף”
> - **[Bereshit Rabbah 55:6](https://www.sefaria.org/Bereshit_Rabbah_55.6).** Rabbi Yosei the Galilean says God exalted Abraham like the banner on a ship. “גִּדְּלוֹ כַּנֵּס הַזֶּה שֶׁל סְפִינָה”
> - **[Bekhor Shor, Genesis 22:2:1](https://www.sefaria.org/Bekhor_Shor,_Genesis_22.2.1).** Bekhor Shor notes that some explain the word as God raising Abraham up and lifting him. “ויש מפרש נסה הגביהו ונשאו”

In that run all six proposals cited a source, all six quotations were found in
the text, and all five citations in the exegesis were confirmed.

A second run with `--style new`
([full report](examples/genesis-22-new-with-sources/report.md)) proved a new
connection: המריה ("Moriah") and ההרים ("the mountains") share their letters,
and no other word in the passage has their value. The theorem itself cites
nothing, being new. Its "Why it was proposed" paragraph names Ibn Ezra and Kli
Yakar, and both are cited and confirmed:

> - **[Ibn Ezra on Genesis 22:2:1](https://www.sefaria.org/Ibn_Ezra_on_Genesis_22.2.1).** Ibn Ezra says the Temple was later built on the mountain of the binding. “שם נבנה הבית”
> - **[Kli Yakar on Genesis 22:2:2](https://www.sefaria.org/Kli_Yakar_on_Genesis_22.2.2).** Kli Yakar says no creature but Abraham knew the secret of where the Temple would stand. “זוּלַת אַבְרָהָם יָדַע סוֹד זֶה”

Across the two rounds of that run the twelve proposals offered sixteen
citations for their motivations. All sixteen were found in the text, and no
motivation named a source without one.

**The methods are cited too, without the model.** The Sources section also
links each letter method the theorem uses to the chapter of the Ramak's *Pardes
Rimmonim*, Gate 30, that sets it out, for example
[30.8](https://www.sefaria.org/Pardes_Rimmonim_30.8) for the reckonings of
gematria. Those links come from remez's own catalogue of the tools, so they
cannot be invented. Sefaria has the book in Hebrew only.

What the check does and does not show:

| It shows | It does not show |
|---|---|
| The source exists, and was linked to this passage | That the source means what the model says it means |
| The quoted words are in the source, in that order | That no other source says it better, or first |
| Nothing was attributed from memory alone | Anything about sources Sefaria does not hold, or does not link to the verse |

So a confirmed citation is a place to look, with the words to look for. Follow
the link before leaning on it. "Not confirmed" means only that no fetched
source had the words; the teaching may still exist somewhere Sefaria does not
reach.

Fetching takes a few seconds per verse the first time and is free. Replies are
kept in `~/.cache/drash/sefaria` (or `$DRASH_CACHE`), so a passage is fetched
once. At most 45 verses are fetched for a run. The sources add to what the
model reads, which roughly doubles a run's input tokens. If Sefaria cannot be
reached, the run goes on without sources and says so. `--no-sources` skips all
of this.

Each text on Sefaria has its own licence (most used here are public domain),
and `run.json` records the licence of every source read.

### Resources: reference material the model can load

Some of what the tradition has built is a body of data, not one commentator's
remark on one verse. The seventy-two names of God, read from the three verses
that tell how the sea was split (Exodus 14:19-21), are the first example. drash
keeps such things as resources in [src/drash/resources](src/drash/resources),
one Markdown file each.

| Resource | What the file holds |
|---|---|
| [`seventy-two-names`](src/drash/resources/seventy-two-names.md) | How the names are derived from the three verses, and a table of the 72 names in order |

How it works:

- **The model is told what there is.** The explorer's and the proposer's
  instructions list every resource by name with a sentence on what it is.
- **The model decides whether to load one.** While exploring, proposing or
  refining it can call a tool, `load_resource`, and gets the file's text
  back. For the explorer the call is free: it does not count against
  `--explore`. Nothing loads a resource for the model: not the passage, and
  not a flag.
- **What it loads, it may use.** It can build theorems on the resource and
  speak of it in the statement, the motivation and the exegesis. A resource
  is taken as it stands and needs no citation. The proposer and the refiner
  are shown what was loaded earlier.
- **The report names it only if the theorem uses it.** Each proposal lists the
  resources it builds on. The Record names a resource only when the theorem
  that was proved builds on it, and only then is the writer of the exegesis
  shown it.

A resource is not checked during a run and has no sources attached. A theorem
built on one is still proved by the kernel, like any other.

To add a resource, add a Markdown file to the folder: a title on the first
line, then a paragraph saying in a sentence what it is, then the content.

### A segulah

A *segulah* (סגולה) is a text or practice traditionally held to bring
protection or a good outcome. With `--segulah`, drash chooses one at random
from a small set, recites it before the work begins (it is the first line of
the run's progress), and appends it to the end of the report with its
translation and source.

```bash
drash "Genesis 17" --segulah
```

| Text | Said for |
|---|---|
| The prayer of R. Nechunya ben HaKanah on entering the house of study (Berakhot 28b) | That no error come about through one's work |
| Psalm 119:18, "Open my eyes, that I may see wonders out of Your Torah" | Insight in study |
| Psalm 90:17, "Establish the work of our hands" | The success of work undertaken |
| Psalm 91:1, the opening of the "song against harm" | Protection |
| Numbers 6:24-26, the priestly blessing | Protection and peace |
| Genesis 48:16, "The angel who redeems me from all evil" | Protection from harm |
| The first line of Ana BeKoach | Its initials begin the forty-two-letter Name |
| Psalm 19:15, "May the words of my mouth be acceptable" | That one's words are well received |

The segulah is not shown to the model and plays no part in choosing or proving
a theorem. The Torah verses are read from the same text as everything else;
the others were checked against the editions on Sefaria. Hebrew is given
without vowels, and the four-letter Name is written ה׳. The set is `SEGULOT` in
[segulah.py](src/drash/segulah.py), and adding one is adding an entry there.

### What a run leaves behind

```
runs/20261210135739-torah-q-why-is-jacob-renamed-israel/
    report.md      the report, opening straight on the theorem: then its formal proof, the proof in plain words, the exegesis
    run.json       everything: every round's proposals with the judge's score and comments, the certificate, token use
    theorem.kab    the proved theorem as a file
```

`theorem.kab` stands on its own. It can be verified by the kernel with no model
and no prover involved:

```bash
remez check runs/20261210135739-torah-q-why-is-jacob-renamed-israel/theorem.kab --readable
```

It is also ready to share. [Masorah](https://github.com/timhwang/masorah) is
the common library of proved theorems; one command submits the theorem with
this report as its exegesis, and it is merged if the library's own check proves
it:

```bash
remez submit runs/20261210135739-torah-q-why-is-jacob-renamed-israel/theorem.kab \
    --exegesis runs/20261210135739-torah-q-why-is-jacob-renamed-israel/report.md
```

Once it is in, anyone's later theorems can import it and cite it by name.

### Long segments, and searching the text

A passage of up to about 6,000 letters (four chapters or so) is read whole. A
longer one, up to the whole Torah, is not given to the model in full. Instead:

- The model is shown an outline, one line per chapter, and chooses up to three
  passages to read closely. Those are loaded with their study sheets.
- It may also name up to eight Hebrew words to be looked up across the whole
  segment. For each it is told the word's value, how often it occurs, the forms
  it appears in with prefixes and suffixes attached, and where.

Its theorems may refer to any part of the segment, since the prover works on
the full text. Which passages were read, the model's reasons, and the words it
looked up are in `run.json`.

### From Python

```python
from drash import Claude, Settings, generate, lemmas, report, shelf

run = generate("Genesis 17:1-8", Claude(), Settings(candidates=6, rounds=1))
run = generate("Genesis 17:1-8", Claude(), Settings(style="new", explore=12))    # explore with the tools first
run = generate("Genesis 28:10-22", Claude(), Settings(style="simple"))             # one relation between two words
run = generate("Genesis 28:10-22", Claude(), Settings(style="simple,new"))         # one of each choice, combined
run = generate("Torah", Claude(), question="Why is Jacob renamed Israel?")
run = generate("Genesis 32", Claude(), library=shelf.load("masorah"))   # do not repeat the shared library
held = shelf.load("masorah")
run = generate("Genesis 32", Claude(), library=held,                    # build on entry 6, and cite it
               build_on=lemmas.resolve(["6"], held, "masorah", "https://masorah.dev"))
run.theorem["statement"], run.theorem["proof"]     # what was proved, or run.theorem is None
print(report.markdown(run))
```

## What to keep in mind

- **Only the theorem is proved.** The motivation and the exegesis are written
  by a model and can be wrong about the tradition. Their citations are checked
  for existence and wording, not for meaning: a confirmed quotation is really
  in the source, but the source may not mean what is drawn from it. The report
  does not mark the prose as machine-written, so say so if you pass one on,
  and follow a citation's link before relying on it.
- **The exegesis does not criticise its own argument.** That is by design: it
  presents a reading, and the critique is left to the reader. The judge's
  criticisms of each proposal, including the one chosen, are in `run.json`.
- **Proved does not mean significant.** A theorem can be true and trivial. The
  judge weighs substance, but the judge is a model too.
- **The judge and the proposer are the same model by default.** A different
  `--judge-model` gives a more independent opinion.
- **Refinement does not always raise the score.** Only the last round's
  proposals are ranked, and a revised proposal can score lower than its
  original. `run.json` keeps every round.
- **A hole can have many fillings.** The report says how many, because the more
  ways a goal can be satisfied, the less any one of them shows.
- **Results depend on the text and its conventions.** The proof in plain words
  ends with what the result rests on: the edition of the Torah, and any
  spelling or reckoning convention involved.

## How it is built

| File | What it holds |
|---|---|
| [pipeline.py](src/drash/pipeline.py) | The stages in order, and the two mechanical steps: the syntax check and the call to the prover |
| [prompts.py](src/drash/prompts.py) | What the model is told at each stage, the judge's brief and the two-part emphasis a style sets, and the reply formats |
| [passage.py](src/drash/passage.py) | Loading the text, the study sheet, the outline for long segments, and looking words up across the text |
| [llm.py](src/drash/llm.py) | The two ways the model is called (one request with a fixed reply shape; a conversation with tools), and token accounting |
| [report.py](src/drash/report.py) | The report, the full record, and the theorem file |
| [shelf.py](src/drash/shelf.py) | Reading the shared library, and deciding whether a claim is already in it |
| [lemmas.py](src/drash/lemmas.py) | The theorems a study is asked to build on: finding them, showing them to the model, and citing them in a proof |
| [resources/](src/drash/resources) | The resources the model can load while proposing, one Markdown file each, and the few lines that list and load them |
| [sources.py](src/drash/sources.py) | Fetching the traditional sources from Sefaria, choosing which to show, checking each quotation against its text, and the Ramak's chapter for each method |
| [segulah.py](src/drash/segulah.py) | The texts `--segulah` chooses from |
| [cli.py](src/drash/cli.py) | The command line |

A few details of how Claude is called, all in `llm.py`:

- Every request asks for a reply in a fixed JSON shape (structured outputs), so
  replies never need parsing by guesswork.
- Requests stream, so a long answer cannot time out.
- Requests opt in to server-side fallbacks: if a safety classifier declines a
  request, the API re-runs it on another model instead of failing the run.
- The system prompt of each stage is fixed text, including a guide to the claim
  language generated from the library, so it is cached across the calls of a run.

The tests run the whole pipeline against a scripted stand-in for the model, so
they need no network and cost nothing:

```bash
.venv/bin/python -m pytest
```

To change what counts as a good proposal, edit the judge's brief
(`JUDGE_SYSTEM`) or the emphasis lines (`_JUDGE_DEPTH`, `_JUDGE_TRADITION`) in `prompts.py`. To
change what the model knows how to write, nothing needs editing here: the
language guide follows remez.

## License

Released under the [MIT License](LICENSE).
