"""Traditional sources for a passage, and the check that a citation of one is real.

The model that proposes theorems and writes the exegesis knows the tradition
only from memory, and memory invents: a reading gets attributed to a
commentator who never wrote it.  So nothing here rests on the model's memory.

1. The sources that Sefaria links to the passage (commentaries, midrash,
   Talmud, Kabbalah) are fetched, with their text, before anything is proposed.
2. The model may cite only from what was fetched, by id, and must copy out the
   words it relies on.
3. Each citation is checked mechanically: the id must be one that was shown,
   and the quoted words must appear in that source's text.  A citation that
   fails is dropped, and the report says the attribution was not confirmed.

The check shows that the words are in the source.  It does not show that the
source means what the model says it means: that is still the reader's to judge,
which is why the report prints the quotation and links to the page.

The methods themselves (tzeruf, temurah, each reckoning of gematria) are linked
to the chapter of the Ramak's *Pardes Rimmonim*, Gate 30, that sets them out.
Those links come from remez's own catalogue of the tools, not from the model.
"""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
import socket
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Callable

API = "https://www.sefaria.org/api/links/"
SITE = "https://www.sefaria.org/"
AGENT = "drash (python-urllib)"

#: The kinds of text that count as traditional sources here.
KINDS = ("Commentary", "Quoting Commentary", "Midrash", "Talmud", "Kabbalah", "Chasidut")

#: Works put first when choosing what to show: the standard commentators, the great midrashim, the Zohar, the Ramak.
CORE = ("Rashi", "Ibn Ezra", "Ramban", "Rashbam", "Radak", "Sforno", "Chizkuni", "Rabbeinu Bahya", "Bekhor Shor",
        "Baal HaTurim", "Kitzur Baal HaTurim", "Tur HaArokh", "Or HaChaim", "Kli Yakar", "Bereshit Rabbah",
        "Shemot Rabbah", "Vayikra Rabbah", "Bamidbar Rabbah", "Devarim Rabbah", "Midrash Tanchuma",
        "Pirkei DeRabbi Eliezer", "Zohar", "Tikkunei Zohar", "Pardes Rimmonim", "Sefer HaBahir")

#: Nothing written after this year is offered as a traditional source.
LATEST = 1920

#: Words that show a source is itself working on letters: these are the ones a theorem here most often restates.
#: Only terms of the craft, not common words such as "letters" or "count", which turn up everywhere.
_LETTERS = re.compile(r"גימטריא|בגימטריא|בגימ'|גימט'|נוטריקון|ראשי תיבות|ר\"ת|ר״ת|סופי תיבות|ס\"ת|ס״ת|א\"ת ב\"ש|א״ת ב״ש|"
                      r"אתב\"ש|אתב״ש|אלב\"ם|gematria|numerical value|initial letters|acronym|notarikon", re.IGNORECASE)

#: How much of each source the model is shown, how many of each sort, and how much in all.
SHOWN_HEBREW, SHOWN_ENGLISH, SHOWN_IN_ALL = 480, 320, 26_000
MOST_ON_LETTERS, MOST_COMMENTARY, MOST_OTHER = 14, 24, 10

#: Sources are asked for one verse at a time (a whole passage in one request is more than Sefaria will reliably
#: send), and for no more than this many verses in a run.
MOST_VERSES = 45

#: The shortest quotation that counts, in letters: long enough that it cannot match by accident.
SHORTEST = 10

#: Names an exegesis might use for a source, and how to tell that a confirmed citation stands behind the name.
_NAMED = {
    "Rashi": lambda c: c["title"].startswith("Rashi"),
    "Ramban": lambda c: c["title"].startswith("Ramban"),
    "Nachmanides": lambda c: c["title"].startswith("Ramban"),
    "Ibn Ezra": lambda c: c["title"].startswith("Ibn Ezra"),
    "Rashbam": lambda c: c["title"].startswith("Rashbam"),
    "Radak": lambda c: c["title"].startswith("Radak"),
    "Sforno": lambda c: c["title"].startswith("Sforno"),
    "Baal HaTurim": lambda c: "Baal HaTurim" in c["title"],
    "Zohar": lambda c: "Zohar" in c["title"],
    "Talmud": lambda c: c["kind"] == "Talmud",
    "Midrash": lambda c: c["kind"] == "Midrash",
    "midrash": lambda c: c["kind"] == "Midrash",
}


