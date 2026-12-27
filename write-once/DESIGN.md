# Write the code once, then stop asking the model (written before seeing any data or result)
Question: on a 4-core laptop, how much repetitive text work can move from a small local model to code that same model wrote, and how often is that code wrong without saying so?

Method, fixed in advance
1. Day one: the model answers the 20 "seen" items itself. No truth is used anywhere.
2. (Held-back rule in code: of the 10 it never saw, at least 7 answered and at most 1 disagreement.) The model gets the instruction, 10 of those items with its own answers, and writes `solve(text)`, which must return None when unsure.
3. The code runs in a sandbox on the other 10 seen items. It is accepted only if it agrees with the model on at least 9 of the 10 and answers at least 7. Up to 3 tries, each shown the disagreements from its first 10 only.
4. In use: code answers if accepted, it returns an answer, and the text looks like what it has seen (a shape guard). Otherwise the model answers.
5. Every 10th code answer is also asked to the model. One disagreement retires the code for that chore.
Arms: A model every time. B code plus fallback. C code without the shape guard, to show what the guard buys.
Main numbers: share answered by code, wrong answers by code (silent errors), accuracy and seconds against arm A.
It counts as a win only if: at least 40% of same-format items are answered by code, code is wrong on under 2% of what it answers, and overall accuracy is no worse than arm A by more than 2 points.
A loss is published too.
