#!/usr/bin/env python3
"""See DESIGN.md. `run.py model` asks the model everything, `run.py code` writes and checks the code, `run.py arms` builds the answers."""
import ast, json, os, re, subprocess, sys, time, urllib.request

URL = os.environ.get("MODEL_URL", "http://127.0.0.1:8082/v1/chat/completions")
OUT = os.environ.get("OUT", "out"); os.makedirs(OUT, exist_ok=True)
CHORES = [json.loads(l) for l in open("data-maker/chores.jsonl")]
SEEN, SHOWN = 20, 10


def ask(prompt, schema=None, tokens=60):
    while os.path.exists("PAUSE"): time.sleep(5)
    body = {"messages": [{"role": "user", "content": prompt}], "temperature": 0, "max_tokens": tokens, "chat_template_kwargs": {"enable_thinking": False}}
    if schema: body["response_format"] = {"type": "json_schema", "json_schema": {"name": "a", "schema": schema}}
    started = time.monotonic()
    req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    for attempt in range(6):
        try:
            text = json.load(urllib.request.urlopen(req, timeout=900))["choices"][0]["message"]["content"]; break
        except OSError:
            if attempt == 5: raise
            time.sleep(20)
    return text, time.monotonic() - started


def norm(a): return re.sub(r"\s+", " ", str(a)).strip().casefold()


def same(a, b):
    if norm(a) == norm(b): return True
    try: return float(a) == float(b)
    except (ValueError, TypeError): return False


def rows(path):
    return [json.loads(l) for l in open(path)] if os.path.exists(path) else []


def model():
    path = f"{OUT}/model.jsonl"; done = {(r["chore"], r["item"]) for r in rows(path)}
    with open(path, "a") as f:
        for part in (range(0, SEEN), range(SEEN, 80)):  # the seen days first, so code can be written early
            for c in CHORES:
                kind = {"type": "string", "enum": c["labels"]} if c.get("labels") else {"type": "string"}
                schema = {"type": "object", "properties": {"answer": kind}, "required": ["answer"]}
                for i in part:
                    it = c["items"][i]
                    if (c["id"], it["id"]) in done: continue
                    text, s = ask(f"{c['instruction']}\n\nText:\n{it['text']}\n\nReply with JSON: {{\"answer\": \"...\"}}", schema)
                    try: a = json.loads(text)["answer"]
                    except (ValueError, KeyError): a = ""
                    f.write(json.dumps({"chore": c["id"], "item": it["id"], "answer": a, "seconds": round(s, 3)}) + "\n"); f.flush()


RUNNER = r'''
import json, sys, resource
resource.setrlimit(resource.RLIMIT_AS, (512<<20, 512<<20)); resource.setrlimit(resource.RLIMIT_CPU, (20, 20))
d = json.load(sys.stdin); g = {"__name__": "chore"}; out = []
real, sys.stdout = sys.stdout, sys.stderr
exec(compile(d["code"], "chore", "exec"), g)
for t in d["texts"]:
    try: a = g["solve"](t)
    except Exception as e: a = None
    out.append(None if a is None or str(a).strip() == "" else str(a))
json.dump(out, real)
'''


def run_code(code, texts):
    """In a sandbox: no network, no home folder, read-only system, limited time and memory."""
    cmd = ["timeout", "30", "bwrap", "--ro-bind", "/usr", "/usr", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64", "--symlink", "usr/bin", "/bin",
           "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--unshare-all", "--die-with-parent", "--clearenv", "/usr/bin/python3", "-I", "-c", RUNNER]
    started = time.monotonic()
    r = subprocess.run(cmd, input=json.dumps({"code": code, "texts": texts}), capture_output=True, text=True)
    if r.returncode: return None, (r.stderr.strip().splitlines() or ["stopped"])[-1][:200], 0
    return json.loads(r.stdout), "", (time.monotonic() - started) / len(texts)


def get_code(text):
    m = re.search(r"```(?:python)?\s*\n(.*?)(?:```|$)", text, re.S); code = (m[1] if m else text).strip()
    try: tree = ast.parse(code)
    except SyntaxError as e: return None, f"syntax error: {e.msg} on line {e.lineno}"
    return (code, "") if any(isinstance(n, ast.FunctionDef) and n.name == "solve" for n in tree.body) else (None, "no solve function")


