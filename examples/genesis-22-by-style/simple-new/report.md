# The theorem: The test and the bush

The letters of נסה ('tested', in 'God tested Abraham') rearrange into סנה ('bush'). That word appears in Moses' blessing, which speaks of God as 'the One who dwelt in the bush'.

*Why it was proposed.* The binding story opens with the words 'God tested Abraham'. The bush is the burning bush, where God first spoke to Moses: it was full of fire and yet was not burnt up. Moses recalls it in his last blessing with the phrase 'the One who dwelt in the bush'. In the binding, Isaac is laid on the wood with the fire ready, and he too is not consumed. A plain rearrangement, the strongest of the Ramak's methods, would tie the word for the test to the image of fire that does not destroy. The link is offered here as a new observation.

*Known or new.* New: the model knows of no earlier source for it.

## Formal statement and proof

```
theorem : permutation(נסה, סנה) and occurs(סנה, torah("Deuteronomy 33:16"))
by split(witness([2, 1, 3], decide), witness(6, decide))
```

Checked by the proof kernel of remez (kernel 3).

## The proof in plain words

```
PROVED

This claim has 2 parts, and all of them must hold.

Part 1. The claim is that סנה is written with exactly the letters of נסה, in another order.
  The proof gives the order in which to take the letters of נסה: 2nd, 1st, 3rd.
  That gives ס, נ, ה, which spells סנה. So the claim holds.

Part 2. The claim is that the word סנה is one of the words of Deuteronomy 33:16.
  The proof says where: it is word 6 of Deuteronomy 33:16.
  The word there is סנה, so the claim holds.

This result depends on:
  - the text of Deuteronomy as it stands in this edition (UXLC 2.6, build 27.7)
```

## Exegesis

The binding of Isaac begins with a hard sentence: "God tested Abraham." God asks Abraham to offer his son on an altar. Abraham builds it, lays Isaac on the wood, and the fire stands ready. At the last moment an angel stops him, and Isaac lives.

The Hebrew word for "tested" is nissah. Its three letters, rearranged, spell seneh, "bush." That is the burning bush, where God first spoke to Moses. The bush was full of fire, yet it was not burnt up. At the end of his life Moses blesses the tribes and calls God "the One who dwelt in the bush." The very letters of that word sit inside "tested."

The Ramak, Rabbi Moshe Cordovero, read the Torah's letters as carrying meaning in every arrangement. Seen his way, the test holds the bush within it. Isaac on the altar is like the bush: surrounded by fire, yet not consumed. A test from God can look like burning. These letters suggest that God dwells inside the trial, as God dwelt in the flame, and that what passes through such fire may come out whole. For anyone facing an ordeal, this reading offers a quiet hope: the fire is real, and so is the Presence within it.

**What was proved:** The letters of נסה ("tested") rearrange exactly into סנה ("bush"), and סנה appears as the sixth word of Deuteronomy 33:16.

## Record

- Passage: Genesis 22:1-14
- Run: 2026-12-11T08:29:17-05:00
- Models: claude-opus-5-5 (proposing, refining, exegesis), claude-opus-5-5 (judging), effort high
- Style: simple, one relation between two words; new, findings not in the tradition
- Text: Torah, Unicode/XML Leningrad Codex, UXLC 2.6, build 27.7
- Exploration: 12 tool calls before proposing
- Library: masorah, 2 entries consulted so as not to repeat them (signed 2026-12-10T21:06:49Z)
- Tokens: 24,716 in (200,722 more read from cache), 22,813 out, over 11 calls
