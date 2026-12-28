#!/usr/bin/env python3
"""Work out the answers from the saved rows, by the rules in RULES.md.   python3 score.py rows-small.jsonl rows-big.jsonl"""
import collections, json, statistics, sys

mid = statistics.median; R = [json.loads(l) for f in sys.argv[1:] or ['rows-small.jsonl', 'rows-big.jsonl'] for l in open(f)]
S, T, failed = collections.defaultdict(dict), collections.defaultdict(list), 0
for r in R:
    way = (r['test'], r['model'], r['tool'], r['one_per_core'], r['passive'])
    if r.get('failed'): failed += 1; continue
    S[way][r['round']] = {x['busy']: x['tokens_per_second'] for x in r['rows']}; T[way].append(r['working_threads'])
print('Processors: ' + '; '.join(sorted({f"{r['model']} on {r['chip']}" for r in R})) + f'. Failed starts: {failed}.')
loads = lambda w: sorted(next(iter(S[w].values())))
def crawls(w):
    """The loads where it crawls, or None if there aren't five good rounds."""
    if len(S.get(w, {})) < 5: return None
    keep = {n: mid(s[n] / s[0] for s in S[w].values()) for n in loads(w)}; full = loads(w)[-1]
    return [n for n, limit in ((1, .35), (full, .2)) if keep[n] < limit]
def threads(w):
    seen = [t for t in T[w] if t]
    return statistics.median_low(seen) if len(seen) >= 5 else None

answers = []
for m in sorted({w[1] for w in S if w[0] == 'spare'}):
    print(f'\n### {m}\n\n| Tokens a second, writing | Threads | Alone | 1 busy | 2 busy | 4 busy | Crawls? |\n|---|---|---|---|---|---|---|')
    for tool in ('llama.cpp', 'ollama', 'koboldcpp'):
        for held, passive in ((False, False), (True, False), (True, True)):
            w = ('spare', m, tool, held, passive)
            if w not in S: continue
            c, middle = crawls(w), {n: mid(s[n] for s in S[w].values()) for n in loads(w)}
            print(f"| {tool}, {'one processor per core' if held else 'free'}{', with the setting' if passive else ''} | {threads(w) or '?'} | " + ' | '.join(f'{middle[n]:.2f}' if n in middle else '' for n in (0, 1, 2, 4)) + ' | ' + ("can't tell" if c is None else 'yes, with ' + ' and '.join(map(str, c)) + ' busy' if c else 'no') + ' |')
    print()
    for tool in ('llama.cpp', 'ollama', 'koboldcpp'):
        free, held = ('spare', m, tool, False, False), ('spare', m, tool, True, False); a, b = crawls(free), crawls(held)
        if a is None or b is None: answer = "can't tell (fewer than five good rounds)"
        elif threads(free) is None or threads(free) != threads(held): answer = f"can't tell (threads: {T[free]} free, {T[held]} held)"
        elif a: answer = "can't tell (it crawls either way)"
        else: answer = 'yes' if b else 'no'
        answers.append(answer); print(f'- {tool}: do the spare processors protect it? **{answer}**')
    old, new = ('spare', m, 'llama.cpp', True, False), ('spare', m, 'llama.cpp', True, True); at = crawls(old)
    if at is None or crawls(new) is None: print("- llama.cpp, one per core: does the setting fix it? can't tell")
    elif not at: print('- llama.cpp, one per core: does the setting fix it? nothing to fix')
    else:
        q = {n: [S[new][r][n] / S[old][r][n] for r in sorted(set(S[new]) & set(S[old]))] for n in at + [0]}
        ok = all(mid(q[n]) >= 2 and min(q[n]) > 1 for n in at)
        print(f"- llama.cpp, one per core: does the setting fix it? {'**yes**' if ok else 'no'} (" + ', '.join(f'{mid(q[n]):.1f} times as fast with {n} busy' for n in at) + f'; {mid(q[0]):.0%} of the speed with nothing else running)')
print(f"\nMy explanation {'holds' if len(answers) == 6 and set(answers) == {'yes'} else 'has a hole in it' if 'no' in answers else 'is not settled'}: {answers.count('yes')} of 6 say yes.")

old, new = (('ollama pairs', 'Qwen2.5 0.5B', 'ollama', False, p) for p in (False, True))
if old in S and new in S:
    both = sorted(set(S[old]) & set(S[new])); print(f'\nThe setting in Ollama, small model, {len(both)} pairs')
    does = False
    for n in (0, 1, 2, 4):
        q = [S[new][r][n] / S[old][r][n] for r in both]; up = sum(x > 1 for x in q); down = sum(x < 1 for x in q)
        does |= n in (1, 4) and max(up, down) >= 16
        print(f'- {n} busy: faster with it in {up}, slower in {down}, middle ratio {mid(q):.2f}')
    print("- Does it do anything? " + ("can't tell (fewer than 20 pairs)" if len(both) < 20 else '**yes**' if does else 'no sign of it'))
