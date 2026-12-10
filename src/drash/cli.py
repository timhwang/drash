"""Command line.  Run ``drash --help``."""
from __future__ import annotations

import argparse
import sys

import anthropic

from . import report
from .llm import DEFAULT_MODEL, Claude, ModelCutOff, ModelRefused
from .pipeline import Settings, generate

EPILOG = """\
examples:
  drash "Genesis 1:1-5"
  drash "Exodus 3" --candidates 8 --rounds 2
  drash Torah                       the model first chooses passages to read closely

Each run makes several requests to the Claude API and is billed to your account.
Credentials come from the environment: run `ant auth login`, or set ANTHROPIC_API_KEY.
"""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="drash", epilog=EPILOG, formatter_class=argparse.RawDescriptionHelpFormatter,
        description="Have Claude propose theorems about a passage of the Torah, refine them against a judge, "
                    "prove the best with remez, and write a short exegesis of the result.")
    parser.add_argument("reference", help='a segment of the Torah, e.g. "Genesis 1:1-5", "Exodus 3", "Torah"')
    parser.add_argument("--candidates", type=int, default=6, help="theorems to propose (default 6)")
    parser.add_argument("--rounds", type=int, default=1, help="rounds of refinement against the judge (default 1)")
    parser.add_argument("--attempts", type=int, default=3,
                        help="how many of the ranked theorems to try to prove before giving up (default 3)")
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"model that proposes and writes (default {DEFAULT_MODEL})")
    parser.add_argument("--judge-model", default=DEFAULT_MODEL, help=f"model that judges (default {DEFAULT_MODEL})")
    parser.add_argument("--effort", default="high", choices=("low", "medium", "high", "xhigh", "max"),
                        help="how hard the model thinks when proposing and judging (default high)")
    parser.add_argument("--out", default="runs", metavar="DIR", help="folder for the run's files (default ./runs)")
    parser.add_argument("--quiet", action="store_true", help="do not print progress or the report")
    args = parser.parse_args(argv)
    if min(args.candidates, args.attempts) < 1 or args.rounds < 0:
        parser.error("--candidates and --attempts must be at least 1, and --rounds at least 0")

    settings = Settings(args.candidates, args.rounds, args.attempts, args.model, args.judge_model, args.effort)
    log = (lambda message: None) if args.quiet else (lambda message: print(message, file=sys.stderr))
    try:
        run = generate(args.reference, Claude(), settings, log)
    except ValueError as error:  # a reference that is not in the Torah
        return _fail(str(error))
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
