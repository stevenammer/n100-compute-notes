"""Applies RULES.md to rows.jsonl. Refuses edited files. A round only counts if it's complete."""
import collections, hashlib, json, os, statistics, sys
os.chdir(os.path.dirname(os.path.abspath(__file__))); path = sys.argv[1]; frozen = {p[1]: p[0] for l in open('FROZEN.sha256') if len(p := l.split()) == 2}
for f in frozen:
    if hashlib.sha256(open(f, 'rb').read()).hexdigest() != frozen[f]: sys.exit(f'{f} changed since it was frozen')
S = ['default', '10000', '1000', '100', 'passive', 'own', 'own-0']; need = collections.Counter({(s, k): 3 if k == 0 else 1 for s in S for k in (0, 1, 2)}); mean = lambda x: sum(x) / len(x); CAP = {'qwen3.5-4b': 300, 'qwen2.5-0.5b': 120}
R = [json.loads(l) for l in open(path)]
def speed(r):
    if 'write' in r: return r['write']
    if r['stopped'] and 'read' in r: return 24 / CAP[r['model']]  # it was writing when it was stopped, so this is faster than the truth
    return None
for model in dict.fromkeys(r['model'] for r in R):
    by = collections.defaultdict(list); [by[r['round']].append(r) for r in R if r['model'] == model]
    full = [q for q in sorted(by) if collections.Counter((r['setting'], r['busy']) for r in by[q]) == need and all(speed(r) for r in by[q])]; bad = [r for q in by for r in by[q] if not speed(r)]
    print(f"\n== {model}: {len(full)} full rounds" + (f', {len(bad)} runs with no speed' if bad else '') + f", {sum(r['stopped'] for q in full for r in by[q])} stopped at the limit")
    if not full: continue
    W = lambda q, s, k: mean([speed(r) for r in by[q] if r['setting'] == s and r['busy'] == k]); A = lambda s, k: mean([W(q, s, k) for q in full]); cost = lambda s, k: mean([r['cpu_user'] + r['cpu_system'] for q in full for r in by[q] if r['setting'] == s and r['busy'] == k]); keep = lambda s, k: mean([r['others_kept'] for q in full for r in by[q] if r['setting'] == s and r['busy'] == k])
    print(f"{'':8} writing alone / 1 busy / 2 busy   (1 busy, each round)            processor seconds   others keep")
    for s in S: print(f"{s:8} {A(s, 0):6.2f} {A(s, 1):6.2f} {A(s, 2):6.2f}   ({', '.join(format(W(q, s, 1), '.2f') for q in full)})   {cost(s, 0):5.1f} {cost(s, 1):6.1f} {cost(s, 2):6.1f}   {keep(s, 1):.0%} {keep(s, 2):.0%}")
    if len(full) < 5: print('fewer than five full rounds, so it decides nothing'); continue
    lost = A('default', 0) - A('passive', 0); print(f"Question 1: passive loses {lost / A('default', 0):.1%} alone"); won = []
    if lost / A('default', 0) < .02: print('   less than 2 percent to win back')
    else:
        for s in S[1:4]:
            one = all(A(s, k) >= .9 * A('passive', k) for k in (1, 2)); two = sum(W(q, s, 0) > W(q, 'passive', 0) for q in full); back = (A(s, 0) - A('passive', 0)) / lost; ok = one and two >= 4 and back >= .5; won += [s] * ok
            print(f"   {s}: {A(s, 1) / A('passive', 1):.0%} and {A(s, 2) / A('passive', 2):.0%} of passive with 1 and 2 busy; beats passive alone in {two} of 5; wins back {back:.0%} -> {'WINS' if ok else 'no'}")
        if not won: print('   no middle setting wins')
    kept = [W(q, 'own', 1) / W(q, 'own', 0) for q in full]; ratio = [W(q, 'own-0', 1) / W(q, 'own', 1) for q in full]; m = statistics.median(ratio)
    print(f"Question 2: without OpenMP it keeps {', '.join(format(x, '.0%') for x in kept)} of its speed with 1 busy -> {'no collapse' if min(kept) >= .4 else 'IT COLLAPSES'}. (default keeps {', '.join(format(W(q, 'default', 1) / W(q, 'default', 0), '.0%') for q in full)})")
    print(f"   --poll 0 / own: middle {m:.2f} ({', '.join(format(x, '.2f') for x in ratio)}) -> {'matters' if m >= 1.2 and sum(x > 1 for x in ratio) >= 4 else 'does not matter by the rule'}")
