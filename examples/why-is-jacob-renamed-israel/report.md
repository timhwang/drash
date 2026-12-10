# Why is Jacob renamed Israel?

*A study of the whole Torah, starting from this question.*

*The segment is 5,853 verses long. The model read these passages closely: Genesis 32:23-33, Genesis 35:9-15, Genesis 25:19-34.*

## The theorem: Israel rearranged: 'a head to me' and 'song of God'

The five letters of ישראל (Israel) can be rearranged to spell לי ראש (li rosh, 'to me, a head'). They can also be rearranged to spell שיר אל (shir El, 'a song of God').

*Why it was proposed.* Jacob gets the name Israel after wrestling all night with a mysterious being at the river Jabbok (Genesis 32). The verse explains the name as 'you have striven with God.' Rashi, the classic 11th-century commentator, explains the change this way: people would no longer say Jacob won his blessings by trickery (עקבה, a word from the same root as Jacob's name, 'heel'), but by lordship (שררה) and openly. The rearrangement 'a head to me', a reading repeated by later kabbalistic and Hasidic writers, puts Rashi's idea of rank into the letters themselves. It also recalls the firstborn's right that Jacob bought from Esau in Genesis 25:31-34. 'Song of God' adds praise. Rearranging letters (tzeruf) is the strongest of the Ramak's methods, because it keeps every letter. If both readings hold exactly, the new name carries rank and praise, where the old name carries only 'heel'.

### Formal statement and proof

```
theorem : permutation(ישראל, "לי ראש") and permutation(ישראל, "שיר אל")
by split(witness([5, 1, 3, 4, 2], decide), witness([2, 1, 3, 4, 5], decide))
```

Checked by the proof kernel of remez (kernel 2). The model's opinion played no part in this verdict.

### The proof in plain words

```
PROVED

This claim has 2 parts, and all of them must hold.

Part 1. The claim is that “לי ראש” is written with exactly the letters of ישראל, in another order.
  The proof gives the order in which to take the letters of ישראל: 5th, 1st, 3rd, 4th, 2nd.
  That gives ל, י, ר, א, ש, which spells ליראש. So the claim holds.

Part 2. The claim is that “שיר אל” is written with exactly the letters of ישראל, in another order.
  The proof gives the order in which to take the letters of ישראל: 2nd, 1st, 3rd, 4th, 5th.
  That gives ש, י, ר, א, ל, which spells שיראל. So the claim holds.

This result depends on nothing beyond the letters themselves and their standard values.
```

### Exegesis

Jacob spends a night wrestling a mysterious being by a river. At dawn he will not let go until he is blessed, and he receives a new name: Israel, explained as "you have striven with God." His old name, Jacob, comes from the word for "heel". He was born grasping his twin Esau's heel, and he later won Esau's birthright by a clever bargain over a bowl of stew. Rashi, the great medieval commentator, says the new name means Jacob's blessings would no longer seem won by stealth, but by rightful rank, openly. The letters bear this out. Rearranged, the five letters of Israel spell li rosh, "to me, a head." The firstborn's place Jacob once bought quietly is now written into his very name. The same letters also spell shir El, "a song of God." Nothing is added and nothing is taken away. The man who grabbed from behind is the same man, made of the same letters, now set in a new order. Spiritually this is a picture of change that does not erase the past but reorders it, so that struggle becomes standing, and standing becomes praise.

**What was proved:** The five letters of the Hebrew name Israel (ישראל) can be rearranged exactly, with none added or left over, to spell both "to me, a head" (לי ראש) and "a song of God" (שיר אל).

## Record

- Run: 2026-12-10T13:57:39-05:00
- Models: claude-opus-5-5 (proposing, refining, exegesis), claude-opus-5-5 (judging), effort high
- Text: Torah, Unicode/XML Leningrad Codex, UXLC 2.6, build 27.7
- Tokens: 32,687 in (10,685 more read from cache), 23,525 out, over 6 calls
