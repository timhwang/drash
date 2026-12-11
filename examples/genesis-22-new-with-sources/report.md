# The theorem: Moriah hides 'the mountains', and nothing else in the passage shares their value

In Genesis 22:2 the words המריה (Moriah) and ההרים (the mountains) use the same five letters in a different order, so both are worth 260 in gematria (reading a word as the sum of its letters' numbers). The second, separate claim is that no other word of Genesis 22:1-14 has that value.

*Why it was proposed.* God sends Abraham to 'the land of Moriah' and then to 'one of the mountains that I will tell you', without saying which one. If the vague word 'mountains' is the name 'Moriah' with its letters moved, the unnamed place is already written into the command. [Ibn Ezra](https://www.sefaria.org/Ibn_Ezra_on_Genesis_22.2.1), a medieval Spanish commentator, says the Temple was later built on that mountain. [Kli Yakar](https://www.sefaria.org/Kli_Yakar_on_Genesis_22.2.2), a 17th-century commentator, says the exact spot was a secret that only Abraham knew. The equal value follows from the shared letters. The independent second fact is that the value 260 belongs to these two words alone in the whole passage.

*Known or new.* No earlier source known for this specific proposition.

## Formal statement and proof

```
theorem : permutation(המריה, ההרים) and hechrachi(המריה) = 260 and hechrachi(ההרים) = 260 and (forall w in words(torah("Genesis 22:1-14")), hechrachi(w) != 260 or w = המריה or w = ההרים)
by split(witness([1, 5, 3, 4, 2], decide), decide, decide, decide)
```

Checked by the proof kernel of remez (kernel 3).

## The proof in plain words

```
PROVED

This claim has 4 parts, and all of them must hold.

Part 1. The claim is that ההרים is written with exactly the letters of המריה, in another order.
  The proof gives the order in which to take the letters of המריה: 1st, 5th, 3rd, 4th, 2nd.
  That gives ה, ה, ר, י, מ, which spells ההרים. So the claim holds.

Part 2. The claim is that the ordinary value of המריה equals 260.
  The left side:
    1. Start with המריה.
    2. Add up the ordinary values of the letters: 5 + 40 + 200 + 10 + 5 = 260.
  The right side is simply 260.
  Both sides come to 260, so the claim holds.

Part 3. The claim is that the ordinary value of ההרים equals 260.
  The left side:
    1. Start with ההרים.
    2. Add up the ordinary values of the letters: 5 + 5 + 200 + 10 + 40 = 260.
  The right side is simply 260.
  Both sides come to 260, so the claim holds.

Part 4. The claim is that for every “w” among the words of Genesis 22:1-14, either the ordinary value of “w” does not equal 260; or “w” equals המריה; or “w” equals ההרים.
  This is a claim about all 239 of the words of Genesis 22:1-14. No single example can show it, so the checker went through every one of them, and it holds each time.

This result depends on:
  - the text of Genesis as it stands in this edition (UXLC 2.6, build 27.7)
  - final letters ך ם ן ף ץ: counted as 20, 40, 50, 80, 90 (the usual default, not stated in the claim)
```

## Exegesis

God tells Abraham to take Isaac, his beloved son, 'to the land of Moriah' and offer him 'on one of the mountains that I will tell you.' The place is named, and then it seems to become vague again. Which mountain? Abraham must set out without knowing.

The letters give an answer. As written in this verse, Moriah (hamoriah) and 'the mountains' (heharim) are made of the same five Hebrew letters, only shuffled. Each also adds up to 260 in gematria, the old practice of reading a word as the sum of its letters' numbers. In these fourteen verses, no other word reaches 260. The vague 'mountains' turns out to be the name Moriah with its letters moved. The mountain God has not yet named is already inside the word that hides it.

[Ibn Ezra](https://www.sefaria.org/Ibn_Ezra_on_Genesis_22.2.1), a medieval Spanish commentator, says the Temple was later built on that very mountain. [Kli Yakar](https://www.sefaria.org/Kli_Yakar_on_Genesis_22.2.2), a seventeenth-century commentator, says its exact spot was a secret that only Abraham knew. Here the secret sits in plain sight. The place is folded into the command itself. Abraham walks toward a place he cannot yet see, and the place was already in the words that sent him.

**What was proved:** In Genesis 22:2 the words for 'Moriah' and 'the mountains' are spelled with the same five letters, both total 260, and no other word in Genesis 22:1-14 totals 260.

## Sources

- **[Ibn Ezra on Genesis 22:2:1](https://www.sefaria.org/Ibn_Ezra_on_Genesis_22.2.1).** Ibn Ezra says the Temple was later built on the mountain of the binding. “שם נבנה הבית”
- **[Kli Yakar on Genesis 22:2:2](https://www.sefaria.org/Kli_Yakar_on_Genesis_22.2.2).** Kli Yakar says no creature but Abraham knew the secret of where the Temple would stand. “זוּלַת אַבְרָהָם יָדַע סוֹד זֶה”

The methods used, where R. Moshe Cordovero (the Ramak) sets them out in *Pardes Rimmonim*, Gate 30:

- `permutation` (בדיקת צירוף): [Pardes Rimmonim 30.1](https://www.sefaria.org/Pardes_Rimmonim_30.1)
- `hechrachi` (מספר הכרחי): [Pardes Rimmonim 30.8, reckoning 3](https://www.sefaria.org/Pardes_Rimmonim_30.8)

## Record

- Passage: Genesis 22:1-14
- Run: 2026-12-11T13:02:21-05:00
- Models: claude-opus-5-5 (proposing, refining, exegesis), claude-opus-5-5 (judging), effort high
- Style: new, findings not in the tradition
- Text: Torah, Unicode/XML Leningrad Codex, UXLC 2.6, build 27.7
- Exploration: 12 tool calls before proposing
- Library: [masorah](https://masorah.dev)
- Tokens: 91,315 in (119,617 more read from cache), 33,935 out, over 9 calls