def code():
    got = {(r["chore"], r["item"]): r["answer"] for r in rows(f"{OUT}/model.jsonl")}
    path = f"{OUT}/code.jsonl"; done = {r["chore"] for r in rows(path)}
    with open(path, "a") as f:
        for c in CHORES:
            if c["id"] in done: continue
            seen = [(it["text"], got[c["id"], it["id"]]) for it in c["items"][:SEEN]]
            shown, held = seen[:SHOWN], seen[SHOWN:]
            base = (f"Write a Python function solve(text) that does this chore:\n{c['instruction']}\n\nExamples:\n" +
                    "\n".join(f"solve({t!r}) == {str(a)!r}" for t, a in shown) +
                    "\n\nRules: standard library only. Return a string. Return None whenever the text is not clearly in a form you handle; None is always better than a guess. "
                    "Do not list the examples in the code. Reply with only one short Python code block.")
            tries, note, accepted, total = [], "", False, 0
            for _ in range(3):
                text, s = ask(base + note, tokens=900); total += s
                src, err = get_code(text); agree = answered = 0
                if src:
                    out, err, _ = run_code(src, [t for t, _ in seen])
                    if out:
                        answered = sum(o is not None for o in out[SHOWN:]); agree = sum(o is not None and same(o, a) for o, (_, a) in zip(out[SHOWN:], held))
                        # 9 of the 10 held-back items: right, or honestly left to the model, with at least 7 answered
                        accepted = answered >= 7 and answered - agree <= 1
                        bad = [(t, a, o) for o, (t, a) in zip(out[:SHOWN], shown) if o is None or not same(o, a)]
                        err = "\n".join(f"solve({t!r}) gave {o!r}, expected {str(a)!r}" for t, a, o in bad[:4])
                tries.append({"code": src, "raw": None if src else text[:1500], "problem": err, "answered": answered, "agree": agree})
                if accepted: break
                note = f"\n\nYour last try:\n```python\n{(src or '')[:2500]}\n```\nProblems:\n{err or 'It left too many texts unanswered or was wrong on new ones. Make the rules more general.'}\nWrite it again."
            f.write(json.dumps({"chore": c["id"], "accepted": accepted, "code": tries[-1]["code"], "seconds": round(total, 1), "tries": tries}) + "\n"); f.flush()
            print(c["id"], accepted, len(tries), tries[-1]["answered"], tries[-1]["agree"], round(total), flush=True)


def words(t): return {w for w in re.findall(r"[^\W\d_]{2,}", t.casefold())}
def shapes(t): return {re.sub(r"\d+", "9", w.strip(".,;:!?()")) for w in t.split() if any(ch.isdigit() for ch in w)}


def familiar(seen):
    """True only if a text's number shapes were all seen and it has no more new words than the seen texts had among themselves."""
    vocab, known = [words(t) for t in seen], set().union(*map(shapes, seen))
    def new(w, others): return len(w - set().union(*others)) / max(1, len(w))
    limit = max(new(v, vocab[:i] + vocab[i + 1:]) for i, v in enumerate(vocab))
    return lambda t: shapes(t) <= known and new(words(t), vocab) <= limit


def arms():
    got = {(r["chore"], r["item"]): r for r in rows(f"{OUT}/model.jsonl")}; made = {r["chore"]: r for r in rows(f"{OUT}/code.jsonl")}
    files = {k: open(f"{OUT}/answers_{k}.jsonl", "w") for k in ("A", "B", "C")}
    def put(k, c, it, a, by, s): files[k].write(json.dumps({"chore": c, "item": it, "answer": str(a), "by": by, "seconds": round(s, 4)}) + "\n")
    for c in CHORES:
        m = made[c["id"]]; texts = [i["text"] for i in c["items"]]; ok = familiar(texts[:SEEN])
        out, _, each = run_code(m["code"], texts) if m["accepted"] else ([None] * len(texts), "", 0)
        out = out or [None] * len(texts)
        for k, guard in (("B", True), ("C", False)):
            live, used = m["accepted"], 0
            for n, it in enumerate(c["items"]):
                r = got[c["id"], it["id"]]
                if n >= SEEN and live and out[n] is not None and (not guard or ok(it["text"])):
                    used += 1; extra = 0
                    if used % 10 == 0:
                        extra = r["seconds"]
                        if not same(out[n], r["answer"]): live = False
                    put(k, c["id"], it["id"], out[n], "code", each + extra)
                else: put(k, c["id"], it["id"], r["answer"], "model", r["seconds"])
        for it in c["items"]: r = got[c["id"], it["id"]]; put("A", c["id"], it["id"], r["answer"], "model", r["seconds"])


if __name__ == "__main__": {"model": model, "code": code, "arms": arms}[sys.argv[1]]()
