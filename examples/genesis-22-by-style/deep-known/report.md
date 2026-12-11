# The theorem: 'The two of them went together', only twice

The phrase וילכו שניהם יחדו ('and the two of them went together') forms the last three words of verse 6 and of verse 8. The word יחדו (yaḥdav, 'together') appears nowhere else in the scene. The refrain therefore closes the two verses that surround Isaac's question in verse 7, and nothing more.

*Why it was proposed.* Between these verses Isaac asks: 'Here is the fire and the wood, but where is the lamb?' Abraham answers: 'God will see to the lamb.' Rashi, following the midrash, notes the repeated refrain. Before the question only Abraham knew what lay ahead. After the answer Isaac understood, and still the two walked on 'together', with one willing heart. The theorem checks that the text frames the dialogue with an identical closing refrain, and that 'together' is used only there in the whole scene. If so, the togetherness belongs to this exchange alone.

*Known or new.* A known teaching: Rashi on Genesis 22:8, following Bereshit Rabbah 56:4 (the two went together with an equal heart).

## Formal statement and proof

```
theorem : word(torah("Genesis 22:6"), 16) = וילכו and word(torah("Genesis 22:6"), 17) = שניהם and word(torah("Genesis 22:6"), 18) = יחדו and word_count(torah("Genesis 22:6")) = 18 and word(torah("Genesis 22:8"), 9) = וילכו and word(torah("Genesis 22:8"), 10) = שניהם and word(torah("Genesis 22:8"), 11) = יחדו and word_count(torah("Genesis 22:8")) = 11 and not occurs(יחדו, torah("Genesis 22:1-5")) and not occurs(יחדו, torah("Genesis 22:7")) and not occurs(יחדו, torah("Genesis 22:9-14"))
by decide
```

Checked by the proof kernel of remez (kernel 3).

## The proof in plain words

```
PROVED

This claim has 11 parts, and all of them must hold.

Part 1. The claim is that word 16 of Genesis 22:6 equals וילכו.
  The left side:
    1. Start with the text of Genesis 22:6: “ויקח אברהם את עצי העלה וישם על יצחק בנו ויקח בידו את האש ואת המאכלת ו…”.
    2. Take word 16: וילכו.
  The right side is simply וילכו.
  Both sides come to וילכו, so the claim holds.

Part 2. The claim is that word 17 of Genesis 22:6 equals שניהם.
  The left side:
    1. Start with the text of Genesis 22:6: “ויקח אברהם את עצי העלה וישם על יצחק בנו ויקח בידו את האש ואת המאכלת ו…”.
    2. Take word 17: שניהם.
  The right side is simply שניהם.
  Both sides come to שניהם, so the claim holds.

Part 3. The claim is that word 18 of Genesis 22:6 equals יחדו.
  The left side:
    1. Start with the text of Genesis 22:6: “ויקח אברהם את עצי העלה וישם על יצחק בנו ויקח בידו את האש ואת המאכלת ו…”.
    2. Take word 18: יחדו.
  The right side is simply יחדו.
  Both sides come to יחדו, so the claim holds.

Part 4. The claim is that the number of words in Genesis 22:6 equals 18.
  The left side:
    1. Start with the text of Genesis 22:6: “ויקח אברהם את עצי העלה וישם על יצחק בנו ויקח בידו את האש ואת המאכלת ו…”.
    2. Count the words: 18.
  The right side is simply 18.
  Both sides come to 18, so the claim holds.

Part 5. The claim is that word 9 of Genesis 22:8 equals וילכו.
  The left side:
    1. Start with the text of Genesis 22:8: “ויאמר אברהם אלהים יראה לו השה לעלה בני וילכו שניהם יחדו”.
    2. Take word 9: וילכו.
  The right side is simply וילכו.
  Both sides come to וילכו, so the claim holds.

Part 6. The claim is that word 10 of Genesis 22:8 equals שניהם.
  The left side:
    1. Start with the text of Genesis 22:8: “ויאמר אברהם אלהים יראה לו השה לעלה בני וילכו שניהם יחדו”.
    2. Take word 10: שניהם.
  The right side is simply שניהם.
  Both sides come to שניהם, so the claim holds.

Part 7. The claim is that word 11 of Genesis 22:8 equals יחדו.
  The left side:
    1. Start with the text of Genesis 22:8: “ויאמר אברהם אלהים יראה לו השה לעלה בני וילכו שניהם יחדו”.
    2. Take word 11: יחדו.
  The right side is simply יחדו.
  Both sides come to יחדו, so the claim holds.

Part 8. The claim is that the number of words in Genesis 22:8 equals 11.
  The left side:
    1. Start with the text of Genesis 22:8: “ויאמר אברהם אלהים יראה לו השה לעלה בני וילכו שניהם יחדו”.
    2. Count the words: 11.
  The right side is simply 11.
  Both sides come to 11, so the claim holds.

Part 9. The claim is that it is not the case that the word יחדו is one of the words of Genesis 22:1-5.
  Nothing can be pointed to in order to show an absence, so the checker looked at all 90 possibilities. None of them fits, so the denial holds.

Part 10. The claim is that it is not the case that the word יחדו is one of the words of Genesis 22:7.
  Nothing can be pointed to in order to show an absence, so the checker looked at all 17 possibilities. None of them fits, so the denial holds.

Part 11. The claim is that it is not the case that the word יחדו is one of the words of Genesis 22:9-14.
  Nothing can be pointed to in order to show an absence, so the checker looked at all 103 possibilities. None of them fits, so the denial holds.

This result depends on:
  - the text of Genesis as it stands in this edition (UXLC 2.6, build 27.7)
```

## Exegesis

In this passage Abraham climbs the mountain with his son Isaac, whom God has told him to offer as a sacrifice. Isaac carries the wood. Abraham carries the fire and the knife. Halfway up, Isaac asks, 'Here is the fire and the wood, but where is the lamb?' Abraham answers, 'God will see to the lamb, my son.' The letters show a quiet frame around this exchange. The same three words, vayelkhu shneihem yaḥdav, 'and the two of them went together,' close the verse just before the question and the verse just after the answer. The word yaḥdav, 'together,' appears nowhere else in the whole scene. Rashi, the great medieval commentator, follows an ancient midrash, a rabbinic teaching drawn from the text. Before the question, he says, only Abraham knew. After the answer, Isaac understood. Yet they walked on in the same way, with one equal heart. The Torah spends its word 'together' only here, on either side of the hardest words a father and son could say. Their unity is not something they had before the truth was spoken. It is what they chose once the truth had been spoken.

**What was proved:** The phrase 'and the two of them went together' ends both Genesis 22:6 and 22:8, and the word 'together' occurs nowhere else in Genesis 22:1-14.

## Record

- Passage: Genesis 22:1-14
- Run: 2026-12-11T08:29:17-05:00
- Models: claude-opus-5-5 (proposing, refining, exegesis), claude-opus-5-5 (judging), effort high
- Style: deep, theorems that reach beyond one word against another; known, teachings already in the tradition
- Text: Torah, Unicode/XML Leningrad Codex, UXLC 2.6, build 27.7
- Exploration: 12 tool calls before proposing
- Library: masorah, 2 entries consulted so as not to repeat them (signed 2026-12-10T21:06:49Z)
- Tokens: 33,271 in (130,384 more read from cache), 38,733 out, over 9 calls
