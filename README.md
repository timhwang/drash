# Drash

An AI-driven exegesis generator for the Torah. Give it a passage. Claude
proposes theorems about it that would be theologically interesting to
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
    P["a passage of the Torah"] --> A["Claude proposes theorems"]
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
   ordinary value, so the model does not do arithmetic in its head.
2. **Propose.** Claude proposes theorems. Each has a formal goal in the claim
   language of remez and a motivation in prose. A goal may
   contain holes (`?x`) for the prover to fill, so "which word of this chapter
   shares the value of this name?" is a valid theorem to propose.
3. **Judge.** A judge scores each proposal from 1 to 5 on theological interest,
   groundedness in the passage, specificity, formal soundness, and robustness
   (whether it would be more than a coincidence). The judge is told which goals
   failed to parse. It is not told, and is told not to guess, which are true.
4. **Refine.** The scores and comments go back to the proposer, which keeps,
   repairs or replaces each proposal. This repeats for `--rounds` rounds.
5. **Prove.** The proposals are tried in rank order. The prover fills any holes
   and finds witnesses; the kernel checks the result. If the best fails, the
   next is tried, up to `--attempts`. If none is proved, the report says so and
   claims nothing.
6. **Explain.** The proved theorem is retold in plain English by
   remez's narrator, and Claude writes a reflection of at most
   150 words on what it might mean, with one sentence stating exactly what was
   shown and no more.

## An example

From a real run on Genesis 17:1-8, the renaming of Abram
([full report](examples/genesis-17-1-8/report.md)):

> **The theorem: Abraham hidden in the creation, and only after the heh.**
> The letters of the new name אברהם rearrange to הבראם, found in Genesis 2:4 as
> בהבראם, while no word of Genesis 2:4 is a rearrangement of the old name אברם.

```
theorem : permutation(אברהם, הבראם) and occurs(בהבראם, torah("Genesis 2:4"))
          and (forall w in words(torah("Genesis 2:4")), not permutation(אברם, w))
by split(witness([4, 2, 3, 1, 5], decide), witness(5, decide), decide)
```

> **Exegesis** (written by the model). The midrash hears be-Avraham in
> be-hibar'am: the world was made for the sake of the one who would walk before
> God. What the checker confirms is modest but real. […] The negative part is
> weaker than it looks. It tests only whole words […] The spiritual reading,
> that covenant completes creation through a single added letter, belongs to the
> midrash. The computation shows only that its letters permit that reading in
> this edition.

The judge had already noticed the same weakness ("the negative clause is close
to vacuous"), and the report prints its comments on every proposal.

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

```bash
drash "Genesis 1:1-5"                         # a short passage, read whole
drash "Exodus 3" --candidates 8 --rounds 2    # more proposals, more refinement
drash Torah                                   # the model first chooses what to read closely
```

| Option | Default | Meaning |
|---|---|---|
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
example above took 5 calls and about 17,000 output tokens. More candidates and
more rounds cost more, roughly in proportion.

### What a run leaves behind

```
runs/20261210125813-genesis-17-1-8/
    report.md      the report: theorem, formal proof, proof in plain words, exegesis, how it was chosen
    run.json       everything: every round's proposals and scores, the certificate, token use
    theorem.kab    the proved theorem as a file
```

`theorem.kab` stands on its own. It can be verified by the kernel with no model
and no prover involved:

```bash
remez check runs/20261210125813-genesis-17-1-8/theorem.kab --readable
```

### Long segments

A passage of up to about 6,000 letters (four chapters or so) is read whole. A
longer one, up to the whole Torah, is not given to the model in full. The model
is shown an outline, one line per chapter, and chooses up to three passages to
read closely; those are loaded with their study sheets. Its theorems may still
refer to any part of the segment, since the prover works on the full text. The
report says which passages were read and why.

### From Python

```python
from drash import Claude, Settings, generate, report

run = generate("Genesis 17:1-8", Claude(), Settings(candidates=6, rounds=1))
run.theorem["statement"], run.theorem["proof"]     # what was proved, or run.theorem is None
print(report.markdown(run))
```

## What to keep in mind

- **Only the theorem is checked.** The motivation and the exegesis are written
  by a model and can be wrong about the tradition, including the sources they
  cite. Reports label them as such. Verify a citation before relying on it.
- **Proved does not mean significant.** A theorem can be true and trivial. The
  judge scores robustness and the report shows its criticism of every proposal,
  including the one chosen, but the judge is a model too.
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
| [passage.py](src/drash/passage.py) | Loading the text, the study sheet, and the outline for long segments |
| [llm.py](src/drash/llm.py) | The one way the model is called, and token accounting |
| [report.py](src/drash/report.py) | The report, the full record, and the theorem file |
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
