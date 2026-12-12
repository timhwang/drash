"""Command line.  Run ``drash --help``."""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

import anthropic
from remez import library as libraries

from . import lemmas, prompts, report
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

  building on theorems already proved, alone or with a passage or a question:
  drash --build-on 6                                 entry 6 of masorah, on the passage it is about
  drash "Genesis 33" --build-on 6 --build-on 1       two entries, read against another passage
  drash --build-on mine.kab -q "What does the name hide?"   a theorem file of your own

  when a run has proved something you want to keep:
  drash submit                      send the latest run's theorem and exegesis to masorah
  drash submit --dry-run            show what would be sent, and send nothing

Each run makes several requests to the Claude API and is billed to your account.
It also reads the traditional sources linked to the passage from Sefaria, which is free.
Credentials come from the environment: run `ant auth login`, or set ANTHROPIC_API_KEY.
"""


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv[:1] == ["submit"]:
        return submit(argv[1:])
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
    parser.add_argument("--build-on", action="append", metavar="THEOREM", dest="build_on",
                        help="a theorem already proved, for the study to build on: an entry of the library by its "
                             "number (6) or its file (0006-shechem-spells-your-name), or a theorem file of your own "
                             "(mine.kab). Every stage is shown it and asked to go further; where the new theorem "
                             "restates it, or a part of it, the proof cites it. May be given more than once. Alone, "
                             "with no segment and no question, the study reads the passage the theorems are about")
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
    parser.add_argument("--no-sources", action="store_true",
                        help="do not fetch the traditional sources linked to the passage from Sefaria. Without "
                             "them no source is cited, and a teaching said to be known is reported as unconfirmed")
    parser.add_argument("--segulah", action="store_true",
                        help="open the work with a segulah, a short traditional text said for protection and a good "
                             "outcome, chosen at random from a small set; it is appended to the report")
    parser.add_argument("--out", default="runs", metavar="DIR", help="folder for the run's files (default ./runs)")
    parser.add_argument("--quiet", action="store_true", help="do not print progress or the report")
    args = parser.parse_args(argv)
    if min(args.candidates, args.attempts) < 1 or args.rounds < 0:
        parser.error("--candidates and --attempts must be at least 1, and --rounds at least 0")
    if not args.reference and not args.question and not args.build_on:
        parser.error('give a segment of the Torah, a --question, theorems to --build-on, or any of these together')

    try:
        style = prompts.style_name(",".join(args.style or ["default"]))
    except ValueError as error:
        parser.error(str(error).replace("style: ", "--style: ", 1))
    settings = Settings(candidates=args.candidates, rounds=args.rounds, attempts=args.attempts, model=args.model,
                        judge_model=args.judge_model, effort=args.effort, style=style,
                        segulah=args.segulah, explore=0 if args.no_explore else max(args.explore, 0),
                        sources=not args.no_sources)
    log = (lambda message: None) if args.quiet else (lambda message: print(message, file=sys.stderr))
    try:
        held = None if args.no_library else shelf.load(args.library, log)
        entries = [item for item in args.build_on or [] if not pathlib.Path(item).expanduser().is_file()]
        # an entry of the library is found in its list, which is read for that even when the library is not consulted
        listed = held or (shelf.load(args.library, lambda message: None) if entries else None)
        build_on = lemmas.resolve(args.build_on, listed, args.library, report.LIBRARY_SITES.get(args.library))
    except lemmas.LemmaError as error:
        return _fail(str(error))
    about = list(dict.fromkeys(lemma["passage"] for lemma in build_on if lemma["passage"]))
    # with theorems alone: the passage they are about if they share one, else the whole Torah, the model choosing
    reference = args.reference or (about[0] if len(about) == 1 and not args.question else "Torah")
    try:
        run = generate(reference, Claude(), settings, log, question=args.question, library=held, build_on=build_on)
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
    if run.theorem:
        where = "" if args.out == "runs" else f" --out {args.out}"
        print(f"to add it to the shared library, if you want it there: drash submit{where}", file=sys.stderr)
    return 0 if run.theorem else 2


SUBMITTED = "submitted.json"  # left in a run's folder once it has been sent, so that it is not sent twice


def runs(out: str | pathlib.Path) -> list[pathlib.Path]:
    """Every run kept in a folder, newest first.  A run's folder opens with the time it started."""
    folder = pathlib.Path(out)
    return sorted((run for run in folder.iterdir() if run.is_dir() and (run / "report.md").is_file()),
                  reverse=True) if folder.is_dir() else []


