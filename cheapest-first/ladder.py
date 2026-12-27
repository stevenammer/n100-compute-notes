"""ladder.py: from the graded table, what happens if work goes to the cheapest worker first and moves up only when the check fails? Asks no model anything."""
import itertools, json
from pathlib import Path
H = Path(__file__).parent; T = json.loads((H / "table.json").read_text()); rows, tasks = T["rows"], T["tasks"]
use = {}
for l in (H / "out/results.jsonl").read_text().splitlines():
    r = json.loads(l)
    if r.get("tokens_out") is not None or r.get("seconds"): use[(r["worker"], r["task"])] = r
one = {w[:-9]: v for w, v in rows.items() if w.endswith(", one try") and len(v) == 6}
def walk(order):
    solved, calls, tok, sec = [], {w: 0 for w in order}, {w: 0 for w in order}, 0
    for t in tasks:
        for w in order:
            u = use.get((w, t), {}); calls[w] += 1; tok[w] += (u.get("tokens_out") or 0); sec += u.get("seconds") or 0
            if one[w][t] == "PASS": solved.append(tasks[t]); break
    return solved, calls, tok, round(sec)
print("| Order | Solved of 6 | Calls | Words written (tokens) | Total time |\n|---|---|---|---|---|")
for order in (["claude-code-opus"], ["claude-code-sonnet"], ["claude-code-haiku"], ["gemini-2.5-flash"], ["gemini-2.5-flash", "claude-code-haiku"], ["claude-code-haiku", "claude-code-sonnet", "claude-code-opus"], ["gemini-2.5-flash", "claude-code-haiku", "claude-code-opus"]):
    s, c, k, sec = walk(order); print(f"| {' then '.join(order)} | {len(s)} ({', '.join(s)}) | {', '.join(f'{n} {w}' for w, n in c.items())} | {', '.join(f'{v:,} {w}' for w, v in k.items())} | {sec} s |")
every = {t for w in rows if not w.startswith('(') for t, v in rows[w].items() if v == "PASS"}
print("\nSolved by nobody, at any price:", ", ".join(tasks[t] for t in tasks if t not in every))
