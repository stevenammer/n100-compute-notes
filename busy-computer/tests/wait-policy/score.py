"""Applies RULES.md to runs.jsonl. Refuses a short, doubled or edited run."""
import collections, hashlib, json, os, sys
os.chdir(os.path.dirname(os.path.abspath(__file__)))
frozen = {p[1]: p[0] for l in open('FROZEN.sha256') if len(p := l.split()) == 2}
for f in ('RULES.md', 'bench_wait.py', '../bench.py'):
    if hashlib.sha256(open(f, 'rb').read()).hexdigest() != frozen[f]: sys.exit(f'{f} changed since it was frozen')
R = [json.loads(l) for l in open('runs.jsonl')]; S = ['three-equal', 'three-passive', 'four-passive', 'polite-passive']; L = [0, 1, 2, 4]
n = collections.Counter((r['round'], r['setting'], r['busy']) for r in R)
if n != collections.Counter((r, s, k) for r in (0, 1) for s in S for k in L): sys.exit('not two full rounds')
G = collections.defaultdict(list); [G[r['setting'], r['busy']].append(r) for r in R]
mean = lambda x: sum(x) / len(x); keep = lambda r: r['work'] / r['alone'] if r['alone'] else 1.0
LIVE = [json.loads(l) for l in open('../runs-combined.jsonl')]; live = {k: mean([r['write'] for r in LIVE if r['setting'] == 'live' and r['busy'] == k]) for k in L}; liveread = {k: mean([r['read'] for r in LIVE if r['setting'] == 'live' and r['busy'] == k]) for k in L}
print(f"{'setting':15} busy  write (each round)   read  others keep  p99 ms  a 300-in 100-out answer")
print(*[f"{'live (main test)':15} {k:3}  {live[k]:5.2f}{'':15} {liveread[k]:5.1f}{'':25}{300 / liveread[k] + 100 / live[k]:6.0f} s" for k in L], sep='\n')
for s in S:
    for k in L:
        g = G[s, k]; w, rd = mean([r['write'] for r in g]), mean([r['read'] for r in g])
        print(f"{s:15} {k:3}  {w:5.2f} ({', '.join(str(r['write']) for r in g)})   {rd:5.1f}  {mean([keep(r) for r in g]):9.0%}  {mean([r['p99'] for r in g]):6.1f}  {300 / rd + 100 / w:6.0f} s")
W = lambda s, k: mean([r['write'] for r in G[s, k]]); ok = {}
for s in S[1:]:
    a, b, c, d = W(s, 2) / live[2], W(s, 0) / W('three-equal', 0), mean([keep(r) for r in G[s, 2]]), W(s, 2) / W('three-equal', 2)
    wins = sum(x['write'] > y['write'] for k in (1, 2, 4) for x in G[s, k] for y in G['three-equal', k] if x['round'] == y['round'])
    t = (a >= 3, b >= .95, c >= .75, d >= 1.2, wins == 6)
    print(f"{s}: {a:.1f}x live with 2 busy {'ok' if t[0] else 'NO'} | idle {b:.0%} of three-equal {'ok' if t[1] else 'NO'} | others keep {c:.0%} {'ok' if t[2] else 'NO'} | {d:.2f}x three-equal with 2 busy {'ok' if t[3] else 'NO'} | faster in {wins} of 6 busy pairs {'ok' if t[4] else 'NO'} -> {'PASSES' if all(t) else 'fails'}")
    if all(t): ok[s] = W(s, 2)
print('winner:', max(ok, key=ok.get) if ok else 'none, three-equal stays')
