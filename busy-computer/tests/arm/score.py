"""Applies RULES.md to rows.jsonl. Refuses edited files."""
import collections, hashlib, json, os, statistics, sys
os.chdir(os.path.dirname(os.path.abspath(__file__))); frozen = {p[1]: p[0] for l in open('FROZEN.sha256') if len(p := l.split()) == 2}
for f in frozen:
    if hashlib.sha256(open(f, 'rb').read()).hexdigest() != frozen[f]: sys.exit(f'{f} changed since it was frozen')
S = ['default', '1000', 'passive']; R = [json.loads(l) for l in open(sys.argv[1] if len(sys.argv) > 1 else 'rows.jsonl')]; mean = lambda x: sum(x) / len(x)
if collections.Counter((r['round'], r['setting'], r['busy']) for r in R) != collections.Counter({(q, s, k): 3 if k == 0 else 1 for q in range(5) for s in S for k in (0, 1)}): sys.exit('not five full rounds, so it decides nothing')
def speed(r):
    if 'write' in r: return r['write']
    if r['stopped'] and 'read' in r: return 24 / 180
    sys.exit(f'a run with no speed: {r}')
W = lambda q, s, k: mean([speed(r) for r in R if (r['round'], r['setting'], r['busy']) == (q, s, k)]); A = lambda s, k: mean([W(q, s, k) for q in range(5)]); M = lambda key, s, k: mean([r[key] for r in R if r['setting'] == s and r['busy'] == k])
for s in S: print(f"{s:8} alone {A(s, 0):5.2f} ({', '.join(format(W(q, s, 0), '.2f') for q in range(5))})   1 busy {A(s, 1):5.2f} ({', '.join(format(W(q, s, 1), '.2f') for q in range(5))})   processor seconds {M('cpu_user', s, 0) + M('cpu_system', s, 0):.0f} and {M('cpu_user', s, 1) + M('cpu_system', s, 1):.0f}   the busy program keeps {M('others_kept', s, 1):.0%}")
x = [W(q, 'passive', 1) / W(q, 'default', 1) for q in range(5)]; m = statistics.median(x); print(f"1. passive / default with 1 busy: middle {m:.1f} ({', '.join(format(v, '.1f') for v in x)}) -> {'IT MATTERS' if m >= 1.2 and min(x) > 1 else 'no by the rule'}")
lost = A('default', 0) - A('passive', 0); print(f"2. passive loses {lost / A('default', 0):.1%} alone", end='')
if lost / A('default', 0) < .02: print(': nothing to win back')
else:
    one, two, back = A('1000', 1) / A('passive', 1), sum(W(q, '1000', 0) > W(q, 'passive', 0) for q in range(5)), (A('1000', 0) - A('passive', 0)) / lost
    print(f"; 1000 writes at {one:.0%} of passive with 1 busy, beats it alone in {two} of 5, wins back {back:.0%} -> {'1000 WINS' if one >= .9 and two >= 4 and back >= .5 else 'no'}")
