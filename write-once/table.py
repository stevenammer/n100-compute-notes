#!/usr/bin/env python3
"""Totals from score.py's own output. Run from the experiment folder."""
import csv, json, sys
D = sys.argv[1] if len(sys.argv) > 1 else "follow-on/gemini"
made = {r["chore"]: r for r in map(json.loads, open(f"{D}/code.jsonl"))}
print("accepted:", sum(r["accepted"] for r in made.values()), "of", len(made))
for k in ("D_guard", "D_noguard"):
    rows = list(csv.DictReader(open(f"{D}/score_{k}.tsv"), delimiter="\t", skipinitialspace=True)) if False else [dict(zip(("chore", "part", "right", "wrong_code", "wrong_model", "unanswered"), l.split()[:6])) for l in open(f"{D}/score_{k}.tsv") if not l.startswith("chore")]
    print(k)
    for part in ("same", "changed"):
        P = [r for r in rows if r["part"] == part]; right, wrong, none = (sum(int(r[c]) for r in P) for c in ("right", "wrong_code", "unanswered")); n = right + wrong + none
        print(f"  {part}: {n} items; code answered {right+wrong} ({(right+wrong)/n:.1%}); wrong {wrong}" + (f" ({wrong/(right+wrong):.2%} of its answers)" if right + wrong else "") + f"; handed back {none}")
        print("     by chore (accepted only):", {r["chore"][:4]: (int(r["right"]), int(r["wrong_code"]), int(r["unanswered"])) for r in P if made[r["chore"]]["accepted"]})
