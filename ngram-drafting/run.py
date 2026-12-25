import json, os, subprocess, time, urllib.request, random, statistics as st, hashlib
B = os.path.expanduser("~/.cache/local-voice-study-20261205/llama-b13006")
M = os.path.expanduser("~/models/SmolLM3-3B-Q4_K_M.gguf")
rng = random.Random(5)
def records(k):
    return json.dumps([{"id": 1000+i, "city": rng.choice(["Orlando","Tampa","Ocala","Miami"]), "nights": rng.randint(2,7), "status": "pending"} for i in range(k)])
prompts = [("repetitive", "Return this JSON array unchanged except set every status to \"done\". Output only JSON.\n" + records(10)) for _ in range(4)]
prompts += [("novel", q) for q in ("Explain why the sky is blue to a child.", "Write a short story about a lighthouse keeper.", "Give advice for planning a small garden.", "Describe how a bicycle stays upright.")]
CFG = {"none": [], "ngram-simple": ["--spec-type", "ngram-simple"], "ngram-mod": ["--spec-type", "ngram-mod", "--spec-ngram-mod-n-match", "12", "--spec-ngram-mod-n-min", "4", "--spec-ngram-mod-n-max", "32"]}
def post(u, body): return json.load(urllib.request.urlopen(urllib.request.Request(u, json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=900))
rows = []
for rnd, order in enumerate((list(CFG), list(CFG)[::-1])):
    for name in order:
        time.sleep(30)
        srv = subprocess.Popen([B+"/llama-server", "-m", M, "-t", "4", "-c", "4096", "-ngl", "0", "-np", "1", "--port", "18765", "--host", "127.0.0.1", "--jinja"] + CFG[name],
                               env=dict(os.environ, LD_LIBRARY_PATH=B), stdout=open(f"srv_{name}_{rnd}.log", "w"), stderr=subprocess.STDOUT)
        try:
            for _ in range(180):
                try: urllib.request.urlopen("http://127.0.0.1:18765/health", timeout=2); break
                except Exception: time.sleep(1)
            for i, (kind, p) in enumerate(prompts):
                t = time.perf_counter()
                r = post("http://127.0.0.1:18765/v1/chat/completions", {"messages": [{"role": "system", "content": "/no_think"}, {"role": "user", "content": p}], "temperature": 0, "seed": 1, "max_tokens": 400 if kind == "repetitive" else 150, "cache_prompt": False})
                wall = time.perf_counter() - t; tm = r.get("timings", {})
                out = r["choices"][0]["message"]["content"]
                rows.append({"cfg": name, "round": rnd, "i": i, "kind": kind, "wall": wall, "n": tm.get("predicted_n"), "draft_n": tm.get("draft_n"), "acc": tm.get("draft_n_accepted"), "sha": hashlib.sha256(out.encode()).hexdigest()[:12], "out": out})
                print(name, rnd, i, kind, round(wall, 1), tm.get("predicted_n"), tm.get("draft_n"), tm.get("draft_n_accepted"), flush=True)
            hwm = [l.split()[1] for l in open(f"/proc/{srv.pid}/status") if l.startswith("VmHWM")][0]
            print("PEAK", name, rnd, hwm, flush=True)
        finally:
            srv.terminate(); srv.wait(30)
        json.dump(rows, open("rows.json", "w"))
base = {(r["round"], r["i"]): r for r in rows if r["cfg"] == "none"}
for name in CFG:
    for kind in ("repetitive", "novel"):
        x = [r for r in rows if r["cfg"] == name and r["kind"] == kind]
        print(name, kind, "wall_total", round(sum(r["wall"] for r in x), 1), "same_output", sum(r["sha"] == base[(r["round"], r["i"])]["sha"] for r in x), "/", len(x))
