# One round thrown out, and why

Written December 28, 2026, at 10:09 AM, while the test was still running, with two rounds done or under way.

Between 10:01:35 and 10:06:54 I tested another program on the same laptop. From 10:04:01 to 10:05:37 it started real busy programs, which is exactly what this test is measuring. That covers part of round 1 (the second round; counting starts at 0).

- **What's thrown out:** all 25 rows of round 1, picked by the clock. I had already seen that its `10000` rows were slow.
- **Where they are:** `runs-disturbed.jsonl`, unchanged.
- **What replaces it:** one more full round, run after the others by the same frozen program. The rules, the program and the scorer haven't changed.
