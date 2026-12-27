#!/usr/bin/env python3
"""Wait, without any AI, until something really changes. Then print what changed and exit.

An agent runs this in the background instead of polling. While nothing changes it costs no model calls.
Each source is a command that prints one line per item. A line not seen before is news.

    wake.py --state seen.json --every 600 --source drive='python3 list_drive.py' --source jobs='./jobs.sh'

Exit codes: 0 news, 3 nothing new (--once or --for ran out), 4 a source kept failing.
"""
import argparse, json, os, subprocess, sys, time


def read(command, seconds):
    r = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=seconds)
    if r.returncode:
        raise RuntimeError((r.stderr.strip() or f"exit {r.returncode}").splitlines()[-1][:200])
    return [line for line in r.stdout.splitlines() if line.strip()]


def load(path):
    try:
        with open(path) as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def save(path, state):
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w") as f:
        json.dump(state, f)
    os.replace(tmp, path)


def check(sources, state, timeout=60):
    """One look at every source. Returns (news, failures) and updates state. A first look only sets the baseline."""
    news, failures = [], []
    for name, command in sources.items():
        try:
            lines = read(command, timeout)
        except (RuntimeError, subprocess.TimeoutExpired, OSError) as e:
            failures.append((name, str(e)[:200]))
            continue
        old = state.get(name)
        if old is not None:
            before = set(old)
            news += [(name, line) for line in dict.fromkeys(lines) if line not in before]
        # Keep what was seen: an item that drops off a "recent" list and comes back is not news.
        state[name] = list(dict.fromkeys([*lines, *(old or [])]))[:5000]
    return news, failures


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--source", action="append", required=True, metavar="NAME=COMMAND")
    p.add_argument("--state", required=True)
    p.add_argument("--every", type=float, default=600)
    p.add_argument("--for", dest="limit", type=float, default=0, help="give up after this many seconds")
    p.add_argument("--once", action="store_true")
    p.add_argument("--max-failures", type=int, default=6)
    a = p.parse_args(argv)
    sources = {}
    for s in a.source:
        name, sep, command = s.partition("=")
        if not sep or not name or not command:
            p.error(f"--source needs NAME=COMMAND, got {s!r}")
        sources[name] = command
    state, started, failed = load(a.state), time.monotonic(), {}
    while True:
        news, failures = check(sources, state)
        # Print before saving: a crash in between repeats the news, it never loses it.
        for name, line in news:
            print(f"NEW {name}: {line}", flush=True)
        save(a.state, state)
        broken = dict(failures)
        failed = {n: failed.get(n, 0) + 1 for n in broken}
        for n in [n for n, count in failed.items() if count >= a.max_failures or a.once]:
            print(f"BROKEN {n}: {broken[n]}", flush=True)
        if news:
            return 0
        if any(c >= a.max_failures or a.once for c in failed.values()):
            return 4
        if a.once or (a.limit and time.monotonic() - started >= a.limit):
            return 3
        time.sleep(a.every)


if __name__ == "__main__":
    sys.exit(main())
