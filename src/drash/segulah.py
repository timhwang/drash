"""Segulot: short traditional texts said for protection and a good outcome, one of which can open a run.

A *segulah* (סגולה) is a practice or a recitation held to bring protection or
success.  With ``--segulah`` one of the texts below is chosen at random, recited
before the work begins (it is the first thing in the run's log), and appended
to the report.  It is not shown to the model and has no part in choosing or
proving a theorem.

The verses of the Torah are read from the same text everything else here uses.
The other texts were checked against the editions on Sefaria.  Hebrew is given
without vowels, and the four-letter Name is written ה׳, as is customary outside
a scroll.
"""
from __future__ import annotations

import random
from dataclasses import asdict, dataclass

import remez


@dataclass(frozen=True)
class Segulah:
    key: str
    source: str  # where the text is from
    purpose: str  # what it is said for, in a sentence
    english: str
    hebrew: str = ""  # the text itself, or empty when it is a place in the Torah
    reference: str = ""  # a place in the Torah to read the text from

    @property
    def text(self) -> str:
        """The Hebrew, read from the Torah if this is a verse of it."""
        if not self.reference:
            return self.hebrew
        lines = remez.torah().select(self.reference).lines
        return " · ".join(" ".join(line.words) for line in lines).replace("יהוה", "ה׳")

    def to_json(self) -> dict:
        return {**asdict(self), "hebrew": self.text}


SEGULOT = (
    Segulah("study_house", "Talmud, Berakhot 28b",
            "The prayer of R. Nechunya ben HaKanah on entering the house of study, against error in one's own work.",
            "May it be Your will, Lord my God, that no mishap come about through me; that I not stumble in a matter of "
            "law, and my companions rejoice in me; that I not call the impure pure, nor the pure impure; and that my "
            "companions not stumble in a matter of law, and I rejoice in them.",
            hebrew="יהי רצון מלפניך ה׳ אלהי שלא יארע דבר תקלה על ידי, ולא אכשל בדבר הלכה, וישמחו בי חברי, ולא אומר "
                   "על טמא טהור, ולא על טהור טמא, ולא יכשלו חברי בדבר הלכה, ואשמח בהם"),
    Segulah("open_my_eyes", "Psalm 119:18", "A verse said before study, asking for insight.",
            "Open my eyes, that I may see wonders out of Your Torah.",
            hebrew="גל עיני ואביטה נפלאות מתורתך"),
    Segulah("work_of_our_hands", "Psalm 90:17", "A verse said for the success of work undertaken.",
            "May the favour of the Lord our God be upon us. Establish the work of our hands for us; the work of our "
            "hands, establish it.",
            hebrew="ויהי נעם אדני אלהינו עלינו ומעשה ידינו כוננה עלינו ומעשה ידינו כוננהו"),
    Segulah("shelter", "Psalm 91:1", "The opening of the psalm the Talmud calls the song against harm (Shevuot 15b).",
            "Whoever dwells in the shelter of the Most High will rest in the shadow of the Almighty.",
            hebrew="ישב בסתר עליון בצל שדי יתלונן"),
    Segulah("priestly_blessing", "Numbers 6:24-26", "The priestly blessing, for protection and peace.",
            "May the Lord bless you and guard you. May the Lord make His face shine on you and be gracious to you. "
            "May the Lord lift His face to you and give you peace.",
            reference="Numbers 6:24-26"),
    Segulah("redeeming_angel", "Genesis 48:16", "Jacob's blessing of his grandsons, said for protection from harm.",
            "May the angel who redeems me from all evil bless the lads; may my name be called on them, and the name of "
            "my fathers Abraham and Isaac; and may they multiply greatly in the midst of the earth.",
            reference="Genesis 48:16"),
    Segulah("ana_bekoach", "Ana BeKoach, first line",
            "The first line of a prayer attributed to R. Nechunya ben HaKanah. The first letters of its words are the "
            "first six letters of the forty-two-letter Name.",
            "Please, by the great power of Your right hand, release the bound.",
            hebrew="אנא בכח גדלת ימינך תתיר צרורה"),
    Segulah("words_of_my_mouth", "Psalm 19:15", "A verse said so that one's words are well received.",
            "May the words of my mouth and the thought of my heart be acceptable before You, Lord, my rock and my "
            "redeemer.",
            hebrew="יהיו לרצון אמרי פי והגיון לבי לפניך ה׳ צורי וגאלי"),
)


def choose(rng: random.Random | None = None) -> Segulah:
    """One of the segulot, at random."""
    return (rng or random).choice(SEGULOT)
