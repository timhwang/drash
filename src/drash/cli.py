"""Command line.  Run ``drash --help``."""
from __future__ import annotations

import argparse
import sys

import anthropic

from . import prompts, report
from .llm import DEFAULT_MODEL, Claude, ModelCutOff, ModelRefused
from . import shelf
from .pipeline import Settings, generate

EPILOG = """\
examples:
  drash "Genesis 1:1-5"
  drash "Exodus 3" --candidates 8 --rounds 2
  drash Torah                       the model first chooses passages to read closely

  drash "Genesis 17" --style new     look for connections not already in the tradition
  drash "Genesis 17" --style simple  one relation between two words, e.g. a rearrangement
  drash "Genesis 17" --style deep    several facts together, or a claim about the whole passage
  drash "Genesis 17" --style simple,new   one of each pair can be combined

  starting from a question:
  drash --question "Why is Jacob renamed Israel?"                 across the whole Torah
  drash "Genesis 32" --question "Why is Jacob renamed Israel?"    within one passage

Each run makes several requests to the Claude API and is billed to your account.
Credentials come from the environment: run `ant auth login`, or set ANTHROPIC_API_KEY.
"""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="drash", epilog=EPILOG, formatter_class=argparse.RawDescriptionHelpFormatter,
        description="Have Claude propose theorems about a passage of the Torah, refine them against a judge, "
                    "prove the best with remez, and write a short exegesis of the result.")
    parser.add_argument("reference", nargs="?",
                        help='a segment of the Torah, e.g. "Genesis 1:1-5", "Exodus 3", "Torah" '
                             "(default with --question: the whole Torah)")
    parser.add_argument("-q", "--question", metavar="TEXT",
                        help="an open question to start from; the model chooses what to read and proposes "
                             "theorems that bear on it")
    parser.add_argument("--style", action="append", metavar="KIND",
                        help="what the study puts first, as two independent choices. Depth: 'simple' (one relation "
                             "between two words) or 'deep' (several facts together, or a claim about a whole "
                             "passage). Tradition: 'new' (findings not in it) or 'known' (teachings already in "
                             "it). Give one, or one of each joined by a comma: --style simple,new. "
                             "'default' (the default): no particular emphasis")
    parser.add_argument("--candidates", type=int, default=6, help="theorems to propose (default 6)")
    parser.add_argument("--rounds", type=int, default=1, help="rounds of refinement against the judge (default 1)")
    parser.add_argument("--attempts", type=int, default=3,
                        help="how many of the ranked theorems to try to prove before giving up (default 3)")
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"model that proposes and writes (default {DEFAULT_MODEL})")
    parser.add_argument("--judge-model", default=DEFAULT_MODEL, help=f"model that judges (default {DEFAULT_MODEL})")
    parser.add_argument("--effort", default="high", choices=("low", "medium", "high", "xhigh", "max"),
                        help="how hard the model thinks when proposing and judging (default high)")
    parser.add_argument("--explore", type=int, default=12, metavar="N",
                        help="tool calls the model may make to explore the passage before proposing: values, "
                             "substitutions, searches (default 12; each adds to the cost of a run)")
    parser.add_argument("--no-explore", action="store_true", help="propose from the text alone, with no tools")
    parser.add_argument("--library", default=shelf.DEFAULT, metavar="NAME",
                        help="the shared library of proved theorems to consult, so that the run does not repeat "
                             f"what is already there (default {shelf.DEFAULT}); it is brought up to date first")
    parser.add_argument("--no-library", action="store_true", help="do not consult a library")
    parser.add_argument("--segulah", action="store_true",
                        help="open the work with a segulah, a short traditional text said for protection and a good "
                             "outcome, chosen at random from a small set; it is appended to the report")
    parser.add_argument("--out", default="runs", metavar="DIR", help="folder for the run's files (default ./runs)")
    parser.add_argument("--quiet", action="store_true", help="do not print progress or the report")
    args = parser.parse_args(argv)
    if min(args.candidates, args.attempts) < 1 or args.rounds < 0:
        parser.error("--candidates and --attempts must be at least 1, and --rounds at least 0")
    if not args.reference and not args.question:
        parser.error('give a segment of the Torah, a --question, or both')
    reference = args.reference or "Torah"

    try:
        style = prompts.style_name(",".join(args.style or ["default"]))
    except ValueError as error:
        parser.error(str(error).replace("style: ", "--style: ", 1))
    settings = Settings(candidates=args.candidates, rounds=args.rounds, attempts=args.attempts, model=args.model,
                        judge_model=args.judge_model, effort=args.effort, style=style,
                        segulah=args.segulah, explore=0 if args.no_explore else max(args.explore, 0))
    log = (lambda message: None) if args.quiet else (lambda message: print(message, file=sys.stderr))
    try:
        held = None if args.no_library else shelf.load(args.library, log)
        run = generate(reference, Claude(), settings, log, question=args.question, library=held)
    except ValueError as error:  # a reference that is not in the Torah
        hint = "" if args.question else f'; to ask a question instead, use: drash --question "{reference}"'
        return _fail(f"{error}{hint}")
    except (ModelRefused, ModelCutOff) as error:
        return _fail(str(error))
    except anthropic.AuthenticationError:
        return _fail("the API did not accept the credentials; run `ant auth login`, or set ANTHROPIC_API_KEY")
    except anthropic.PermissionDeniedError as error:
        return _fail(f"this account may not use that model or feature: {error.message}")
    except anthropic.NotFoundError as error:
        return _fail(f"no such model: {error.message}")
    except anthropic.RateLimitError:
        return _fail("rate limited by the API even after retrying; wait a little and run it again")
    except anthropic.APIStatusError as error:
        return _fail(f"the API returned an error ({error.status_code}): {error.message}")
    except anthropic.APIConnectionError:
        return _fail("could not reach the API; check the network connection")

    folder = report.save(run, args.out)
    if not args.quiet:
        print(report.markdown(run))
    print(f"saved to {folder}", file=sys.stderr)
    return 0 if run.theorem else 2


def _fail(message: str) -> int:
    print(f"error: {message}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
