# Stop paying a model to check for nothing

An AI agent told to "check every 10 minutes" wakes a large model each time, and the model re-reads the whole conversation to learn that nothing happened.

I counted about a month of my own Claude Code logs, up to December 26, 2026:

| | |
|---|---|
| Scheduled "anything new?" checks | 938 |
| Checks that used two tool calls or fewer | 862 (92%) |
| Cached tokens re-read for all of them | about 224 million |
| Fresh input tokens | about 9 million |
| Output tokens | about 0.44 million |

`wake.py` moves the waiting out of the model. It runs any commands you give it, remembers the lines it has seen, and exits only when a new line appears. Run it as a background task: an agent that is notified when a background task ends wakes once, with the news in hand. While nothing changes there are no model calls.

    python3 wake.py --state seen.json --every 600 \
      --source files='python3 list_recent_files.py' \
      --source phone="adb devices | awk '\$2==\"device\"{print \$1}'"

- The first look only sets the baseline.
- News prints before it is saved, so a crash repeats news and never loses it.
- A source that keeps failing wakes you with `BROKEN`, instead of looking like "nothing new".
- One broken source doesn't hide news from another.

Python standard library only. Tests: `pip install pytest`, then `python3 -m pytest test_wake.py` (8 pass).

**Limits.** One person's logs. They're private and not in this repo, so nobody else can check the counts. "Two tool calls or fewer" is my stand-in for "found nothing"; I didn't read all 862. Cached tokens are much cheaper than fresh ones, so 224 million is not 224 million at full price. I haven't yet measured a month with the watcher on. The idea isn't new: it is a file watcher for agents.
