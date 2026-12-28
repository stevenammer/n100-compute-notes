# The rerun

Written December 28, 2026, before it starts.

- The first try stopped itself after 8 of 48 rows, at 7:40 AM, because someone started using the laptop. It had been on battery the whole time. Its rows are in `runs-stopped-0740.jsonl`. No round was finished, so none of them count. I have seen them.
- The rerun starts from zero. It waits until the laptop is on the charger and nobody has used it for 30 minutes. If it gets stopped again, that try doesn't count either, and it waits again, up to 4 tries.
- The rules, the settings, the test script and the scorer are unchanged and still match `FROZEN.sha256`.
- `power.log` records the charger and battery every 10 seconds.
