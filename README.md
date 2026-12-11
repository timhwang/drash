# Drash

An AI-driven exegesis generator for the Torah. Give it a passage, a question,
or both. Claude proposes theorems that would be theologically interesting to
investigate, a judge model scores them and the set is refined, and then the
best one is handed to [remez](../remez) to be proved, checked, and explained in
plain English. A very short exegesis of the result closes the report.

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
   passages to read closely and which words to look up across the text.
2. **Explore.** Claude is given remez's tools and a budget of calls, and works
   on the passage with them: what a word is worth under another reckoning, what
   a substitution turns it into, where else a value occurs, how rare a link is.
   What the tools return is computed, so the next stage can build on facts it
   could not have seen by eye.
3. **Propose.** Claude is shown the findings and what the shared library already holds, and proposes theorems that are not in it. Each has a formal goal in the claim
   language of remez, a motivation in prose, and a label saying whether it is
   a known teaching or a new finding. A goal may contain holes (`?x`) for the
   prover to fill, so "which word of this chapter shares the value of this
   name?" is a valid theorem to propose.
4. **Judge.** A judge scores each proposal from 1 to 5 on interest, substance
   (whether it is more than a coincidence and more than one word set against
   another), and novelty, and says whether the formal goal matches the plain
   statement. The judge is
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
   stands beside it, and weighing the argument is left to the reader.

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

## Known teachings and new findings

A theorem can state something the tradition already teaches, or something new.
Both are worth having, and they are different jobs: one confirms a reading, the
other looks for one. The proposer says which each proposal is, and names the
source of a known teaching. The judge checks that label for itself and scores
novelty. The report carries the result:

> *Known or new.* New: the model knows of no earlier source for it.

`--novelty` chooses which a run looks for:

| | What the proposer is asked for | Weight of novelty |
|---|---|---|
| `--novelty either` (default) | Both kinds | 20% |
| `--novelty new` | Mostly new connections, written as open goals for the prover to search | 35% |
| `--novelty known` | Known readings, stated precisely, each with its source | 0% |

