# Follow-on: a stronger free model writes the code once (written before any of its results exist)

Question: the 4B model on the laptop often can't write code good enough to be accepted. If a free cloud model writes it once instead, how much of the work can code take over, and how often is it wrong without saying so?

What I already knew when I wrote this: the local model's code had been accepted on 2 of the first 7 chores. I had read one rejected try (it crashed converting "Total: $..." to a number, and the runner reports a crash only as "gave None"). I had not opened the truth file or scored anything.

Changed from DESIGN.md: only the writer. gemini-2.5-flash, free tier, temperature 0, with a higher output limit (8,192) because its hidden thinking counts against the limit.
Kept the same: the chores, the prompt, the 20 seen items with the local model's own answers, the held-back check, the acceptance rule, three tries, the sandbox and the shape guard. The code path is run.py's own code() function.

Reported, whatever it says:
1. Chores accepted, of 12.
2. Same-format items: share answered by code, and wrong answers by code.
3. Changed-format items: share the code handed back, and wrong answers by code. This is the "does it notice it's out of date" question.
4. 2 and 3 again without the shape guard, to show what the guard buys.
5. Costs: calls, tokens and seconds to write; seconds to check; time per item to run.

Bar, the same as the main experiment: at least 40% of same-format items answered by code, and code wrong on under 2% of what it answers. The third part (overall accuracy within 2 points of asking the local model every time) can only be judged when the local model has answered everything. So can the every-tenth-answer check, so its effect isn't in these numbers.

One run. No changes after seeing the score. This can't affect the main experiment: its files are frozen and hashed.
