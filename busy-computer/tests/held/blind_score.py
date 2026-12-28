#!/usr/bin/env python3
"""Scorer written from tests/held/RULES.md alone, before score.py was opened or run. Choices for unclear sentences are marked CHOICE."""
import json, sys, statistics
mid = statistics.median
R = [json.loads(l) for l in open(sys.argv[1])]
HELD = ('held', 'held by OpenMP', 'held and passive')

def good(r):
    if r.get('failed'): return 'failed to run'
    for x in r['rows']:
        if x['tokens_per_second'] is None: return 'no speed'
        if r['way'] in HELD:  # CHOICE: "a held run" = the whole way-round; all three held ways; no seat record = not shown to be held
            may = x.get('may_use')
            if not may or len(may) != x.get('working_threads') or any(not m.isdigit() for m in may) or len(set(may)) != len(may): return f"not held at {x['busy']} busy ({may})"

for model in sorted({r['model'] for r in R}):
    M = [r for r in R if r['model'] == model]; full = M[0]['processors']
    S = {}
    for r in M:
        why = good(r)
        if why: print(f"dropped: round {r['round']} {r['way']}: {why}"); continue
        S.setdefault(r['way'], {})[r['round']] = {x['busy']: x for x in r['rows']}
    loads = sorted({n for w in S.values() for r in w.values() for n in r})
    five = lambda w: len(S.get(w, {})) >= 5
    speed = lambda w, r, n: S[w][r][n]['tokens_per_second']
    ratios = lambda a, b, n, m=None: [speed(a, r, n) / speed(b, r, n if m is None else m) for r in sorted(set(S[a]) & set(S[b]))]
    print(f"\n## {model}, {M[0]['chip']}, {full} processors")
    print('Middle tokens a second by busy programs', loads)
    for w in S: print(f'  {w:17} ' + '  '.join(f"{mid(speed(w, r, n) for r in S[w]):6.2f}" for n in loads), f' ({len(S[w])} good rounds)')
    crawls = {}
    print('\nQ1. Crawls? (CHOICE: middle of same-round ratios to the same way with nothing else running)')
    for w in S:
        if not five(w): print(f"  {w}: can't tell"); continue
        one, all_ = mid(ratios(w, w, 1, 0)), mid(ratios(w, w, full, 0))
        crawls[w] = [n for n, yes in ((1, one < .35), (full, all_ < .2)) if yes]
        print(f"  {w}: keeps {one:.1%} with 1 busy, {all_:.1%} with {full} busy -> " + (f'crawls at {crawls[w]}' if crawls[w] else 'no'))
    fixes, free = {}, {}
    for w in ('held', 'held by OpenMP'):
        print(f'\n{w}:')
        if not (five(w) and five('default')): print("  Q2, Q3, Q4: can't tell"); continue
        at = crawls['default']; fixes[w] = []
        for n in at:
            q = ratios(w, 'default', n); loose = mid(q) >= 2 and min(q) > 1; strict = min(q) >= 2
            if loose: fixes[w].append(n)
            print(f"  Q2 at {n} busy: {'fixes' if loose else 'does not fix'} (middle {mid(q):.2f}, rounds {', '.join(f'{v:.2f}' for v in q)}); if 'agree' means every round is 2 or more: {'fixes' if strict else 'does not'}")
        if not at: print('  Q2: nothing to fix, default does not crawl')
        q = ratios(w, 'default', 0); free[w] = mid(q) >= .97
        print(f"  Q3 free: {'yes' if free[w] else 'no'} (middle {mid(q):.3f}, rounds {', '.join(f'{v:.2f}' for v in q)})")
        if not five('passive'): print("  Q4: can't tell"); continue
        near = {n: mid(ratios(w, 'passive', n)) for n in (1, full)}
        ok = free[w] and at and fixes[w] == at and all(v >= .9 for v in near.values())
        only1 = not ok and free[w] and at and fixes[w] == at and near[1] >= .9
        print(f"  Q4 beats the setting: {'nothing to fix, so not shown' if not at else 'yes' if ok else 'only with 1 busy' if only1 else 'no'} (of passive's speed: {', '.join(f'{v:.0%} at {n} busy' for n, v in near.items())})")
    print('\nQ5. Threads taking turns? (CHOICE: middle over rounds of the share of looks, 1 busy)')
    for w in S:
        v = [S[w][r][1].get('shared_a_processor') for r in S[w]]
        if None not in v: print(f"  {w}: shared in {mid(v):.1%} of looks (rounds {', '.join(f'{x:.0%}' for x in v)})")
    if 'default' in crawls and 1 in crawls['default']:
        d = mid(S['default'][r][1]['shared_a_processor'] for r in S['default'])
        for w in ('held', 'held by OpenMP'):
            if five(w): h = mid(S[w][r][1]['shared_a_processor'] for r in S[w]); print(f"  against {w}: {'explains it' if d > .5 and h < .05 else 'wrong or incomplete'} (default {d:.1%}, {w} {h:.1%})")
    else: print('  default does not crawl with 1 busy (or cannot tell): nothing to explain')
    print('\nQ6. Share the busy programs kept (middle), by load', [n for n in loads if n])
    for w in S:
        print(f'  {w:17} ' + '  '.join(f"{mid(S[w][r][n]['others_kept'] for r in S[w]):.3f}" for n in loads if n))
