#!/usr/bin/env python3
"""See REGISTERED-2.md. Run from the experiment folder: follow2.py labels | write | answers"""
import json, os, sys, time, urllib.error, urllib.request
sys.path.insert(0, os.getcwd())
import run

HERE = "follow-on/gemini-both"; MODEL = "gemini-2.5-flash"
run.OUT = HERE


def ask(prompt, schema=None, tokens=60):
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0, "maxOutputTokens": 8192}}
    req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent", json.dumps(body).encode(),
                                 {"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    for attempt in range(8):
        started = time.monotonic()
        try: d = json.load(urllib.request.urlopen(req, timeout=180)); break
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 503) or attempt == 7: raise SystemExit(f"stopped: HTTP {e.code}")
            time.sleep(15)
    s = time.monotonic() - started
    text = "".join(p.get("text", "") for p in d["candidates"][0].get("content", {}).get("parts", []))
    with open(f"{HERE}/calls.jsonl", "a") as f: f.write(json.dumps({"seconds": round(s, 2), "retries": attempt, "usage": d.get("usageMetadata", {}), "finish": d["candidates"][0].get("finishReason")}) + "\n")
    return text, s


def labels():
    """One call per chore: the same instruction, all 20 seen texts, 20 answers back. The later 60 items are never sent."""
    with open(f"{HERE}/model.jsonl", "w") as f:
        for c in run.CHORES:
            seen = c["items"][:run.SEEN]; allowed = f" Each answer must be one of: {', '.join(c['labels'])}." if c.get("labels") else ""
            text, s = ask(f"{c['instruction']}{allowed}\n\nDo this for each of the {len(seen)} texts below, one at a time.\n\n" + "\n\n".join(f"Text {n}:\n{it['text']}" for n, it in enumerate(seen, 1)) +
                          "\n\nReply with only a JSON list of the answers as strings, in order.")
            got = json.loads(text[text.index("["):text.rindex("]") + 1])
            if len(got) != len(seen): raise SystemExit(f"stopped: {len(got)} answers for {len(seen)} texts on {c['id']}")
            for it, a in zip(seen, got): f.write(json.dumps({"chore": c["id"], "item": it["id"], "answer": str(a), "seconds": round(s / len(seen), 3)}) + "\n")


def answers():
    made = {r["chore"]: r for r in run.rows(f"{HERE}/code.jsonl")}; cost = []
    for name, guard in (("D_guard", True), ("D_noguard", False)):
        with open(f"{HERE}/answers_{name}.jsonl", "w") as f:
            for c in run.CHORES:
                texts = [i["text"] for i in c["items"]]; ok = run.familiar(texts[:run.SEEN]); m = made[c["id"]]
                out, _, each = run.run_code(m["code"], texts) if m["accepted"] else ([None] * len(texts), "", 0)
                out = out or [None] * len(texts); cost.append(each)
                for n, it in enumerate(c["items"]):
                    if n < run.SEEN: continue
                    by = "code" if out[n] is not None and (not guard or ok(it["text"])) else "none"
                    f.write(json.dumps({"chore": c["id"], "item": it["id"], "answer": str(out[n]) if by == "code" else "", "by": by, "seconds": round(each, 5)}) + "\n")
    print("milliseconds per item, by chore:", [round(1000 * x, 2) for x in cost[:len(run.CHORES)]])


if sys.argv[1] == "labels": labels()
elif sys.argv[1] == "write": run.ask = ask; run.code()
else: answers()
