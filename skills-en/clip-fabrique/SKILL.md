---
name: clip-fabrique
description: Turn the daily order into finished clips by launching the designers, editors and checkers, then queue them. Use for "run the factory", "make today's clips".
---

# The factory (two or three times a day)

You split the work and you decide. You don't design and you don't edit yourself.

1. Read `suivi/ordre.json`. If it isn't dated today, follow `/clip-gerant` first.
2. For each line without a sheet: launch an agent with `/clip-concepteur` (big model).
3. For each finished sheet: launch an agent with `/clip-monteur` (light model). Three agents at a time at most, two renders at a time.
4. For each edited clip: launch a NEW agent with `/clip-controleur` (light model).
5. Accepted: `python3 poste.py ajoute …` with the time given by the daily order. Rejected: back to the editor with the list.
6. Write in the journal: clips queued, clips rejected and why.

**Never hand back while an agent is still working**: your final answer stops them all. Give each agent a short, complete brief, and tell it to search the
transcripts instead of reading them whole. That is what cuts the token bill.