The same passage shows the difference. On Genesis 17:1-8 with the default,
an earlier run's winner was the midrash that reads בהבראם ("when they were created") as "for
Abraham". With `--novelty new`
([report](examples/genesis-17-new-findings/report.md)) the top proposal was an
open search for an anagram of בריתי ("my covenant"); the prover found none, so
that was set aside, and the next was proved: תמים ("whole", God's charge to
Abram) rearranges to מתים ("dead", the Egyptians' cry in Exodus 12:33).

"New" means the model knows of no source. It can miss one, so treat the label
as a lead to check. New findings also fail more often, since a new fact has to
be found in the text and cannot be recalled; that is why they are best
proposed as open goals, and why a run may fall through to its second or third
candidate.

## Deep theorems and simple ones

A theorem can take on a lot or a little. `--style` chooses, and it is separate
from `--novelty`, so a run can ask for any combination.

| | What the proposer is asked for |
|---|---|
| `--style deep` (default) | Theorems that reach beyond one word against another: several facts that point the same way, a claim about a whole passage, a link that says how rare it is. At most two of a set may be plain rearrangements |
| `--style simple` | One clear relation between two words, stated in a line: a rearrangement, a substitution, an equal value |

The two styles on real passages:

> **Deep** (Genesis 17:1-8). Of the 99 words of the passage, the 50th, the
> exact middle word, is אברם (Abram), in the phrase 'your name shall no longer
> be called Abram'. Three words later comes the new name אברהם (Abraham).

> **Simple** (Genesis 28:10-22). The letters of שער ('gate', from 'this is the
> gate of heaven') rearrange into עשר ('a tenth', from Jacob's vow).

`--style simple` changes what is asked for at three points:

- **The proposer** is asked for single relations, and the limit on plain
  rearrangements is lifted.
- **The judge** is told to score substance on the strength of the relation
  alone (rearrangement strongest, then equal value with equal length, then
  equal value alone), without marking a theorem down for being a single
  relation. The weights of the scores do not change.
- **The exploration** is pointed at one-step links between the passage's key
  words and other words of the Torah, which is how a substitution that lands
  on a real word gets found.

`--style simple --no-explore` is the cheapest form, and is closest to how drash
worked before exploration existed.

## How proposals are scored

The judge gives each proposal three scores, each a whole number from 1 (poor)
to 5 (excellent), and answers one yes-or-no question. The overall score is the
weighted average of the three, so it also runs from 1 to 5. The weights depend
on `--novelty`:

| Score | In one line | either | new | known |
|---|---|---|---|---|
| Interest | Would a serious reader of this passage care? | 40% | 30% | 50% |
| Substance | Is it more than a coincidence, and more than one word against another? | 40% | 35% | 50% |
| Novelty | Is it already in the tradition? | 20% | 35% | 0% |

A proposal scoring 4, 3, 2 with the default settings gets 0.40×4 + 0.40×3 +
0.20×2 = 3.20. `--style` does not change the weights.

### Interest

Would establishing this tell a serious reader something about the passage, its
themes, or its place in the tradition? And does the theorem grow out of the
passage's own words and concerns?

- **Scores high:** a claim tied to what matters in the passage, such as a name
  being changed, a word that is repeated, or a phrase the commentators have
  puzzled over, with a motivation that explains why it matters.
- **Scores low:** a numerical curiosity with no bearing on what the passage is
  about, or a claim that could be attached to any passage.
- **Also counts against it:** a motivation that is inaccurate about the text or
  the tradition; a Hebrew word left untranslated, a term left unexplained, or a
  source cited without saying what it says, since the report is written for a
  general reader.
- **With a question,** interest is judged in relation to it. A proposal that
  does not bear on the question scores low however interesting it is otherwise.

### Substance

Is it more than a coincidence, and more than one word set against another by a
single move? The judge weighs two things together.

**How strong the relation is**, following the Ramak's ranking:

| Strength | Relation |
|---|---|
| Strong | The same letters in another order; exact equality of text |
| Moderate | Equal value with equal length |
| Weak | Equal value alone |
| Very weak | Reduced values; long chains of operations; a blank that many words could fill |

**How far the claim reaches:**

- **1:** a plain rearrangement of one word into another, or one equal value
  between two words, with nothing more. Also a claim that would hold of any
  text.
- **3:** two independent observations joined, or a substitution or fuller
  reckoning used with a reason for choosing it.
- **5:** several independent facts that point the same way; a link that says
  how rare it is (nothing else in the passage does this); or a claim about a
  whole passage: every, none, the only, exactly this many.

Reach is not length. A long chain of operations with no reason behind each
step is weak, however many steps it has.

This is the score that keeps a run from settling on the easiest kind of
theorem. With `--style simple` the judge is told to score it on strength alone
and not to mark a theorem down for being a single relation.

### Novelty

Is this a connection not already found in the tradition?

- **1:** it restates a well-known teaching. A proposal that is already in the
  shared library also scores 1.
- **3:** it tests a known idea in a new way, or extends it.
- **5:** the judge cannot place it in any source it knows.

The proposer labels each proposal known or new, and names a source for a known
one. The judge checks that label for itself: a proposal labelled new that is in
fact a familiar teaching is scored low, and a source that looks invented is
called out.

Novelty is not merit on its own. A connection nobody has noticed may be
unnoticed because it is a coincidence, and the judge records that under
substance, not by marking novelty down. The score is also only as good as the
model's knowledge: it means "the model cannot place this", not "nobody has
said it".

### Does the goal match the statement?

Each proposal has a formal goal and a plain statement of it. The judge answers
yes or no: does the goal say what the statement says, no more and no less, in
a form the prover can settle?

- **No, if** the goal claims something different from the statement, leaves out
  part of what the statement asserts, or does not parse.
- **It is not averaged into the score.** A proposal that fails is ranked below
  every proposal that passes, and in a refinement round the proposer is told
  to repair it.
- **It is not a judgement of truth.** It asks only whether the two halves of
  the proposal say the same thing.

This matters because the report prints the plain statement beside the proof. If
the two differ, a reader would be told one thing was proved when another was.

### What to know about the score

- **It is a model's opinion.** The numbers come from one request to the judge
  model, which sees all the proposals together. Run it again and they will
  differ somewhat.
- **It says nothing about truth.** The judge is told not to work out whether a
  theorem holds. A high score means "worth trying", and the kernel then decides.
- **Some things outrank it.** A goal that does not parse is never attempted. One
  already in the library is never attempted either. One that does not match
  its statement is tried only after those that do.
- **It is kept short on purpose.** An earlier version had seven scores. Across
  eleven runs they moved together, and three scores chose the same winner
  every time. The judge's written critique and suggestion, which the
  refinement round runs on, say what the numbers leave out.

The score is used for two things: it is sent back to the proposer, with the
judge's comments, for the refinement round; and it sets the order in which
theorems are tried. The weights are `WEIGHTS` in
[prompts.py](src/drash/prompts.py), and the criteria are in the judge's prompt
in the same file. Every proposal's scores and comments are kept in `run.json`.

## Setup

Python 3.10 or later. This project uses remez as a library, so
install that first, from its folder or from its repository:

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

Start from a passage, from a question, or from both:

```bash
drash "Genesis 1:1-5"                                          # a passage
drash --question "Why is Jacob renamed Israel?"                # a question, across the whole Torah
drash "Genesis 32" --question "Why is Jacob renamed Israel?"   # a question, within one passage
drash Torah                                                    # everything, with no question
drash "Genesis 17" --novelty new                               # look for connections not in the tradition
drash "Genesis 17" --style simple                              # one relation between two words, stated in a line
drash "Genesis 17" --style simple --novelty new                # both at once
```

With a question, every stage works toward it: the model chooses what to read
with the question in mind, proposes theorems that bear on it, the judge marks
down proposals that do not, and the reflection speaks to it.

| Option | Default | Meaning |
|---|---|---|
| `-q`, `--question TEXT` | none | An open question to start from. With no passage given, the whole Torah is the field |
| `--novelty KIND` | `either` | Look for `new` findings, `known` teachings, or `either` |
| `--style KIND` | `deep` | `deep` theorems that reach beyond one word against another, or `simple` ones that state one relation |
| `--explore N` | 12 | Tool calls the model may make to explore the passage before proposing. See below |
| `--no-explore` | | Propose from the text alone, with no tools |
| `--library NAME` | `masorah` | The shared library to consult so that the run does not repeat it. See below |
| `--no-library` | | Do not consult a library |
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
    run.json       everything: every round's proposals, scores and comments, the certificate, token use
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
from drash import Claude, Settings, generate, report, shelf

run = generate("Genesis 17:1-8", Claude(), Settings(candidates=6, rounds=1))
run = generate("Genesis 17:1-8", Claude(), Settings(novelty="new", explore=12))  # explore with the tools first
run = generate("Genesis 28:10-22", Claude(), Settings(style="simple"))             # one relation between two words
run = generate("Torah", Claude(), question="Why is Jacob renamed Israel?")
run = generate("Genesis 32", Claude(), library=shelf.load("masorah"))   # do not repeat the shared library
run.theorem["statement"], run.theorem["proof"]     # what was proved, or run.theorem is None
print(report.markdown(run))
```

## What to keep in mind

- **Only the theorem is checked.** The motivation and the exegesis are written
  by a model and can be wrong about the tradition, including the sources they
  cite. The report does not mark them as machine-written, so say so if you pass
  one on, and verify a citation before relying on it.
- **The exegesis does not criticise its own argument.** That is by design: it
  presents a reading, and the critique is left to the reader. The judge's
  criticisms of each proposal, including the one chosen, are in `run.json`.
- **Proved does not mean significant.** A theorem can be true and trivial. The
  judge scores substance, but the judge is a model too.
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
| [prompts.py](src/drash/prompts.py) | What the model is told at each stage, the judge's criteria and weights, and the reply formats |
| [passage.py](src/drash/passage.py) | Loading the text, the study sheet, the outline for long segments, and looking words up across the text |
| [llm.py](src/drash/llm.py) | The two ways the model is called (one request with a fixed reply shape; a conversation with tools), and token accounting |
| [report.py](src/drash/report.py) | The report, the full record, and the theorem file |
| [shelf.py](src/drash/shelf.py) | Reading the shared library, and deciding whether a claim is already in it |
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

To change what counts as a good proposal, edit the judge's criteria and the
`WEIGHTS` in `prompts.py`. To change what the model knows how to write, nothing
needs editing here: the language guide follows remez.
