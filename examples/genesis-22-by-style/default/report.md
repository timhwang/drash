# The theorem: The ram, hidden until it is seen

In verse 8 Abraham tells Isaac אלהים יראה לו, 'God will see to it Himself'. The first letters of these words spell איל, 'ram'. The claim is that the word איל itself appears nowhere in verses 1–12. It first appears in verse 13, introduced by וירא, 'and he saw', a form of the same verb, and verse 14 names the place יראה, 'will see'.

*Why it was proposed.* On the way up the mountain Isaac asks where the lamb for the offering is, and Abraham's reply sounds like faith or like evasion. Notarikon, reading a word from the first letters of a phrase, would show the answer already inside the reply: the ram is spelled out before it exists in the story. The claim also checks that this is the only place the ram is present before verse 13. The verb of seeing then runs through the whole scene: God 'will see' (v. 8), Abraham 'saw' the ram (v. 13), and the place is called 'the LORD will see' (v. 14). The hidden word and the plain story would meet at the same verb.

*Known or new.* New: the model knows of no earlier source for it.

## Formal statement and proof

```
theorem : initials("אלהים יראה לו") = איל and not occurs(איל, torah("Genesis 22:1-12")) and occurs(איל, torah("Genesis 22:13")) and occurs(וירא, torah("Genesis 22:13")) and occurs(יראה, torah("Genesis 22:14"))
by split(decide, decide, witness(7, decide), witness(5, decide), witness(7, decide))
```

Checked by the proof kernel of remez (kernel 3).

## The proof in plain words

```
PROVED

This claim has 5 parts, and all of them must hold.

Part 1. The claim is that the first letters of the words of “אלהים יראה לו” equals איל.
  The left side:
    1. Start with “אלהים יראה לו”.
    2. Take the first letter of each word: איל.
  The right side is simply איל.
  Both sides come to איל, so the claim holds.

Part 2. The claim is that it is not the case that the word איל is one of the words of Genesis 22:1-12.
  Nothing can be pointed to in order to show an absence, so the checker looked at all 206 possibilities. None of them fits, so the denial holds.

Part 3. The claim is that the word איל is one of the words of Genesis 22:13.
  The proof says where: it is word 7 of Genesis 22:13.
  The word there is איל, so the claim holds.

Part 4. The claim is that the word וירא is one of the words of Genesis 22:13.
  The proof says where: it is word 5 of Genesis 22:13.
  The word there is וירא, so the claim holds.

Part 5. The claim is that the word יראה is one of the words of Genesis 22:14.
  The proof says where: it is word 7 of Genesis 22:14.
  The word there is יראה, so the claim holds.

This result depends on:
  - the text of Genesis as it stands in this edition (UXLC 2.6, build 27.7)
```

## Exegesis

Abraham climbs Mount Moriah to offer his son Isaac, as God has commanded. Isaac asks where the lamb is. Abraham answers, "Elohim yir'eh lo": "God will see to it Himself." The answer sounds like faith, or perhaps like a father who cannot bear to say more. Read by notarikon, the old practice of forming a word from the first letters of a phrase, the reply holds something more. The initials spell ayil, "ram." The ram is named in Abraham's mouth before it exists in the story. In the first twelve verses that word appears only there, folded inside the answer. Then in verse 13 Abraham lifts his eyes, "vayar" ("and he saw"), and there is the ram, caught in a thicket. In verse 14 he names the place "the LORD will see." One verb of seeing runs through the whole scene: God will see, Abraham saw, the place is called Seeing. Faith here is not a guess. It is speech that already carries what it waits for. Abraham said more than he could see, and the seeing came afterward and met his words.

**What was proved:** The initials of "אלהים יראה לו" spell איל (ram), a word absent from Genesis 22:1–12 that first appears in verse 13 alongside וירא ("and he saw"), while verse 14 contains יראה ("will see").

## Record

- Passage: Genesis 22:1-14
- Run: 2026-12-10T22:46:52-05:00
- Models: claude-opus-5-5 (proposing, refining, exegesis), claude-opus-5-5 (judging), effort high
- Style: default, no particular emphasis
- Text: Torah, Unicode/XML Leningrad Codex, UXLC 2.6, build 27.7
- Exploration: 12 tool calls before proposing
- Library: masorah, 2 entries consulted so as not to repeat them (signed 2026-12-10T21:06:49Z)
- Tokens: 29,349 in (169,534 more read from cache), 33,665 out, over 10 calls
