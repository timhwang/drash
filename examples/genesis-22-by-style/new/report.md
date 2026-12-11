# The theorem: 'Abraham, Abraham' weighs the same as the knife, and no other pair of words does

The angel's double call אברהם אברהם ('Abraham, Abraham') has the same value as המאכלת (ha-ma'akhelet, 'the knife'). No other single word of the passage shares the knife's value. Of all twenty pairs of neighbouring words in verses 10 and 11, only the doubled name adds up to it.

*Why it was proposed.* In verse 10 Abraham reaches out and takes the knife. In verse 11 an angel calls his name twice to stop him. The rabbis asked why the name is doubled, and read it as urgency or love. If the doubled name equals the blade, and no other pair of neighbouring words in the two verses does, the call would answer the knife in kind, measure for measure. Checking every neighbouring pair means the match is not a phrase picked out by hand.

*Known or new.* New: the model knows of no earlier source for it.

## Formal statement and proof

```
theorem : hechrachi("אברהם אברהם") = hechrachi(המאכלת) and occurs(המאכלת, torah("Genesis 22:10")) and (forall w in words(torah("Genesis 22:1-14")), hechrachi(w) != hechrachi(המאכלת) or w = המאכלת) and (forall i in 1..20, hechrachi(word(torah("Genesis 22:10-11"), i)) + hechrachi(word(torah("Genesis 22:10-11"), i + 1)) != hechrachi(המאכלת) or i = 18)
by split(decide, witness(7, decide), decide, decide)
```

Checked by the proof kernel of remez (kernel 3).

## The proof in plain words

```
PROVED

This claim has 4 parts, and all of them must hold.

Part 1. The claim is that the ordinary value of “אברהם אברהם” equals the ordinary value of המאכלת.
  The left side:
    1. Start with “אברהם אברהם”.
    2. Add up the ordinary values of the letters: 1 + 2 + 200 + 5 + 40 + 1 + 2 + 200 + 5 + 40 = 496.
  The right side:
    1. Start with המאכלת.
    2. Add up the ordinary values of the letters: 5 + 40 + 1 + 20 + 30 + 400 = 496.
  Both sides come to 496, so the claim holds.

Part 2. The claim is that the word המאכלת is one of the words of Genesis 22:10.
  The proof says where: it is word 7 of Genesis 22:10.
  The word there is המאכלת, so the claim holds.

Part 3. The claim is that for every “w” among the words of Genesis 22:1-14, either the ordinary value of “w” does not equal the ordinary value of המאכלת; or “w” equals המאכלת.
  This is a claim about all 239 of the words of Genesis 22:1-14. No single example can show it, so the checker went through every one of them, and it holds each time.

Part 4. The claim is that for every “i” among the numbers from 1 to 20, either the ordinary value of word “i” of Genesis 22:10-11 plus the ordinary value of the result of the operation word on Genesis 22:10-11 does not equal the ordinary value of המאכלת; or “i” equals 18.
  This is a claim about all 20 of the numbers from 1 to 20. No single example can show it, so the checker went through every one of them, and it holds each time.

This result depends on:
  - the text of Genesis as it stands in this edition (UXLC 2.6, build 27.7)
  - final letters ך ם ן ף ץ: counted as 20, 40, 50, 80, 90 (the usual default, not stated in the claim)
```

## Exegesis

Abraham has bound his son Isaac on the altar, as God commanded. In verse 10 he stretches out his hand and takes ha-ma'akhelet, "the knife." In verse 11 an angel calls from heaven, "Abraham, Abraham!" and the sacrifice is stopped. The ancient rabbis asked why the name is said twice, and they heard in it urgency, or love.

The letters add a further answer. In gematria, the old practice of giving each Hebrew letter a number and adding up words, the doubled name comes to 496. So does "the knife." No other word in the story has that value, and of all twenty pairs of neighbouring words in these two verses, only the doubled name reaches it.

This reading opens something tender. The blade is lifted, and heaven answers it with something of exactly equal weight: not a stronger weapon, not a rebuke, but a name spoken twice. What was about to cut is met by what calls. The man is summoned back to himself at the very weight of the thing in his hand. Measure for measure, the knife is answered by being known by name, and a person called that way can set the knife down.

**What was proved:** The doubled call "Abraham, Abraham" and the word "the knife" both total 496 in standard gematria; no other word in Genesis 22:1-14 has that value, and no other adjacent pair of words in verses 10-11 sums to it.

## Record

- Passage: Genesis 22:1-14
- Run: 2026-12-10T22:46:52-05:00
- Models: claude-opus-5-5 (proposing, refining, exegesis), claude-opus-5-5 (judging), effort high
- Style: new, findings not in the tradition
- Text: Torah, Unicode/XML Leningrad Codex, UXLC 2.6, build 27.7
- Exploration: 12 tool calls before proposing
- Library: masorah, 2 entries consulted so as not to repeat them (signed 2026-12-10T21:06:49Z)
- Tokens: 29,210 in (162,713 more read from cache), 31,705 out, over 10 calls