def proved(out: str | pathlib.Path) -> list[pathlib.Path]:
    """The runs in a folder that proved a theorem, newest first.  Number 1 in ``drash submit --list`` is the first."""
    return [run for run in runs(out) if (run / "theorem.kab").is_file()]


def latest(out: str | pathlib.Path) -> pathlib.Path | None:
    """The most recent run in a folder that proved a theorem, or None."""
    return next(iter(proved(out)), None)


def _sent(run: pathlib.Path) -> dict | None:
    """What a run was sent as, if it has been sent."""
    try:
        return json.loads((run / SUBMITTED).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _claim(run: pathlib.Path) -> str:
    """The statement of a run's theorem, as its file has it."""
    stated = next((line for line in (run / "theorem.kab").read_text(encoding="utf-8").splitlines()
                   if line.startswith("theorem ")), "")
    return stated.split(" : ", 1)[1] if " : " in stated else ""


def _about(run: pathlib.Path) -> tuple[str, str]:
    """A run's title and passage: from its theorem file, or for an older run from its report and its record."""
    said = libraries.header((run / "theorem.kab").read_text(encoding="utf-8"))
    title, passage = said.get("title") or "", said.get("passage") or ""
    if not (title and passage):  # an older run: its record knows which proposal was proved, and on what passage
        try:
            record = json.loads((run / "run.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            record = {}
        chosen = next((c for c in record.get("candidates") or [] if c.get("id") == record.get("chosen")), {})
        title = title or str(chosen.get("title") or "")
        passage = passage or str(record.get("reference") or "")
    if not title:
        heading = next((line for line in (run / "report.md").read_text(encoding="utf-8").splitlines()
                        if line.startswith("# ")), "")
        title = heading[2:].removeprefix("The theorem:").strip()
    return title or "(untitled)", passage or "no passage"


PAGE = 5  # how many runs a page of the list shows
SHOW = ("unsent", "sent", "all")  # what the list can show; the first is what it shows unless told otherwise


def _state(run: pathlib.Path, held: dict | None) -> tuple[bool, str]:
    """Whether a run's theorem is in the library already, and how to say so."""
    sent = _sent(run)
    if sent:
        return True, f"sent as {pathlib.PurePosixPath(sent.get('file') or '?').stem}"
    there = shelf.repeats(_claim(run), held or {})
    return (True, f"already in the library as {there}") if there else (False, "not sent")


def unsent(out: str | pathlib.Path, held: dict | None = None) -> list[pathlib.Path]:
    """The runs that proved a theorem the library does not hold yet, newest first.

    These are the runs ``drash submit --list`` numbers, and ``drash submit 3`` sends the third of them.
    ``held`` is what the library holds (:func:`drash.shelf.known`).
    """
    return [run for run in proved(out) if not _state(run, held)[0]]


def listing(out: str | pathlib.Path, page: int = 1, held: dict | None = None, show: str = "unsent",
            hints: bool = True) -> str:
    """One page of the runs that proved a theorem, newest first.

    ``show`` is "unsent" (those the library does not hold yet), "sent" (those it does) or "all".  Unsent
    runs carry a number, counted from the newest: that is the number ``drash submit`` takes.  A run that
    is already in the library has none, since there is nothing left to send.  ``hints`` adds the line
    that says how to send one and how to see the next page; the interactive list says that itself.
    """
    everything = proved(out)
    waiting = unsent(out, held)
    number = {run: place for place, run in enumerate(waiting, 1)}
    found = {"unsent": waiting, "sent": [run for run in everything if run not in number], "all": everything}[show]
    where = "" if str(out) == "runs" else f" --out {out}"
    others = {"unsent": (len(everything) - len(waiting), "already in the library", "sent"),
              "sent": (len(waiting), "not sent yet", "unsent"), "all": (0, "", "")}[show]
    pointer = (f"({others[0]} {others[1]}: drash submit --list{'' if others[2] == SHOW[0] else ' ' + others[2]}{where})"
               if others[0] else "")
    if not found:
        nothing = {"unsent": "no run is waiting to be sent", "sent": "no run has been sent",
                   "all": f"no run in {out} has proved a theorem"}[show]
        return nothing + (f"\n{pointer}" if pointer else "")
    pages = (len(found) + PAGE - 1) // PAGE
    page = min(max(page, 1), pages)
    first = (page - 1) * PAGE
    heading = {"unsent": "runs not yet sent", "sent": "runs already in the library", "all": "all runs that proved a theorem"}[show]
    lines = [f"{heading}, newest first ({first + 1} to {min(first + PAGE, len(found))} of {len(found)})"]
    for run in found[first:first + PAGE]:
        title, passage = _about(run)
        title = title if len(title) <= 84 else title[:83] + "…"
        mark = f"{number[run]:>3}" if run in number else "  ·"
        lines.append(f"{mark}  {title}  [{passage}]\n"
                     f"     {run.name} · {_state(run, held)[1]}"
                     + ("  <- a plain drash submit sends this one" if run in number and run == everything[0] else ""))
    more = f"older: drash submit --list{'' if show == 'unsent' else ' ' + show} --page {page + 1}{where}" if page < pages else ""
    send = f"to send one: drash submit NUMBER{where}" if any(run in number for run in found[first:first + PAGE]) else ""
    if hints and (send or more):
        lines.append("      ".join(part for part in (send, more) if part))
    if pointer:
        lines.append(pointer)
    return "\n".join(lines)


def _interactive() -> bool:
    """Whether someone is at a terminal to be asked: both what is typed and what is printed go to one."""
    return sys.stdin.isatty() and sys.stdout.isatty()


def browse(out: str | pathlib.Path, held: dict | None = None, show: str = "unsent", page: int = 1,
           ask=None, say=print) -> str | None:
    """Show the list a page at a time and let the reader choose: the number of a run to send, or None.

    Enter shows the next page, b the one before, a number chooses that run, and q (or the end of the
    input) leaves.
    """
    ask = ask or (lambda prompt: input(prompt))  # looked up when asked, not when this was defined
    waiting = unsent(out, held)
    count = len({"unsent": waiting, "sent": [run for run in proved(out) if run not in waiting], "all": proved(out)}[show])
    pages = max(1, (count + PAGE - 1) // PAGE)
    page = min(max(page, 1), pages)
    while True:
        say(listing(out, page, held, show, hints=False))
        if not count:
            return None
        keys = (["[Enter] next five"] if page < pages else []) + (["[b] back"] if page > 1 else []) \
            + (["[number] send that run"] if waiting else []) + ["[q] quit"]
        while True:
            try:
                typed = ask(" · ".join(keys) + ": ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                say("")
                return None
            if typed in ("q", "quit", "exit") or (typed == "" and page == pages):
                return None
            if typed == "" and page < pages:
                page += 1
                break
            if typed in ("b", "back") and page > 1:
                page -= 1
                break
            if typed.isdigit() and 1 <= int(typed) <= len(waiting):
                return typed
            say(f"there is no run number {typed}; the unsent runs are numbered 1 to {len(waiting)}"
                if typed.isdigit() and waiting else "type a number from the list, Enter, or q")
        say("")


def submit(argv: list[str]) -> int:
    """``drash submit``: send a run's theorem, with its report as the exegesis, to the shared library."""
    parser = argparse.ArgumentParser(
        prog="drash submit",
        description="Send a run's theorem to the shared library, with its report as the exegesis. With no run "
                    "named, the latest run that proved a theorem is sent. The library checks the theorem again; if "
                    "it is clean the entry merges by itself, and it is permanent. Needs git and the GitHub command "
                    "line (gh), signed in to an account that is a collaborator on the library.")
    parser.add_argument("run", nargs="?", help="which run: its number in --list (1 is the latest not yet sent), its "
                                               "folder, or its name inside --out (default: the latest run that "
                                               "proved a theorem)")
    parser.add_argument("--out", default="runs", metavar="DIR", help="where runs are kept (default ./runs)")
    parser.add_argument("--to", default=shelf.DEFAULT, metavar="LIBRARY", help=f"the library (default {shelf.DEFAULT})")
    parser.add_argument("--title", help="a title for the entry, in place of the theorem's own")
    parser.add_argument("--passage", help="the passage the entry is filed under, in place of the run's")
    parser.add_argument("--dry-run", action="store_true", help="show what would be sent, check it, and send nothing")
    parser.add_argument("--no-wait", action="store_true", help="do not wait to see whether it merged")
    parser.add_argument("--again", action="store_true", help="send a run that has been sent before")
    parser.add_argument("--list", nargs="?", const=SHOW[0], choices=SHOW, metavar="WHICH",
                        help=f"list runs that proved a theorem, newest first, {PAGE} at a time. WHICH is 'unsent' "
                             "(the default: those not yet in the library, numbered for sending), 'sent' (those "
                             "already there) or 'all'. In a terminal the list waits for you: Enter for the next "
                             "page, a number to send that run, q to leave. Elsewhere it prints one page and stops")
    parser.add_argument("--page", type=int, default=1, metavar="N", help="with --list: which page to show, or to start on (default 1)")
    args = parser.parse_args(argv)
    held = shelf.known(shelf.load(args.to, lambda message: None))  # what the library holds now
    chosen_from_list = False
    if args.list:
        if not _interactive():
            print(listing(args.out, args.page, held, args.list))
            return 0
        args.run = browse(args.out, held, args.list, args.page)
        if args.run is None:
            return 0
        chosen_from_list = True
        print()

    if args.run and args.run.isdigit() and len(args.run) <= 4:  # a number from the list of unsent runs
        found = unsent(args.out, held)
        if not 1 <= int(args.run) <= len(found):
            return _fail(f"there is no run number {args.run}: " + (f"the list of unsent runs goes from 1 to {len(found)}"
                                                                 if found else "no run is waiting to be sent")
                         + "; see drash submit --list")
        folder = found[int(args.run) - 1]
    elif args.run:
        folder = pathlib.Path(args.run)
        folder = folder if folder.is_dir() else pathlib.Path(args.out) / args.run
        if not folder.is_dir():
            return _fail(f"there is no run at {args.run}, nor in {args.out}")
    else:
        folder = latest(args.out)
        if folder is None:
            return _fail(f"no run in {args.out} has proved a theorem; run drash on a passage first")
        passed_over = [run for run in runs(args.out) if run.name > folder.name]
        if passed_over:  # the reader may think "the latest run" means the one they just watched fail
            print(f"note: your latest run ({passed_over[0].name}) proved nothing"
                  + (f", nor did the {len(passed_over) - 1} before it" if len(passed_over) > 1 else "")
                  + ". This is the most recent run that proved a theorem:")
    theorem, exegesis = folder / "theorem.kab", folder / "report.md"
    if not theorem.is_file():
        return _fail(f"{folder} proved no theorem, so there is nothing to send")
    sent = folder / SUBMITTED
    before = _sent(folder)
    if before and not args.again and not args.dry_run:
        return _fail(f"this run was already sent, as {before.get('file')} ({before.get('url')}). "
                     "To send it once more, add --again; to see your other runs, drash submit --list")

    outside = [target for target in re.findall(r'^\s*import\s+"([^"]+)"', theorem.read_text(encoding="utf-8"), re.M)
               if not target.replace("\\", "/").startswith(f"{args.to}/")]
    if outside:  # the proof cites a theorem the library does not hold, so the library could not check it
        return _fail(f"this theorem's proof cites {', '.join(outside)}, which is not in {args.to}. Send that theorem "
                     f"first, then run drash again with --build-on and its entry number, so that the proof cites the "
                     "entry.")
    said = libraries.header(theorem.read_text(encoding="utf-8"))
    stated = next((line for line in theorem.read_text(encoding="utf-8").splitlines() if line.startswith("theorem ")), "")
    claim = _claim(folder)
    print(f"from {folder}")
    print(f"  {args.title or said.get('title') or '(untitled)'}")
    print(f"  {args.passage or said.get('passage') or '(no passage)'}")
    print(f"  {stated}")
    # The mark above only records what this command sent. The library itself is asked too, in case the
    # theorem got there another way (remez submit, or someone else's run).
    already = shelf.repeats(claim, held) if claim else ""
    if already and not args.again:
        return _fail(f"the library already holds this theorem, as {already}. Nothing was sent. "
                     "(To send it all the same, add --again.)")
    if chosen_from_list and not args.dry_run:  # picked from the list a moment ago: one more look before it is permanent
        try:
            agreed = input(f"send this to {args.to}? It is permanent once merged. [y/N]: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            agreed = ""
        if agreed not in ("y", "yes"):
            print("nothing was sent")
            return 0
    try:
        result = libraries.submit(libraries.get(args.to), theorem, exegesis=exegesis if exegesis.is_file() else None,
                                  title=args.title, passage=args.passage, dry_run=args.dry_run,
                                  wait=not args.no_wait, log=print)
    except libraries.LibraryError as error:
        return _fail(str(error))
    if args.dry_run:
        return 0
    sent.write_text(json.dumps({key: result.get(key) for key in ("number", "file", "url", "state", "pull_request")},
                               ensure_ascii=False, indent=1), encoding="utf-8")
    site = report.LIBRARY_SITES.get(args.to)
    if site and result.get("state") == "merged":
        print(f"it will be at {site}/{pathlib.PurePosixPath(result['file']).stem}.html in a minute or two")
    return 0 if result.get("state") in ("merged", "submitted", "open") else 1


def _fail(message: str) -> int:
    print(f"error: {message}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
