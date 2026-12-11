# The theorem: Moriah is made of 'the mountains'

The letters of המריה (ha-Moriah, 'the land of Moriah') can be rearranged to spell ההרים (he-harim, 'the mountains'). Both words appear in the same verse, Genesis 22:2. The final form of mem (ם) at the end of ההרים counts as an ordinary mem.

*Why it was proposed.* At the start of the story God tells Abraham to take Isaac to 'the land of Moriah' and offer him 'on one of the mountains (ההרים) that I will tell you.' The place is named but not yet shown. If the name Moriah is made of the very letters of 'the mountains,' the verse would be pointing to the hidden place twice in one sentence. The midrash (early rabbinic interpretation) offers many readings of the name Moriah, such as teaching, myrrh and awe. This letter link inside the verse is not among those classical derivations of the name.

*Known or new.* New: the model knows of no earlier source for it.

## Formal statement and proof

```
theorem : permutation(המריה, ההרים) and occurs(המריה, torah("Genesis 22:2")) and occurs(ההרים, torah("Genesis 22:2"))
by split(witness([1, 5, 3, 4, 2], decide), witness(16, decide), witness(22, decide))
```

Checked by the proof kernel of remez (kernel 3).

## The proof in plain words

```
PROVED

This claim has 3 parts, and all of them must hold.

Part 1. The claim is that ההרים is written with exactly the letters of המריה, in another order.
  The proof gives the order in which to take the letters of המריה: 1st, 5th, 3rd, 4th, 2nd.
  That gives ה, ה, ר, י, מ, which spells ההרים. So the claim holds.

Part 2. The claim is that the word המריה is one of the words of Genesis 22:2.
  The proof says where: it is word 16 of Genesis 22:2.
  The word there is המריה, so the claim holds.

Part 3. The claim is that the word ההרים is one of the words of Genesis 22:2.
  The proof says where: it is word 22 of Genesis 22:2.
  The word there is ההרים, so the claim holds.

This result depends on:
  - the text of Genesis as it stands in this edition (UXLC 2.6, build 27.7)
```

## Exegesis

In this passage God tells Abraham to take his son Isaac to "the land of Moriah" and offer him there "on one of the mountains that I will tell you." The place is named, but Abraham is not yet shown exactly where it is. He must set out and trust.

The Hebrew for "the Moriah" is ha-Moriah, written with five letters. The Hebrew for "the mountains" is he-harim, and it uses those same five letters in a different order. Both words sit in this one verse. So the name of the land already holds, in its letters, the mountains among which the hidden spot lies. The verse speaks of the destination twice, once as a name and once as a landscape, and the two are made of the same material.

Spiritually this is a quiet picture of faith. Abraham hears a name he cannot yet see as a place. Yet the place is already folded inside the word he has been given. What God will later "tell" him is in some sense already present in the first command. The journey does not add something new. It slowly unfolds what was there from the start, the way rearranged letters show a second word that was waiting all along.

**What was proved:** The letters of ha-Moriah (המריה) rearrange exactly into he-harim (ההרים, "the mountains"), and both words appear in Genesis 22:2.

## Record

- Passage: Genesis 22:1-14
- Run: 2026-12-10T22:46:52-05:00
- Models: claude-opus-5-5 (proposing, refining, exegesis), claude-opus-5-5 (judging), effort high
- Style: simple, one relation between two words
- Text: Torah, Unicode/XML Leningrad Codex, UXLC 2.6, build 27.7
- Exploration: 12 tool calls before proposing
- Library: masorah, 2 entries consulted so as not to repeat them (signed 2026-12-10T21:06:49Z)
- Tokens: 26,744 in (167,520 more read from cache), 24,403 out, over 10 calls
