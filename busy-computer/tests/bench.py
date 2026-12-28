import json, multiprocessing as mp, os, random, subprocess, sys, time, urllib.request
H = os.path.expanduser("~"); B = H + "/agents/bin/llama/b13712-vulkan"; PORT = 8099
SET = {"live": (4, 50, 10, 30), "sleepy": (4, 0, 10, 30), "three": (3, 0, 10, 30), "equal": (4, 50, 0, 100), "three-equal": (3, 0, 0, 100), "two-equal": (2, 0, 0, 100), "two-first": (2, 0, 0, 500), "three-first": (3, 0, 0, 500), "four-first": (4, 50, 0, 500), "three-mid": (3, 0, 5, 60)}
PICK = sys.argv[4].split(",") if len(sys.argv) > 4 else ["live", "sleepy", "three", "equal", "three-equal"]
run = lambda *a: subprocess.run(a, capture_output=True, text=True)
def start(name):
    t, poll, nice, weight = SET[name]; run("systemctl", "--user", "stop", "bench-model"); run("systemctl", "--user", "reset-failed", "bench-model")
    r = run("systemd-run", "--user", "--unit=bench-model", "-p", f"Nice={nice}", "-p", f"CPUWeight={weight}", f"--setenv=LD_LIBRARY_PATH={B}", B + "/llama-server", "-dev", "Vulkan0", "--model", H + "/models/Qwen3.5-4B-Q4_K_M.gguf", "--port", str(PORT), "--host", "127.0.0.1",
            "--threads", str(t), "--threads-batch", str(t), "--poll", str(poll), "--batch-size", "512", "--ubatch-size", "256", "--ctx-size", "4096", "--parallel", "1", "-fa", "on", "--cache-ram", "0", "--n-gpu-layers", "0")
    if r.returncode: sys.exit(r.stderr)
    for _ in range(120):
        try:
            if urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=3).status == 200: return
        except Exception: time.sleep(1)
    sys.exit("model didn't start")
WORDS = "invoice garden signal copper bridge lantern market river schedule window harbor ticket planet meadow engine paper silver corner forest basket winter orange button letter castle".split()
def ask(seed):
    r = random.Random(seed); text = " ".join(r.choice(WORDS) + (" " + str(r.randint(10, 999)) if r.random() < .3 else "") for _ in range(60))
    body = {"prompt": f"Note {seed}. {text}\nSummary of the note above:", "n_predict": 10, "ignore_eos": True, "temperature": 0, "cache_prompt": False}
    return json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}/completion", json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=1200))["timings"]
def burn(stop, count):
    n = 0
    while not stop.is_set():
        for _ in range(20000): pass
        n += 1
    count.value = n
def probe(stop, out):
    late = []
    while not stop.is_set(): t = time.perf_counter(); time.sleep(.01); late.append((time.perf_counter() - t - .01) * 1000)
    late.sort(); out["p95"] = round(late[int(len(late) * .95)], 2); out["p99"] = round(late[int(len(late) * .99)], 2)
def zone(kind): return next((int(open(f"/sys/class/thermal/{z}/temp").read()) // 1000 for z in os.listdir("/sys/class/thermal") if z.startswith("thermal_zone") and open(f"/sys/class/thermal/{z}/type").read().strip() == kind), None)
def load(k, work):
    stop, m = mp.Event(), mp.Manager().dict(); counts = [mp.Value("L", 0) for _ in range(k)]
    ps = [mp.Process(target=burn, args=(stop, c)) for c in counts] + [mp.Process(target=probe, args=(stop, m))]
    [p.start() for p in ps]; time.sleep(1.5); t = time.time(); got = work(); took = time.time() - t; stop.set(); [p.join() for p in ps]
    return got, sum(c.value for c in counts) / (took + 1.5), dict(m), took
LOADS = [int(x) for x in sys.argv[2].split(",")] if len(sys.argv) > 2 else [0, 2, 4]
if __name__ == "__main__":
    out = open(sys.argv[3] if len(sys.argv) > 3 else "runs.jsonl", "a"); say = lambda d: (out.write(json.dumps(d) + "\n"), out.flush(), print(d, flush=True))
    for r in range(int(sys.argv[1])):
        names = list(PICK); random.Random(1000 + r + int(time.time())).shuffle(names)
        for name in names:
            start(name); ask(1)
            for k in LOADS:
                quiet = lambda: load(k, lambda: time.sleep(5))[1] if k else 0
                before = quiet(); t, rate, m, took = load(k, lambda: ask(random.randint(10, 10**6))); alone = (before + quiet()) / 2
                say({"round": r, "setting": name, "busy": k, "write": round(t["predicted_per_second"], 2), "read": round(t["prompt_per_second"], 1), "read_n": t["prompt_n"], "seconds": round(took, 1), "work": round(rate, 1), "alone": round(alone, 1), **m, "chip": zone("x86_pkg_temp")})
    run("systemctl", "--user", "stop", "bench-model")
