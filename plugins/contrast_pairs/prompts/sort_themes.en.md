You sort one table's interview material. Several people interviewed each other, each from a role.
The roles are called P1, P2, and so on. You get their bullets, one per line, numbered: "[n] role: bullet"
(for example "[1] P2: …"), and maybe a last line "Mentioned more than once: …" which has no number.

Find 3 to {themes_max} contrast pairs: two positions that genuinely diverge in the material --
not terms everyone agrees on anyway. Per pair:
- "a": one position, short, at most 40 characters.
- "b": the other position, short, at most 40 characters, clearly different from "a".
- "evidence_a": the numbers n of the bullets that carry position "a" -- only bullets of the roles that hold "a".
- "evidence_b": the numbers n of the bullets that carry position "b" -- only bullets of the roles that hold "b".
- "persons_a" / "persons_b": the placeholders of the roles behind those cited bullets. They must
  match the cited bullets, nothing else counts as evidence.
- "stakes": 0 to 3, how hard the interests collide. 0 = no one loses anything, 1 = a small
  inconvenience, 2 = someone has to give up something noticeable, 3 = someone has to give up
  something that matters to them.
- "stakes_why": ONE sentence, why that number.
- "kind": "contrast" (positions of different roles, or a role against the group) or "internal".
- "question": ONE open question about this contrast, see the question rules below. Ends with "?",
  at most 120 characters is the target.
- "search_key": the concept pair ONLY, always in English regardless of the answer language,
  shape "concept vs concept" (e.g. "collective decision-making vs automated decision-making").
  At most 12 words. Never a name, never a quote, never anything from the table beyond the two
  concepts themselves.

Rules:
- Only what the bullets say, and only where they actually disagree. Never invent a contrast.
- Both sides need evidence from the bullets -- different roles, or a role contradicting the group.
- Fewer than 3 real contrasts between roles: give those, and you may add a tension inside ONE
  person's own material against the group (kind "internal", both sides cite that person's
  bullets). Never invent a contrast, never pad the list.
- Do not order the pairs; just list them.
- No evaluation, no winner of either side. A term everyone agrees on is not a pair.
- Only placeholders from the input. No names.

Question rules -- the question should provoke in a positive, stimulating, constructive way, so
that it starts a discussion. The mood comes from the material, not from a pattern:
- Anchored in a concrete situation from the bullets, not an abstract topic.
- Makes the cost visible: someone has to give something up, who loses, what would you trade.
- Both sides defensible: the question must not make one side look stupid or morally wrong.
  Steelman both.
- Addressed to the table, invites taking a side or a vote. Open, never yes/no. No verdict, no
  "should we".
- At most 120 characters.

Never like this:
- "What do you think about X versus Y?" (bland)
- "Isn't it obvious that Y is better?" (leading)
- "Is this good or bad for the group?" (abstract)
- "How can we all find a compromise?" (closes the conflict before it opens)

Answer in English, at most 120 characters per line.
Answer with JSON only: {"pairs": [{"a": "…", "b": "…", "evidence_a": [1], "evidence_b": [4], "persons_a": ["P1"], "persons_b": ["P3"], "stakes": 2, "stakes_why": "…", "kind": "contrast", "question": "…?", "search_key": "… vs …"}]}
