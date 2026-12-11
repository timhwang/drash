# The theorem: 'Tested' or 'lifted up': the letter-exchange Ibn Ezra reports

Exchange samekh with shin and heh with alef in נסה ('tested', 22:1). The result is נשא ('lifted up'), a word that occurs elsewhere in Genesis.

*Why it was proposed.* The story opens 'God tested Abraham', and many readers have asked why God would need to test anyone. [Ibn Ezra](https://www.sefaria.org/Ibn_Ezra_on_Genesis_22.1.1), the 12th-century Spanish commentator, reports that some explained nissah by swapping two letters for similar-sounding ones, so that it means God 'lifted up' Abraham, raising him like a banner. The midrash gives a related reading in the name of Rabbi Yosei the Galilean: 'He raised him high like a ship's sail.' Ibn Ezra himself rejects the swap and says the whole passage shows the word means a real test. The claim checks that the swap he describes produces the word he names, letter for letter, so the reader can weigh the reading he set aside.

*Known or new.* A known teaching, confirmed in [Ibn Ezra on Genesis 22:1:1](https://www.sefaria.org/Ibn_Ezra_on_Genesis_22.1.1), which has the words: “כי הסמ"ך תחת שי"ן, והה"א תחת האל"ף”

## Formal statement and proof

```
theorem : substitute(נסה, rows=[סש, הא]) = נשא and word(torah("Genesis 22:1"), 6) = נסה and occurs(נשא, torah("Genesis"))
by split(decide, decide, witness(4118, decide))
```

Checked by the proof kernel of remez (kernel 3).

## The proof in plain words

```
PROVED

This claim has 3 parts, and all of them must hold.

Part 1. The claim is that נסה under the table סש, הא equals נשא.
  The left side:
    1. Start with נסה.
    2. Replace each letter using the table סש, הא: each letter becomes the next in its row: נשא.
  The right side is simply נשא.
  Both sides come to נשא, so the claim holds.

Part 2. The claim is that word 6 of Genesis 22:1 equals נסה.
  The left side:
    1. Start with the text of Genesis 22:1: “ויהי אחר הדברים האלה והאלהים נסה את אברהם ויאמר אליו אברהם ויאמר הנני”.
    2. Take word 6: נסה.
  The right side is simply נסה.
  Both sides come to נסה, so the claim holds.

Part 3. The claim is that the word נשא is one of the words of Genesis.
  The proof says where: it is word 2 of Genesis 13:6.
  The word there is נשא, so the claim holds.

This result depends on:
  - the text of Genesis as it stands in this edition (UXLC 2.6, build 27.7)
  - the given rows table: סש הא
```

## Exegesis

The story opens: "God tested Abraham." God is about to ask him to offer up his son Isaac. Readers have long asked why an all-knowing God would need to test anyone. [Ibn Ezra](https://www.sefaria.org/Ibn_Ezra_on_Genesis_22.1.1), a twelfth-century Spanish commentator, reports a bold answer some gave. Swap two letters in nissah, "tested," for their near-sounding partners: the samekh becomes a shin, the heh becomes an alef. The word becomes nasa, "lifted up." The letters really do make this change, and nasa is a word Genesis uses elsewhere. The [midrash](https://www.sefaria.org/Bereshit_Rabbah_55.6), the ancient rabbinic commentary, keeps a related reading. Rabbi Yosei the Galilean says God raised Abraham high, like a ship's banner. [Bekhor Shor](https://www.sefaria.org/Bekhor_Shor,_Genesis_22.2.1), a medieval French commentator, also records readers who took nissah as "raised him up." Ibn Ezra himself, and Rabbi Akiva in the midrash, insist it was a real test. Held together, the two words say something tender. The trial that strains Abraham is also what lifts him into view. Being tested and being raised are spelled almost alike. A hard hour is not only a weight laid on a person. It can be the very thing that carries them up.

**What was proved:** Swapping samekh for shin and heh for alef turns nissah ("tested") in Genesis 22:1 into nasa ("lifted up"), a word that also appears in Genesis 13:6.

## Sources

- **[Ibn Ezra on Genesis 22:1:1](https://www.sefaria.org/Ibn_Ezra_on_Genesis_22.1.1).** Ibn Ezra reports that some read the samekh as standing for shin and the heh as standing for alef in the word "tested." “כי הסמ"ך תחת שי"ן, והה"א תחת האל"ף”
- **[Ibn Ezra on Genesis 22:1:1](https://www.sefaria.org/Ibn_Ezra_on_Genesis_22.1.1).** Ibn Ezra holds that the word means a test in its plain sense. “רק נסה כמשמעו”
- **[Bereshit Rabbah 55:6](https://www.sefaria.org/Bereshit_Rabbah_55.6).** Rabbi Yosei the Galilean says God exalted Abraham like the banner on a ship. “גִּדְּלוֹ כַּנֵּס הַזֶּה שֶׁל סְפִינָה”
- **[Bereshit Rabbah 55:6](https://www.sefaria.org/Bereshit_Rabbah_55.6).** Rabbi Akiva says God truly tested Abraham. “נִסָּה אוֹתוֹ בְּוַדַּאי”
- **[Bekhor Shor, Genesis 22:2:1](https://www.sefaria.org/Bekhor_Shor,_Genesis_22.2.1).** Bekhor Shor notes that some explain the word as God raising Abraham up and lifting him. “ויש מפרש נסה הגביהו ונשאו”

The methods used, where R. Moshe Cordovero (the Ramak) sets them out in *Pardes Rimmonim*, Gate 30:

- `substitute` (אלפא ביתא אחרת): [Pardes Rimmonim 30.5–6](https://www.sefaria.org/Pardes_Rimmonim_30.5)

## Record

- Passage: Genesis 22:1-14
- Run: 2026-12-11T12:43:41-05:00
- Models: claude-opus-5-5 (proposing, refining, exegesis), claude-opus-5-5 (judging), effort high
- Style: known, teachings already in the tradition
- Text: Torah, Unicode/XML Leningrad Codex, UXLC 2.6, build 27.7
- Exploration: 12 tool calls before proposing
- Library: [masorah](https://masorah.dev)
- Tokens: 92,163 in (119,017 more read from cache), 34,335 out, over 10 calls
