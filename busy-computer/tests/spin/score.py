"""Applies RULES.md. Only full rounds count, and it refuses edited files."""
import collections, hashlib, json, os, sys
os.chdir(os.path.dirname(os.path.abspath(__file__))); frozen = {p[1]: p[0] for l in open('FROZEN.sha256') if len(p := l.split()) == 2}
for f in frozen:
    if hashlib.sha256(open(f, 'rb').read()).hexdigest() != frozen[f]: sys.exit(f'{f} changed since it was frozen')
S = ['default', '10000', '1000', '100', 'passive']; need = collections.Counter({(s, k): 3 if k == 0 else 1 for s in S for k in (0, 1, 2)}); R = [json.loads(l) for l in open(sys.argv[1] if len(sys.argv) > 1 else 'runs.jsonl')]
by = collections.defaultdict(list); [by[r['round']].append(r) for r in R]; full = [q for q in sorted(by) if collections.Counter((r['setting'], r['busy']) for r in by[q]) == need][:5]
mean = lambda x: sum(x) / len(x); W = lambda q, s, k: mean([r['write'] for r in by[q] if r['setting'] == s and r['busy'] == k]); A = lambda s, k: mean([W(q, s, k) for q in full]) if full else 0
print(f'{len(full)} full rounds'); [print(f"{s:8}" + ''.join(f"  {k} busy {A(s, k):5.2f} ({', '.join(format(W(q, s, k), '.2f') for q in full)})" for k in (0, 1, 2))) for s in S]
keep = lambda s, k: mean([r['work'] / r['alone'] for q in full for r in by[q] if r['setting'] == s and r['busy'] == k]); print('others keep:', '; '.join(f'{s} {keep(s, 1):.0%} and {keep(s, 2):.0%}' for s in S)) if full else None
if len(full) < 5: sys.exit('fewer than five full rounds, so it picks nothing')
lost = A('default', 0) - A('passive', 0); print(f"passive loses {lost / A('default', 0):.1%} alone")
if lost / A('default', 0) < .02: sys.exit('Less than 2 percent to win back: no need on this laptop')
won = []
for s in S[1:4]:
    one = all(A(s, k) >= .9 * A('passive', k) for k in (1, 2)); two = sum(W(q, s, 0) > W(q, 'passive', 0) for q in full); back = (A(s, 0) - A('passive', 0)) / lost
    print(f"{s}: {A(s, 1) / A('passive', 1):.0%} and {A(s, 2) / A('passive', 2):.0%} of passive with 1 and 2 busy; beats passive alone in {two} of 5 rounds; wins back {back:.0%}"); won += [s] if one and two >= 4 and back >= .5 else []
best = max((A(s, 0) for s in won), default=0); print('Pick:', min((s for s in won if A(s, 0) >= .99 * best), key=int) if won else 'no middle setting wins')
