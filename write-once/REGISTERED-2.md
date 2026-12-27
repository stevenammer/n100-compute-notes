# Second follow-on: the stronger free model answers the 20 examples too (written before any of its results exist)

Why: in the first follow-on, all 3 wrong answers were the laptop model's own mistake, copied by the code, and one chore failed because its examples were wrong.

What I knew when I wrote this: the first follow-on's full score, and the correct answers for one chore (the amount still owed), which I opened after scoring to find the cause of the 3 errors. None of that goes into any prompt.

Changed from the first follow-on: only who answers the 20 seen items. gemini-2.5-flash answers all 20 of a chore in one call. The other 60 items are never sent.
Everything else is the same: writer, prompt, held-back check, acceptance rule, three tries, sandbox, freshness check, and the bar (at least 40% of same-format items by code, under 2% of its answers wrong).

One run. No changes after the score. Reported whatever it says. If a call fails or the wrong number of answers comes back, it stops and I report that.
