# The theorem: The God who commands and the angel who stops share one number

The claim joins four facts. מלאך ('angel', verse 11) has the same gematria, 91, as האלהים ('God', verses 3 and 9). That number equals יהוה (26) plus אדני ('Lord', 65). These are the only words in the passage worth 91. God's name יהוה does not appear at all until the angel's call in verse 11.

*Why it was proposed.* Through verses 1 to 10 the one who commands is 'Elohim'. At the moment of the knife, the voice that stops Abraham is 'the angel of YHWH', and the name YHWH enters the story for the first time. Readers have long asked whether the voice that forbids is the same as the voice that commanded. If 'angel' and 'God' carry the same number, the command and the reprieve are bound together. If that number is also the sum of the two names of God, which the Kabbalah reads as justice and mercy joined, then the turn of the story would be written into its numbers.

*Known or new.* New: the model knows of no earlier source for it.

## Formal statement and proof

```
theorem : hechrachi(word(torah("Genesis 22:11"), 3)) = hechrachi(word(torah("Genesis 22:9"), 7)) and hechrachi(word(torah("Genesis 22:11"), 3)) = hechrachi(יהוה) + hechrachi(אדני) and (forall w in words(torah("Genesis 22:1-14")), hechrachi(w) != 91 or w = האלהים or w = מלאך) and (forall v in 1..10, not occurs(יהוה, verse(torah("Genesis 22:1-14"), v))) and occurs(יהוה, verse(torah("Genesis 22:1-14"), 11))
by split(decide, decide, decide, decide, witness(4, decide))
```

Checked by the proof kernel of remez (kernel 3).

## The proof in plain words

```
PROVED

This claim has 5 parts, and all of them must hold.

Part 1. The claim is that the ordinary value of word 3 of Genesis 22:11 equals the ordinary value of word 7 of Genesis 22:9.
  The left side:
    1. Start with the text of Genesis 22:11: “ויקרא אליו מלאך יהוה מן השמים ויאמר אברהם אברהם ויאמר הנני”.
    2. Take word 3: מלאך.
    3. Add up the ordinary values of the letters: 40 + 30 + 1 + 20 = 91.
  The right side:
    1. Start with the text of Genesis 22:9: “ויבאו אל המקום אשר אמר לו האלהים ויבן שם אברהם את המזבח ויערך את העצי…”.
    2. Take word 7: האלהים.
    3. Add up the ordinary values of the letters: 5 + 1 + 30 + 5 + 10 + 40 = 91.
  Both sides come to 91, so the claim holds.

Part 2. The claim is that the ordinary value of word 3 of Genesis 22:11 equals the ordinary value of יהוה plus the ordinary value of אדני.
  The left side:
    1. Start with the text of Genesis 22:11: “ויקרא אליו מלאך יהוה מן השמים ויאמר אברהם אברהם ויאמר הנני”.
    2. Take word 3: מלאך.
    3. Add up the ordinary values of the letters: 40 + 30 + 1 + 20 = 91.
  The right side:
    1. For the ordinary value of יהוה:
    2.   Start with יהוה.
    3.   Add up the ordinary values of the letters: 10 + 5 + 6 + 5 = 26.
    4. For the ordinary value of אדני:
    5.   Start with אדני.
    6.   Add up the ordinary values of the letters: 1 + 4 + 50 + 10 = 65.
    7. Add them: 26 + 65 = 91.
  Both sides come to 91, so the claim holds.

Part 3. The claim is that for every “w” among the words of Genesis 22:1-14, either the ordinary value of “w” does not equal 91; or “w” equals האלהים; or “w” equals מלאך.
  This is a claim about all 239 of the words of Genesis 22:1-14. No single example can show it, so the checker went through every one of them, and it holds each time.

Part 4. The claim is that for every “v” among the numbers from 1 to 10, it is not the case that the word יהוה is one of the words of verse “v” of Genesis 22:1-14.
  This is a claim about all 10 of the numbers from 1 to 10. No single example can show it, so the checker went through every one of them, and it holds each time.

Part 5. The claim is that the word יהוה is one of the words of verse 11 of Genesis 22:1-14.
  The proof says where: it is word 4 of verse 11 of Genesis 22:1-14.
  The word there is יהוה, so the claim holds.

This result depends on:
  - the text of Genesis as it stands in this edition (UXLC 2.6, build 27.7)
  - final letters ך ם ן ף ץ: counted as 20, 40, 50, 80, 90 (the usual default, not stated in the claim)
```

## Exegesis

Genesis 22 tells of the binding of Isaac. God tests Abraham by commanding him to offer his son. Abraham climbs the mountain, binds Isaac, and lifts the knife. Then a voice from heaven calls, "Abraham, Abraham," and stops him.

Through the first ten verses the one who commands is called Elohim, "God." The one who stops him is the malach, "angel," of YHWH, God's personal name. That name appears here for the first time in the story.

In gematria, the practice of adding up the number values of Hebrew letters, malach and ha-Elohim ("the God") both come to 91. No other word in the passage does. And 91 is the sum of YHWH (26) and Adonai, "Lord" (65). The Kabbalah reads YHWH as the name of mercy and Adonai as the name tied to judgment and rule.

So the letters suggest that the voice that commanded and the voice that spared are not two powers in conflict. They carry one number. At the very moment mercy enters by name, the word for the messenger holds judgment and mercy joined. The test and the reprieve come from a single source. The turning point of the story is already written into its sums.

**What was proved:** In Genesis 22:1-14, "angel" (verse 11) and "the God" (verses 3 and 9) are the only words with gematria 91, which equals YHWH (26) plus Adonai (65), and the name YHWH first appears in verse 11.

## Record

- Passage: Genesis 22:1-14
- Run: 2026-12-11T08:29:17-05:00
- Models: claude-opus-5-5 (proposing, refining, exegesis), claude-opus-5-5 (judging), effort high
- Style: deep, theorems that reach beyond one word against another; new, findings not in the tradition
- Text: Torah, Unicode/XML Leningrad Codex, UXLC 2.6, build 27.7
- Exploration: 12 tool calls before proposing
- Library: masorah, 2 entries consulted so as not to repeat them (signed 2026-12-10T21:06:49Z)
- Tokens: 33,230 in (188,742 more read from cache), 39,490 out, over 10 calls
