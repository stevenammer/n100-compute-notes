"""python3 score.py [ROWS]     Written with RULES.md, before the first run."""
import collections, json, statistics as st, sys
R = [json.loads(l) for l in open(sys.argv[1] if len(sys.argv) > 1 else 'runs.jsonl')]; SET = ('default', 'active', 'passive'); n = collections.Counter(r['round'] for r in R)
R = [r for r in R if n[r['round']] == 9]; at = {(r['round'], r['setting'], r['busy']): r for r in R}; rounds = sorted({r['round'] for r in R})
mean = lambda s, k, key='write': st.mean(at[r, s, k][key] for r in rounds)
print(len(rounds), 'full rounds'); print(f"{'setting':<9}{'busy':>5}  write (each round)")
for s in SET:
    for k in (0, 1, 2):
        kept = st.mean(at[r, s, k]['work'] / at[r, s, k]['alone'] for r in rounds) if k else 1
        print(f"{s:<9}{k:>5}  {mean(s, k):5.2f} ({', '.join(f'{at[r, s, k]['write']:.2f}' for r in rounds)})   read {mean(s, k, 'read'):5.1f}   others keep {kept:.0%}")
wins = sum(at[r, 'active', k]['write'] > at[r, 'default', k]['write'] for r in rounds for k in (1, 2)); x = mean('active', 1) / mean('default', 1)
print(f"active / default with 1 busy: {x:.1f}x, faster in {wins} of {2 * len(rounds)} busy pairs; active / passive with 1 busy: {mean('active', 1) / mean('passive', 1):.0%}")
print("ANSWER:", "not enough rounds" if len(rounds) < 3 else "falling asleep late is what hurts" if wins == 2 * len(rounds) and x >= 2 else "it's the waiting itself" if x < 1.2 else "partly")
