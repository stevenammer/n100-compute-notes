"""Applies RULES.md to runs.jsonl. Written at 10:01 AM on December 27, with 23 of 64 cells in and none of them averaged yet."""
import collections, math, os, sys
from check_runs import load, DESIGN
os.chdir(os.path.dirname(os.path.abspath(__file__)))
try:
    R, missing = load(sys.argv[1] if len(sys.argv) > 1 else "runs.jsonl")
except (OSError, ValueError) as error:
    sys.exit(f"Invalid run. No selection. {error}")
G = collections.defaultdict(list); [G[r["setting"], r["busy"]].append(r) for r in R]; S = ["live"] + sorted({r["setting"] for r in R} - {"live"}); L = sorted({r["busy"] for r in R})
mean = lambda x: sum(x) / len(x); keep = lambda r: r["work"] / r["alone"] if r["alone"] else 1.0
ANSWER = (300, 100)  # a typical chore: read 300 tokens, write 100
print(f"{'setting':12} busy  n  write (low-high)     read   others keep  p99 ms  whole answer  others lose per answer")
for s in S:
    for k in L:
        g = G[s, k]
        if not g: continue
        w, rd, kp = mean([r["write"] for r in g]), mean([r["read"] for r in g]), mean([keep(r) for r in g]); took = ANSWER[0] / rd + ANSWER[1] / w
        print(f"{s:12} {k:3} {len(g):3}  {w:5.2f} ({min(r['write'] for r in g):.2f}-{max(r['write'] for r in g):.2f})  {rd:6.1f}  {kp:9.0%}  {mean([r['p99'] for r in g]):7.1f}  {took:8.0f} s  {(1 - kp) * took * k:10.0f} s of one program")
if missing:
    print(f"Incomplete run. {len(R)} of {len(DESIGN)} measurements. No selection.")
    for r, setting, busy in missing:
        print(f"Missing round {r}, {setting}, load {busy}")
    sys.exit(2)
print("\nThe rule: at least 3x live's writing with 2 busy, at most 10% lost when idle, others keep at least 75% with 2 busy")
ok = {}
for s in S[1:]:
    a = mean([r["write"] for r in G[s, 2]]) / mean([r["write"] for r in G["live", 2]]); b = mean([r["write"] for r in G[s, 0]]) / mean([r["write"] for r in G["live", 0]]); c = mean([keep(r) for r in G[s, 2]])
    good = (a >= 3, b >= .9, c >= .75); print(f"{s:12} {a:5.1f}x with 2 busy {'ok' if good[0] else 'NO'} | {b:.0%} of live when idle {'ok' if good[1] else 'NO'} | others keep {c:.0%} {'ok' if good[2] else 'NO'} | {'PASSES' if all(good) else 'fails'}")
    if all(good): ok[s] = mean([r["write"] for r in G[s, 2]])
print("winner:", max(ok, key=ok.get) if ok else "none, nothing changes")
for s in S[1:]:
    wins = n = 0
    for r in range(max(x["round"] for x in R) + 1):
        for k in (1, 2, 4):
            a, b = [x["write"] for x in G[s, k] if x["round"] == r], [x["write"] for x in G["live", k] if x["round"] == r]
            if a and b: n += 1; wins += a[0] > b[0]
    print(f"{s}: wrote faster than live in {wins} of {n} busy pairs, sign test p = {sum(math.comb(n, i) for i in range(wins, n + 1)) / 2 ** n:.5f}")
