"""python3 score.py [ROWS]     Written with RULES.md, before the first run."""
import json, statistics as st, sys
R = [json.loads(l) for l in open(sys.argv[1] if len(sys.argv) > 1 else 'rows.jsonl')]; ORDER = ['passive', 'default', 'x5', 'x25', 'x100']
speed = lambda r: r.get('write') or 24 / 180
at = lambda s, k: {r['round']: speed(r) for r in R if r['setting'] == s and r['busy'] == k}
mid = {(s, k): st.median(at(s, k).values()) for s in ORDER for k in (0, 1)}
for s in ORDER: print(f"{s:<8} alone {mid[s, 0]:6.2f}   1 busy {mid[s, 1]:6.2f} ({', '.join(f'{v:.2f}' for v in at(s, 1).values())})   processor seconds {st.median(r['cpu_user'] + r['cpu_system'] for r in R if r['setting'] == s and r['busy'] == 0):.0f} and {st.median(r['cpu_user'] + r['cpu_system'] for r in R if r['setting'] == s and r['busy'] == 1):.0f}   stopped {sum(r['stopped'] for r in R if r['setting'] == s)}")
steps = all(mid[a, 1] > mid[b, 1] for a, b in zip(ORDER, ORDER[1:])); d, x = at('default', 1), at('x25', 1); ratio = {r: x[r] / d[r] for r in x}
print('x25 / default, each round:', ', '.join(f'{v:.2f}' for v in ratio.values()))
print("1.", "IT'S THE TIME" if steps and len(ratio) == 4 and max(ratio.values()) < .5 else "IT'S NOT" if st.median(ratio.values()) >= .8 else 'PARTLY', '| drops at every step:', steps)
print('3. alone, nothing matters:', all(abs(mid[s, 0] / mid['default', 0] - 1) <= .1 for s in ORDER), {s: f"{mid[s, 0] / mid['default', 0]:.0%}" for s in ORDER})
