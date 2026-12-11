# The theorem: The old name stands at the exact center of the speech

Of the 99 words of Genesis 17:1–8, the 50th, the exact middle word with 49 words on each side, is אברם (Abram), in the phrase 'your name shall no longer be called Abram'. Three words later comes the new name אברהם (Abraham).

*Why it was proposed.* The whole passage builds toward the renaming in verse 5, where God retires the old name and gives the new one. If the single middle word of a 99-word speech is the old name, at the very moment it is set aside, then the turning point of the story sits at the center of the text. The claim is about the shape of the whole passage, not about one word's value, and it joins two independent facts: the word count and the position. A reader can check it simply by counting, and the fact (if it holds) does not appear to be noted in the commentaries.

*Known or new.* New: the model knows of no earlier source for it.

## Formal statement and proof

```
theorem : word_count(torah("Genesis 17:1-8")) = 99 and word(torah("Genesis 17:1-8"), 50) = אברם and word(torah("Genesis 17:1-8"), 53) = אברהם and word(torah("Genesis 17:5"), 6) = אברם
by decide
```

Checked by the proof kernel of remez (kernel 3).

## The proof in plain words

```
PROVED

This claim has 4 parts, and all of them must hold.

Part 1. The claim is that the number of words in Genesis 17:1-8 equals 99.
  The left side:
    1. Start with the text of Genesis 17:1-8: “ויהי אברם בן תשעים שנה ותשע שנים וירא יהוה אל אברם ויאמר אליו אני אל …”.
    2. Count the words: 99.
  The right side is simply 99.
  Both sides come to 99, so the claim holds.

Part 2. The claim is that word 50 of Genesis 17:1-8 equals אברם.
  The left side:
    1. Start with the text of Genesis 17:1-8: “ויהי אברם בן תשעים שנה ותשע שנים וירא יהוה אל אברם ויאמר אליו אני אל …”.
    2. Take word 50: אברם.
  The right side is simply אברם.
  Both sides come to אברם, so the claim holds.

Part 3. The claim is that word 53 of Genesis 17:1-8 equals אברהם.
  The left side:
    1. Start with the text of Genesis 17:1-8: “ויהי אברם בן תשעים שנה ותשע שנים וירא יהוה אל אברם ויאמר אליו אני אל …”.
    2. Take word 53: אברהם.
  The right side is simply אברהם.
  Both sides come to אברהם, so the claim holds.

Part 4. The claim is that word 6 of Genesis 17:5 equals אברם.
  The left side:
    1. Start with the text of Genesis 17:5: “ולא יקרא עוד את שמך אברם והיה שמך אברהם כי אב המון גוים נתתיך”.
    2. Take word 6: אברם.
  The right side is simply אברם.
  Both sides come to אברם, so the claim holds.

This result depends on:
  - the text of Genesis as it stands in this edition (UXLC 2.6, build 27.7)
```

## Exegesis

In these eight verses God appears to Abram, a man of ninety-nine, and makes a covenant with him, a binding promise between God and a person. At the heart of it God says: "Your name shall no longer be called Abram, but your name shall be Abraham, for I have made you father of a multitude of nations."

Count the words of the speech and there are ninety-nine, the same number as Abram's years. The single word at the exact center, with forty-nine on each side, is Abram, the old name, spoken at the very moment it is being retired. Three words later the new name, Abraham, appears.

The shape of the text acts out its meaning. The old self is not erased or hidden. It stands at the center, named one last time, so that it can be let go. Transformation here does not begin by pretending we were never who we were. It begins by facing that name squarely, and then hearing a new one spoken over us.

The new name differs by one letter, heh (ה). Jewish tradition teaches that this letter was added to Abram's name to mark him as a father of many nations.

**What was proved:** Genesis 17:1–8 contains 99 words, its exact middle word (the 50th) is the old name Abram in the phrase "your name shall no longer be called Abram," and the new name Abraham is the 53rd word.

## Record

- Passage: Genesis 17:1-8
- Run: 2026-12-10T20:22:18-05:00
- Models: claude-opus-5-5 (proposing, refining, exegesis), claude-opus-5-5 (judging), effort high
- Preference: known teachings and new findings alike
- Text: Torah, Unicode/XML Leningrad Codex, UXLC 2.6, build 27.7
- Exploration: 12 tool calls before proposing
- Tokens: 24,693 in (115,636 more read from cache), 30,555 out, over 9 calls
