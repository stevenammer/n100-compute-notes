"""Does a local model on a busy computer write faster if its threads sleep while they wait? See RULES.md. Processor only."""
import glob, hashlib, json, mmap, os, random, re, signal, struct, subprocess, sys, time, urllib.request
TAG, N, OUT = "b13712", os.cpu_count(), "/kaggle/working/rows.jsonl"
MODELS = {"qwen3.5-4b": ("https://huggingface.co/unsloth/Qwen3.5-4B-GGUF/resolve/main/Qwen3.5-4B-Q4_K_M.gguf", 300),
          "qwen2.5-0.5b": ("https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf", 120)}
ARMS = {"A": (N, None, 0), "B": (N, "passive", 0), "C": (N - 1, None, 0), "D": (N - 1, "passive", 0), "E": (N, None, 10), "F": (N, "passive", 10)}
LOADS, ROUNDS, READ, WRITE, T0 = (0, 1, 2, 4), 3, 64, 24, time.time()

name = f"llama-{TAG}-bin-ubuntu-x64.tar.gz"
urllib.request.urlretrieve(f"https://github.com/ggml-org/llama.cpp/releases/download/{TAG}/{name}", "/tmp/" + name)
os.makedirs("/tmp/llama", exist_ok=True); subprocess.run(["tar", "xf", "/tmp/" + name, "-C", "/tmp/llama"], check=True)
exe = glob.glob("/tmp/llama/**/llama-bench", recursive=True)[0]; os.chmod(exe, 0o755); lib = os.path.dirname(exe)
sh = lambda c: subprocess.run(c, shell=True, capture_output=True, text=True).stdout.strip()
info = {"cpu": sh("lscpu | grep -E '^(Model name|CPU\\(s\\)|Thread|Core|Socket|Hypervisor|L3)'"), "mem": sh("free -m | sed -n 2p"), "kernel": sh("uname -r"), "libs": sh(f"LD_LIBRARY_PATH={lib} ldd {exe} {lib}/libggml-cpu*.so | grep -iE 'gomp|iomp|omp' | sort -u"),
        "env": {k: v for k, v in os.environ.items() if k.startswith(("OMP_", "GOMP_", "KMP_"))}, "tag": TAG, "load_at_start": os.getloadavg(), "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
print(json.dumps(info, indent=1), flush=True)

SPIN = "import mmap,struct,sys\nf=open(sys.argv[1],'r+b'); m=mmap.mmap(f.fileno(),8); n=0\nwhile True:\n for _ in range(20000): n+=1\n m[:8]=struct.pack('q',n)\n"
def counts(k):
    out = []
    for i in range(k):
        with open(f"/tmp/spin{i}", "rb") as f: out.append(struct.unpack("q", f.read(8))[0])
    return out
def rate(k, seconds):
    a, t = counts(k), time.time(); time.sleep(seconds); return sum(y - x for x, y in zip(a, counts(k))) / (time.time() - t)

def cell(path, arm, k, cap):
    threads, wait, nice = ARMS[arm]; busy = []
    for i in range(k):
        with open(f"/tmp/spin{i}", "wb") as f: f.write(b"\0" * 8)
        busy.append(subprocess.Popen([sys.executable, "-c", SPIN, f"/tmp/spin{i}"]))
    try:
        time.sleep(2); before = rate(k, 3) if k else 0
        env = {x: v for x, v in os.environ.items() if not x.startswith(("OMP_", "GOMP_", "KMP_"))}; env["LD_LIBRARY_PATH"] = lib
        if wait: env["OMP_WAIT_POLICY"] = wait
        out = open("/tmp/bench.out", "w"); c0, t = counts(k), time.time()
        p = subprocess.Popen((["nice", "-n", str(nice)] if nice else []) + [exe, "-m", path, "-t", str(threads), "-p", str(READ), "-n", str(WRITE), "-r", "1", "-o", "jsonl"], stdout=out, stderr=subprocess.DEVNULL, env=env)
        stopped = False
        while True:
            pid, status, ru = os.wait4(p.pid, os.WNOHANG)
            if pid: break
            if time.time() - t > cap and not stopped: os.kill(p.pid, signal.SIGKILL); stopped = True
            time.sleep(0.05)
        p.returncode = status; took = time.time() - t; during = sum(y - x for x, y in zip(c0, counts(k))) / took if k else 0
        after = rate(k, 3) if k else 0
    finally:
        for b in busy: b.kill(); b.wait()
    d = {}
    for l in open("/tmp/bench.out"):
        try: r = json.loads(l)
        except ValueError: continue
        d["read" if r["n_prompt"] else "write"] = round(r["avg_ts"], 4)
    alone = (before + after) / 2
    return {"arm": arm, "threads": threads, "wait": wait, "nice": nice, "busy": k, **d, "seconds": round(took, 2), "stopped": stopped, "cpu_user": round(ru.ru_utime, 2), "cpu_system": round(ru.ru_stime, 2),
            "gave_up_by_choice": ru.ru_nvcsw, "pushed_off": ru.ru_nivcsw, "others_kept": round(during / alone, 3) if alone else None, "at": time.strftime("%H:%M:%S", time.gmtime())}

out = open(OUT, "a"); files = {}
for label, (url, cap) in MODELS.items():
    path = f"/tmp/{label}.gguf"; urllib.request.urlretrieve(url, path); h = hashlib.sha256()
    with open(path, "rb") as f:
        while (b := f.read(1 << 24)): h.update(b)
    files[label] = h.hexdigest()
json.dump({**info, "sha256": files}, open("/kaggle/working/machine.json", "w"), indent=1)
for r in range(ROUNDS):
    for m, (label, (url, cap)) in enumerate(MODELS.items()):
        cells = [(a, k) for a in ARMS for k in LOADS]; random.Random(1000 * m + r).shuffle(cells); cell(f"/tmp/{label}.gguf", "A", 0, cap)  # one uncounted run so the file is in memory
        for a, k in cells:
            if time.time() - T0 > 8.5 * 3600: print("out of time", flush=True); sys.exit(0)
            d = {"model": label, "round": r, **cell(f"/tmp/{label}.gguf", a, k, cap)}; out.write(json.dumps(d) + "\n"); out.flush(); print(json.dumps(d), flush=True)
print("finished", round((time.time() - T0) / 60), "minutes", flush=True)
