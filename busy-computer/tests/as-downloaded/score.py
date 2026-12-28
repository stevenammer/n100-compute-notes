"""Applies RULES.md. Refuses an edited, doubled or unfinished run."""
import collections, hashlib, json, math, os, sys
os.chdir(os.path.dirname(os.path.abspath(__file__)))
frozen = {p[1]: p[0] for l in open('FROZEN.sha256') if len(p := l.split()) == 2}
for f in frozen:
    if hashlib.sha256(open(f, 'rb').read()).hexdigest() != frozen[f]: sys.exit(f'{f} changed since it was frozen')
R = [json.loads(l) for l in open(sys.argv[1] if len(sys.argv) > 1 else 'runs.jsonl')]; S, L = ['four-equal', 'four-passive'], [0, 1, 2, 4]
n = collections.Counter((r['round'], r['setting'], r['busy']) for r in R); need = {(r, s, k) for r in range(3) for s in S for k in L}
if any(v > 1 for v in n.values()) or set(n) - need: sys.exit('doubled or unexpected rows')
if set(n) != need: sys.exit(f'unfinished: {len(n)} of {len(need)}. It decides nothing.')
G = collections.defaultdict(list); [G[r['setting'], r['busy']].append(r) for r in R]
mean = lambda x: sum(x) / len(x); keep = lambda r: r['work'] / r['alone'] if r['alone'] else 1.0; W = lambda s, k: mean([r['write'] for r in G[s, k]])
print(f"{'setting':13} busy  write (each round)          read  others keep  typical answer")
for s in S:
    for k in L: rd = mean([r['read'] for r in G[s, k]]); print(f"{s:13} {k:3}  {W(s, k):5.2f} ({', '.join(format(r['write'], '.2f') for r in sorted(G[s, k], key=lambda r: r['round']))})   {rd:5.1f}  {mean([keep(r) for r in G[s, k]]):9.0%}  {300 / rd + 100 / W(s, k):8.0f} s")
wins = sum(x['write'] > y['write'] for k in L[1:] for x in G['four-passive', k] for y in G['four-equal', k] if x['round'] == y['round']); gain = {k: W('four-passive', k) / W('four-equal', k) for k in L}
print(f"\nfaster in {wins} of 9 busy pairs (sign test p = {sum(math.comb(9, i) for i in range(wins, 10)) / 512:.4f}); " + ', '.join(f'{gain[k]:.1f}x with {k} busy' for k in L[1:]) + f"; alone {gain[0]:.0%} of default -> {'IT MATTERS' if wins == 9 and gain[1] >= 2 else 'NOT BY THIS RULE'}")
