# The theorem: The Place is the Name squared

Square the value of each letter of God's four-letter name יהוה (10, 5, 6, 5) and add the squares. The theorem claims the result equals the value of מקום (makom, 'place'). It also fixes that 'the place' is what Abraham sees from afar in verse 4, and that in verse 14 he names 'that place' with the divine name יהוה.

*Why it was proposed.* The word 'the place' runs through this story. Abraham goes to 'the place God told him', sees 'the place' from afar on the third day, builds the altar there, and finally names it 'The LORD will see'. The rabbis call God Himself 'HaMakom', the Place, because He is the place of the world and the world is not His place. Kabbalists, the Ramak among them, support this name in number: the squares of the letters of the divine name sum to the value of makom. This 'square' reckoning is one of the Ramak's nine ways of counting. The theorem tests that link and ties it to the verse where the place and the Name meet.

*Known or new.* A known teaching: The teaching that God is called Makom because He is the place of the world is in Bereshit Rabbah 68:9. The reckoning makom = 186 = 10²+5²+6²+5² is a kabbalistic commonplace cited in works such as Cordovero's Pardes Rimonim and the Shelah..

## Formal statement and proof

```
theorem : meruba_prati(יהוה) = hechrachi(מקום) and word(torah("Genesis 22:4"), 9) = המקום and word(torah("Genesis 22:14"), 4) = המקום and word(torah("Genesis 22:14"), 6) = יהוה
by decide
```

Checked by the proof kernel of remez (kernel 3).

## The proof in plain words

```
PROVED

This claim has 4 parts, and all of them must hold.

Part 1. The claim is that the sum of the squared letter values of יהוה equals the ordinary value of מקום.
  The left side:
    1. Start with יהוה.
    2. Multiply each letter's value by itself and add the results: 10² + 5² + 6² + 5² = 186.
  The right side:
    1. Start with מקום.
    2. Add up the ordinary values of the letters: 40 + 100 + 6 + 40 = 186.
  Both sides come to 186, so the claim holds.

Part 2. The claim is that word 9 of Genesis 22:4 equals המקום.
  The left side:
    1. Start with the text of Genesis 22:4: “ביום השלישי וישא אברהם את עיניו וירא את המקום מרחק”.
    2. Take word 9: המקום.
  The right side is simply המקום.
  Both sides come to המקום, so the claim holds.

Part 3. The claim is that word 4 of Genesis 22:14 equals המקום.
  The left side:
    1. Start with the text of Genesis 22:14: “ויקרא אברהם שם המקום ההוא יהוה יראה אשר יאמר היום בהר יהוה יראה”.
    2. Take word 4: המקום.
  The right side is simply המקום.
  Both sides come to המקום, so the claim holds.

Part 4. The claim is that word 6 of Genesis 22:14 equals יהוה.
  The left side:
    1. Start with the text of Genesis 22:14: “ויקרא אברהם שם המקום ההוא יהוה יראה אשר יאמר היום בהר יהוה יראה”.
    2. Take word 6: יהוה.
  The right side is simply יהוה.
  Both sides come to יהוה, so the claim holds.

This result depends on:
  - the text of Genesis as it stands in this edition (UXLC 2.6, build 27.7)
  - final letters ך ם ן ף ץ: counted as 20, 40, 50, 80, 90 (the usual default, not stated in the claim)
```

## Exegesis

Genesis 22 tells of the binding of Isaac. God sends Abraham to offer his son on a mountain he will be shown. On the third day Abraham looks up and sees "the place" far off. When the ordeal ends and a ram is offered instead, he names that place with God's own four-letter name: "The LORD will see."

The rabbis of the midrash, the early collections of teaching on Scripture, call God HaMakom, "the Place." They mean that God holds the world, and the world does not hold Him. Here the letters add their own witness. In gematria each Hebrew letter also stands for a number. Square each letter of the divine name, 10, 5, 6 and 5, and add the squares. The total is 186. That is exactly the value of makom, "place."

So the place Abraham sees from afar is the Name opened out, each letter multiplied by itself. What he walks toward for three days is not just a hilltop. It is God's own presence laid out as ground to stand on. When he names the spot after God, he is saying aloud what the number already holds. The place where he stood ready to give everything was God all along, the One who sees and is seen there.

**What was proved:** The squares of the letters of יהוה (10, 5, 6, 5) add up to 186, the value of מקום ("place"), and in this text "the place" is the ninth word of Genesis 22:4 and the fourth of 22:14, where the sixth word is יהוה.

## Record

- Passage: Genesis 22:1-14
- Run: 2026-12-10T22:46:52-05:00
- Models: claude-opus-5-5 (proposing, refining, exegesis), claude-opus-5-5 (judging), effort high
- Style: known, teachings already in the tradition
- Text: Torah, Unicode/XML Leningrad Codex, UXLC 2.6, build 27.7
- Exploration: 12 tool calls before proposing
- Library: masorah, 2 entries consulted so as not to repeat them (signed 2026-12-10T21:06:49Z)
- Tokens: 30,080 in (149,608 more read from cache), 32,802 out, over 10 calls