class SourcesUnavailable(Exception):
    """The sources could not be fetched.  A run goes on without them, and says so."""


# -- fetching -----------------------------------------------------------------------------------------------------

def _cache() -> pathlib.Path:
    return pathlib.Path(os.environ.get("DRASH_CACHE") or pathlib.Path.home() / ".cache" / "drash") / "sefaria"


def address(reference: str) -> str:
    """A reference as Sefaria writes it in an address: 'Genesis 22:1-14' is 'Genesis.22.1-14'."""
    return urllib.parse.quote(reference.strip().replace(" ", "_").replace(":", "."), safe="._-,")


def page(reference: str) -> str:
    """The page on Sefaria for a reference."""
    return SITE + address(reference)


def _trust() -> ssl.SSLContext:
    """How the connection is verified: against the certificates this computer already trusts.

    Python on its own does not always know where those are (on macOS it often does not), and then no
    secure connection can be verified at all.  The truststore package asks the operating system.
    """
    try:
        import truststore
        return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except ImportError:
        return ssl.create_default_context()


def _get(reference: str) -> list:
    """Everything Sefaria links to a reference, with its text.  Kept on disk, since the texts do not change."""
    kept = _cache() / (hashlib.sha256(reference.encode("utf-8")).hexdigest()[:24] + ".json")
    if kept.is_file():
        try:
            return json.loads(kept.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
    request = urllib.request.Request(API + address(reference) + "?with_text=1", headers={"User-Agent": AGENT})
    links, problem = None, None
    for attempt in range(2):  # one more try, since the service now and then times out
        try:
            with urllib.request.urlopen(request, timeout=60, context=_trust()) as reply:
                links = json.loads(reply.read().decode("utf-8"))
            break
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
            problem = error
            if isinstance(getattr(error, "reason", None), (ssl.SSLError, socket.gaierror)):
                break  # no connection can be made at all: a second try will not make one
            time.sleep(1.5)
    if links is None:
        raise SourcesUnavailable(f"Sefaria could not be read for {reference}: {problem}")
    time.sleep(0.15)  # asked for a verse at a time, and not all at once
    if not isinstance(links, list):
        raise SourcesUnavailable(f"Sefaria has nothing for {reference}: {str(links)[:120]}")
    try:
        kept.parent.mkdir(parents=True, exist_ok=True)
        kept.write_text(json.dumps(links, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
    return links


def _flat(text) -> str:
    """A text as Sefaria gives it (a string, or lists of strings, with markup) as one plain string."""
    if isinstance(text, list):
        text = " ".join(_flat(part) for part in text)
    return " ".join(re.sub(r"<[^>]+>", " ", str(text or "")).split())


def _written(link: dict) -> int | None:
    found = re.findall(r"-?\d+", str(link.get("compDate") or ""))
    return max(int(year) for year in found) if found else None


def _excerpt(text: str, limit: int, around: re.Match | None = None) -> str:
    """Up to ``limit`` characters of a text: from its start, or around a place in it, cut at spaces."""
    if len(text) <= limit:
        return text
    start = 0 if around is None else max(0, around.start() - limit // 2)
    if start:
        start = text.find(" ", start) + 1
    end = min(len(text), start + limit)
    if end < len(text):
        end = text.rfind(" ", start, end)
    return ("… " if start else "") + text[start:end] + (" …" if end < len(text) else "")


def verses(references: list[str]) -> list[str]:
    """The verses of some passages, one reference each, in order, without repeats: at most :data:`MOST_VERSES`."""
    import remez
    out: list[str] = []
    for reference in references:
        for line in remez.torah().select(reference).lines:
            if line.ref not in out:
                out.append(line.ref)
    return out[:MOST_VERSES]


def fetch(references: list[str], get: Callable[[str], list] = _get) -> list[dict]:
    """The traditional sources linked to some passages, chosen and numbered for showing to the model.

    Each is ``{"id", "ref", "title", "kind", "on", "hebrew", "english", "shown_hebrew", "shown_english",
    "url", "licence", "letters"}``: ``on`` is the verse it is attached to, ``letters`` says the source
    itself works on letters or numbers, and the ``shown_`` texts are the excerpts the model sees (the
    whole texts are kept for checking quotations).

    Three sorts are taken, each up to a limit: sources that work on letters, shown at the place where
    they do; the standard commentators on these verses; and the great midrashim, the Zohar and the Ramak.  A verse that cannot be fetched is passed over; :class:`SourcesUnavailable` is raised
    only if none could be.
    """
    found: dict[str, dict] = {}
    asked, problem = verses(references), None
    fetched = 0
    for reference in asked:
        try:
            links = get(reference)
        except SourcesUnavailable as error:
            problem = error
            if not fetched:
                break  # the first verse asked for cannot be had: the rest will not come either
            continue
        fetched += 1
        for link in links:
            hebrew, english = _flat(link.get("he")), _flat(link.get("text"))
            written = _written(link)
            if link.get("category") not in KINDS or not hebrew or not link.get("ref"):
                continue
            if written is not None and written > LATEST:
                continue
            title = (link.get("collectiveTitle") or {}).get("en") or link.get("index_title") or ""
            found.setdefault(link["ref"], {
                "ref": link["ref"], "title": title, "kind": link["category"], "on": link.get("anchorRef") or reference,
                "hebrew": hebrew, "english": english, "url": page(link["ref"]),
                "licence": link.get("heLicense") or link.get("license") or "",
                "letters": bool(_LETTERS.search(hebrew) or _LETTERS.search(english)),
                # what the model is shown: the start of the text, or the part of it that works on letters
                "shown_hebrew": _excerpt(hebrew, SHOWN_HEBREW, _LETTERS.search(hebrew)),
                "shown_english": _excerpt(english, SHOWN_ENGLISH, _LETTERS.search(english))})
    if asked and not fetched:
        raise problem or SourcesUnavailable("Sefaria could not be read")
    def order(source: dict) -> tuple:
        direct = source["on"].split(":")[0] in source["ref"]  # written on this very chapter, not quoting it in passing
        return (not direct, source["title"] not in CORE, _place(source["on"]), source["ref"])

    everything = sorted(found.values(), key=order)
    on_letters = [s for s in everything if s["letters"]][:MOST_ON_LETTERS]
    commentary = [s for s in everything if s["kind"] == "Commentary" and s["title"] in CORE and s not in on_letters]
    other = [s for s in everything if s["kind"] != "Commentary" and s["title"] in CORE and s not in on_letters]
    chosen, used = [], 0
    for group, most in ((on_letters, MOST_ON_LETTERS), (commentary, MOST_COMMENTARY), (other, MOST_OTHER)):
        taken = 0
        for source in group:
            size = len(source["shown_hebrew"]) + len(source["shown_english"])
            if taken >= most or used + size > SHOWN_IN_ALL:
                continue
            chosen.append(source)
            used += size
            taken += 1
    chosen.sort(key=lambda source: (_place(source["on"]), not source["letters"], source["ref"]))
    return [{"id": f"s{number}", **source} for number, source in enumerate(chosen, 1)]


def _place(reference: str) -> tuple:
    numbers = [int(n) for n in re.findall(r"\d+", reference)]
    return tuple(numbers[:2]) if numbers else (0,)


def load(references: list[str], log: Callable[[str], None] = lambda message: None,
         get: Callable[[str], list] = _get) -> list[dict]:
    """:func:`fetch`, for a run: says what was found, and returns [] with a word of why if nothing could be."""
    try:
        found = fetch(references, get)
    except SourcesUnavailable as error:
        log(f"sources: {error}; going on without them")
        return []
    working = sum(source["letters"] for source in found)
    log(f"sources: {len(found)} read from Sefaria for {', '.join(references)}" +
        (f", {working} of them working on letters or numbers" if working else ""))
    return found


def listing(sources: list[dict]) -> str:
    """The sources as the model is shown them: id, reference, the Hebrew, and the English where there is one."""
    lines = []
    for source in sources:
        lines.append(f"[{source['id']}] {source['ref']} ({source['kind']}; on {source['on']})\n"
                     f"  {source.get('shown_hebrew') or source['hebrew']}")
        if source.get("shown_english") or source["english"]:
            lines.append(f"  English: {source.get('shown_english') or source['english']}")
    return "\n".join(lines)


# -- checking a citation --------------------------------------------------------------------------------------------

def _bare(text: str) -> str:
    """Text reduced to its letters and digits: no markup, no vowel points or accents, no punctuation, one case."""
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"[֑-ׇ]", "", text)  # cantillation and vowel points
    text = re.sub(r"[^\wא-ת]+", " ", text.replace("_", " "), flags=re.UNICODE)
    return " ".join(text.lower().split())


def confirm(cites: str | None, quote: str | None, sources: list[dict]) -> tuple[dict | None, str]:
    """Check one citation.  Returns (the citation, '') if it holds, or (None, why it does not).

    It holds when ``cites`` is the id of a source that was shown and ``quote`` is a run of consecutive
    words found in that source's text, in Hebrew or in its English, of at least :data:`SHORTEST` letters.
    Vowel points, accents, punctuation and letter case are ignored on both sides.
    """
    cites, quote = (cites or "").strip().strip("[]"), " ".join((quote or "").split())
    if not cites and not quote:
        return None, "no source was cited"
    source = next((source for source in sources if source["id"] == cites), None)
    if source is None:
        return None, f"'{cites}' is not one of the sources that were given" if cites else "a quotation with no source named"
    wanted = _bare(quote)
    if len(wanted.replace(" ", "")) < SHORTEST:
        return None, f"the quotation from {source['ref']} is too short to check"
    if wanted not in _bare(source["hebrew"]) and wanted not in _bare(source["english"]):
        return None, f"the quoted words are not in {source['ref']}"
    return {"id": source["id"], "ref": source["ref"], "title": source["title"], "kind": source["kind"],
            "url": source["url"], "quote": quote, "licence": source["licence"]}, ""


def unanchored(text: str, citations: list[dict]) -> list[str]:
    """The sources an exegesis names without a confirmed citation behind the name."""
    missing = []
    for name, behind in _NAMED.items():
        if re.search(rf"(?<![A-Za-z]){re.escape(name)}(?![A-Za-z])", text) and not any(behind(c) for c in citations):
            label = "midrash" if name.lower() == "midrash" else name
            if label not in missing and not (label == "Nachmanides" and "Ramban" in missing):
                missing.append(label)
    return missing


# -- the methods, in the Ramak's own book ---------------------------------------------------------------------------

#: Words of the claim language that are not tools by the same name, and the tool that stands for each.
_CLAIMS = {"permutation": "tzeruf_is_permutation", "mishkal": "gematria_compare", "orders": "tzeruf_permutations",
           "arrangements": "tzeruf_count", "substitute": "temurah_custom", "reduce": "gematria_reduce_number",
           "spell": "gematria_spell_number", "skip": "dilug_letters", "vocalize": "tzeruf_vowels",
           "vowel_patterns": "tzeruf_vowels", "vocalizations": "tzeruf_vowels"}


def methods(statement: str) -> list[dict]:
    """The letter methods a formal statement uses, each with the chapter of *Pardes Rimmonim* that sets it out.

    Taken from remez's catalogue of the tools, which records the chapter of Gate 30 each one comes from.
    Returns ``{"operation", "family", "hebrew", "where", "url"}`` in order of first use.
    """
    from remez import registry
    catalogue = {spec.name: spec for spec in registry.catalogue()}
    by_function = {name.split("_", 1)[1]: spec for name, spec in reversed(list(catalogue.items())) if "_" in name}
    out, seen = [], set()
    for name in re.findall(r"(?<![\w?])([a-z][a-z0-9_]*)\(", statement):
        spec = catalogue.get(_CLAIMS.get(name, "")) or by_function.get(name)
        chapter = re.search(r"30\.(\d+)", getattr(spec, "source", "") or "")
        if spec is None or chapter is None or name in seen:
            continue
        seen.add(name)
        out.append({"operation": name, "family": spec.family, "hebrew": spec.hebrew,
                    "where": f"Pardes Rimmonim {spec.source}", "url": page(f"Pardes Rimmonim 30:{chapter.group(1)}")})
    return out
