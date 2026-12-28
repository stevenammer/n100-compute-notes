# If you already checked this exact file, do you need to check it again?

A script checks 120 Python files for syntax errors, a quarter of them broken on purpose, with some files coming back a second, third or fourth time. The cache remembers a result by the file's contents, the checker's version and its settings.

| Repeats in 132 checks | Time saved, same process | Time saved, new process each time |
|---|---|---|
| 0 | -1% | 0% |
| 40 | 34% | 30% |
| 63 | 42% | 47% |
| 95 | 66% | 71% |

- **No repeats, nothing saved.** The whole question is how often your own work repeats, and I haven't measured mine.
- **Keyed by contents: no wrong answers.**
- **Keyed by file name: 12 wrong answers.** Those are the 12 files the script changes on purpose while keeping the name. It shows the mistake is real, not how often it would happen to you.

Run it: `python3 run.py`. Nothing to install. Your seconds will differ. The counts shouldn't.
