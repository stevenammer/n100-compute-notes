"""Applies RULES.md. Refuses an edited, doubled or unfinished run."""
import collections, hashlib, json, math, os, sys
os.chdir(os.path.dirname(os.path.abspath(__file__)))
frozen = {p[1]: p[0] for l in open('FROZEN.sha256') if len(p := l.split()) == 2}
for f in ('RULES.md', 'bench_confirm.py', 'score.py', '../bench.py'):
    if hashlib.sha256(open(f, 'rb').read()).hexdigest() != frozen[f]: sys.exit(f'{f} changed since it was frozen')
R = [json.loads(l) for l in open(sys.argv[1] if len(sys.argv) > 1 else 'runs.jsonl')]; S = ['live', 'live-passive', 'three-equal', 'four-passive']; L = [0, 1, 2, 4]
n = collections.Counter((r['round'], r['setting'], r['busy']) for r in R); need = {(r, s, k) for r in range(3) for s in S for k in L}
if any(v > 1 for v in n.values()) or set(n) - need: sys.exit('doubled or unexpected rows')
if set(n) != need: sys.exit(f'unfinished: {len(n)} of {len(need)}. It picks nothing.')
G = collections.defaultdict(list); [G[r['setting'], r['busy']].append(r) for r in R]
mean = lambda x: sum(x) / len(x); keep = lambda r: r['work'] / r['alone'] if r['alone'] else 1.0; W = lambda s, k: mean([r['write'] for r in G[s, k]]); T = lambda s, k: 300 / mean([r['read'] for r in G[s, k]]) + 100 / W(s, k); cost = lambda s: mean([(1 - mean([keep(r) for r in G[s, k]])) * k * T(s, k) for k in L[1:]])
print(f"{'setting':13} busy  write (each round)          read  others keep  typical answer")
for s in S:
    for k in L: print(f"{s:13} {k:3}  {W(s, k):5.2f} ({', '.join(format(r['write'], '.2f') for r in sorted(G[s, k], key=lambda r: r['round']))})   {mean([r['read'] for r in G[s, k]]):5.1f}  {mean([keep(r) for r in G[s, k]]):9.0%}  {T(s, k):8.0f} s")
wins = sum(x['write'] > y['write'] for k in L[1:] for x in G['live-passive', k] for y in G['live', k] if x['round'] == y['round']); gain = {k: W('live-passive', k) / W('live', k) for k in L}
yes = wins == 9 and all(gain[k] >= 3 for k in L[1:]) and gain[0] >= .9
print(f"\nAnswer 1, the single change: faster in {wins} of 9 busy pairs (sign test p = {sum(math.comb(9, i) for i in range(wins, 10)) / 512:.4f}); {', '.join(f'{gain[k]:.1f}x with {k} busy' for k in L[1:])}; idle {gain[0]:.0%} of live -> {'YES' if yes else 'NO'}")
g = {s: math.prod(T(s, k) for k in L) ** .25 for s in S}; fit = [s for s in S if W(s, 0) / W('live', 0) >= .9 and mean([keep(r) for r in G[s, 2]]) >= .75]; best = min(fit, key=g.get); near = [s for s in fit if g[s] <= 1.1 * g[best]]
print('Answer 2:', '; '.join(f'{s} {g[s]:.0f} s, idle {W(s, 0) / W("live", 0):.0%}, others lose {cost(s):.0f} s per answer' for s in S), '| allowed:', fit, '| within 10%:', near, '-> recommend', min(near, key=cost))
