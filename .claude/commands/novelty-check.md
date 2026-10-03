---
description: Check a proposed claim or new paper against our novelty claims
---
Input: $ARGUMENTS (a sentence we want to write, or a paper title/link that might overlap).

1. Read docs/CLAIMS.md (claims A–D, forbidden phrases, must-cite list).
2. If the input is a sentence: check it against the forbidden list and against the exact claim wording.
   Rewrite it to be no stronger than the verified claim. Never upgrade "to our knowledge" to "first".
3. If the input is a paper: search for it, read its abstract and, if possible, methods and baselines.
   State whether it does A, B, C or D, partially or fully, and quote the evidence.
4. Append a row to the "Search log" table in docs/CLAIMS.md (date, query/source, result).
5. If a claim is threatened, propose the documented novelty-gate pivot from docs/PLAN.md.
