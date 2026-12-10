# Genesis 17:1-8: an exegesis by proof

## The theorem: Whole and dead share their letters

The letters of תמים (tamim, 'whole, blameless'), the last word of God's charge to Abram in Genesis 17:1, rearranged give מתים (metim, 'dead'). That word appears in Exodus 12:33, where the Egyptians cry 'we are all dead men' and press Israel to leave.

*Why it was proposed.* In Genesis 17:1 God tells Abram, at ninety-nine, 'walk before Me and be tamim.' Rashi, the classic medieval commentator, takes this to mean the wholeness that circumcision gives. Rearranging letters (tzeruf) is the strongest link the Ramak recognises. If the word for 'whole' is made of the same letters as 'dead', that sets the covenant's wholeness against mortality. The anagram is named in advance and tied to one verse, so the claim either holds or fails. Exodus 12:33 is a fitting place to look, because there the covenant people are spared while Egypt counts itself dead.

*Known or new.* New: the model knows of no earlier source for it.

### Formal statement and proof

```
theorem : permutation(תמים, מתים) and occurs(מתים, torah("Exodus 12:33"))
by split(witness([2, 1, 3, 4], decide), witness(12, decide))
```

Checked by the proof kernel of remez (kernel 2). The model's opinion played no part in this verdict.

### The proof in plain words

```
PROVED

This claim has 2 parts, and all of them must hold.

Part 1. The claim is that מתים is written with exactly the letters of תמים, in another order.
  The proof gives the order in which to take the letters of תמים: 2nd, 1st, 3rd, 4th.
  That gives מ, ת, י, מ, which spells מתים. So the claim holds.

Part 2. The claim is that the word מתים is one of the words of Exodus 12:33.
  The proof says where: it is word 12 of Exodus 12:33.
  The word there is מתים, so the claim holds.

This result depends on:
  - the text of Exodus as it stands in this edition (UXLC 2.6, build 27.7)
```

### Exegesis

In Genesis 17:1 God appears to Abram, ninety-nine years old, and charges him: "Walk before Me and be tamim," meaning whole or blameless. Rashi, the great medieval commentator, reads this wholeness as what circumcision, the sign of God's covenant (a binding pledge between God and Abraham's line), would give him. Rearrange the four letters of tamim and they spell metim, "dead." That word appears in Exodus 12:33, on the night of the last plague. The Egyptians press Israel to leave, crying, "We are all dead men." This pairing is a new reading, not one handed down by the tradition. Still, it opens something real. The same letters can make up wholeness or death. The difference lies in how they are ordered, and so in how a life is ordered. Abram is told to walk before God, to set his life in a particular order, and that order is wholeness. Egypt, on the night Israel is spared, finds the same letters arranged as death. The covenant here does not abolish human frailty. It arranges the very stuff of mortality into a whole life lived in God's presence.

**What was proved:** The letters of tamim ("whole") in Genesis 17:1, reordered, spell metim ("dead"), and metim is the twelfth word of Exodus 12:33.

## Record

- Run: 2026-12-10T14:26:11-05:00
- Models: claude-opus-5-5 (proposing, refining, exegesis), claude-opus-5-5 (judging), effort high
- Preference: new findings
- Text: Torah, Unicode/XML Leningrad Codex, UXLC 2.6, build 27.7
- Tokens: 10,767 in (11,240 more read from cache), 16,713 out, over 5 calls
