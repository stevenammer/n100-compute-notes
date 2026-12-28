#!/usr/bin/env python3
"""The parts REGISTERED.md said had to wait for the laptop model's answers: overall accuracy and the every-tenth-answer check.
Uses run.py's own arms(). The laptop model answers whatever the code hands back. Run from the experiment folder."""
import json, os, shutil, sys, collections
sys.path.insert(0, os.getcwd())
import run
# Without this, a computer that has no bwrap prints a table that looks real: every message goes to the model and the written code gets no credit.
if run.run_code("def solve(text): return text", ["ok"])[0] != ["ok"]: sys.exit("The sandbox isn't working, so no numbers. Install bubblewrap (the command is bwrap), then run this again.")
T = {(r["chore"], r["item"]): r for r in map(json.loads, open("data-maker/truth.jsonl"))}
for name, code in (("main: laptop model writes", "out/code.jsonl"), ("run 1: free model writes, laptop examples", "follow-on/gemini/code.jsonl"), ("run 2: free model writes and gives examples", "follow-on/gemini-both/code.jsonl")):
    d = f"follow-on/overall/{name.split(':')[0].replace(' ', '')}"; os.makedirs(d, exist_ok=True)
    shutil.copy("out/model.jsonl", d); shutil.copy(code, f"{d}/code.jsonl"); run.OUT = d; run.arms()
    print(name); calls = {}
    for arm, what in (("A", "laptop model every time"), ("B", "code + freshness check + every-tenth check"), ("C", "code + every-tenth check, no freshness check")):
        for part in ("same", "changed"):
            R = [r for r in map(json.loads, open(f"{d}/answers_{arm}.jsonl")) if T[r["chore"], r["item"]]["part"] == part]
            ok = [run.same(T[r["chore"], r["item"]]["answer"], r["answer"]) for r in R]; by = collections.Counter(r["by"] for r in R)
            wrong = sum(r["by"] == "code" and not o for r, o in zip(R, ok))
            calls[arm, part] = sum(r["by"] == "model" or r["seconds"] > 1 for r in R)  # code takes milliseconds, so a slow code answer is one the model checked
            print(f"  {arm} {what[:44]:44} {part:8} right {sum(ok)}/{len(R)} {sum(ok)/len(R):.1%} | by code {by['code']} ({by['code']/len(R):.0%}), wrong {wrong} | {sum(r['seconds'] for r in R)/60:.0f} min")
    print(f"  laptop model calls with B: {calls['B', 'same']} of 480 everyday messages, {calls['B', 'changed']} of 240 changed ones")
