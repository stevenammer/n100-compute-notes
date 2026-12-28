"""Is there a middle setting between spinning and sleeping, and does a build without OpenMP collapse? See RULES.md. Processor only."""
import glob, hashlib, json, os, random, signal, struct, subprocess, sys, time, urllib.request
TAG, N, OUT, T0 = "b13712", os.cpu_count(), "/kaggle/working/rows.jsonl", time.time()
MODELS = {"qwen3.5-4b": ("https://huggingface.co/unsloth/Qwen3.5-4B-GGUF/resolve/main/Qwen3.5-4B-Q4_K_M.gguf", 300),
          "qwen2.5-0.5b": ("https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf", 120)}
ARMS = {"default": ("omp", {}, []), "10000": ("omp", {"GOMP_SPINCOUNT": "10000"}, []), "1000": ("omp", {"GOMP_SPINCOUNT": "1000"}, []), "100": ("omp", {"GOMP_SPINCOUNT": "100"}, []),
        "passive": ("omp", {"OMP_WAIT_POLICY": "passive"}, []), "own": ("own", {}, []), "own-0": ("own", {}, ["--poll", "0"])}
LOADS, ROUNDS, READ, WRITE = (0, 0, 0, 1, 2), 5, 64, 24
sh = lambda c: subprocess.run(c, shell=True, capture_output=True, text=True).stdout.strip()

subprocess.run(["git", "clone", "-q", "--depth", "1", "--branch", TAG, "https://github.com/ggml-org/llama.cpp", "/tmp/src"], check=True); EXE = {}
for label, flag in (("omp", "ON"), ("own", "OFF")):
    d = f"/tmp/build-{label}"; log = open(f"/kaggle/working/build-{label}.txt", "w")
    subprocess.run(["cmake", "-S", "/tmp/src", "-B", d, "-DCMAKE_BUILD_TYPE=Release", "-DBUILD_SHARED_LIBS=OFF", "-DLLAMA_CURL=OFF", "-DLLAMA_OPENSSL=OFF", f"-DGGML_OPENMP={flag}"], check=True, stdout=log, stderr=log)
    subprocess.run(["cmake", "--build", d, "--target", "llama-bench", "-j", str(N)], check=True, stdout=log, stderr=log); EXE[label] = glob.glob(d + "/**/llama-bench", recursive=True)[0]
clean = lambda: {x: v for x, v in os.environ.items() if not x.startswith(("OMP_", "GOMP_", "KMP_"))}
def spins(arm):
    r = subprocess.run([EXE[ARMS[arm][0]], "--help"], env={**clean(), **ARMS[arm][1], "OMP_DISPLAY_ENV": "verbose"}, capture_output=True, text=True); return [l.strip() for l in r.stderr.splitlines() if "SPINCOUNT" in l or "WAIT_POLICY" in l]
info = {"cpu": sh("lscpu | grep -E '^(Model name|CPU\\(s\\)|Thread|Core|Socket|Hypervisor|L3)'"), "mem": sh("free -m | sed -n 2p"), "kernel": sh("uname -r"), "gcc": sh("gcc --version | head -1"), "libgomp": sh("dpkg -s libgomp1 | grep Version"), "commit": sh("git -C /tmp/src rev-parse HEAD"),
        "links": {k: sh(f"ldd {v} | grep -iE 'omp'") for k, v in EXE.items()}, "library_says": {a: spins(a) for a in ARMS}, "load_at_start": os.getloadavg(), "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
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
    build, extra, args = ARMS[arm]; busy = []
    for i in range(k):
        with open(f"/tmp/spin{i}", "wb") as f: f.write(b"\0" * 8)
        busy.append(subprocess.Popen([sys.executable, "-c", SPIN, f"/tmp/spin{i}"]))
    try:
        time.sleep(1); before = rate(k, 3) if k else 0
        out = open("/tmp/bench.out", "w"); c0, t = counts(k), time.time()
        p = subprocess.Popen([EXE[build], "-m", path, "-t", str(N), "-p", str(READ), "-n", str(WRITE), "-r", "1", "-o", "jsonl", *args], stdout=out, stderr=subprocess.DEVNULL, env={**clean(), **extra})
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
    return {"setting": arm, "busy": k, **d, "seconds": round(took, 2), "stopped": stopped, "code": status, "cpu_user": round(ru.ru_utime, 2), "cpu_system": round(ru.ru_stime, 2), "gave_up_by_choice": ru.ru_nvcsw, "pushed_off": ru.ru_nivcsw,
            "others_kept": round(during / alone, 3) if alone else None, "at": time.strftime("%H:%M:%S", time.gmtime())}

files = {}
for label, (url, cap) in MODELS.items():
    path = f"/tmp/{label}.gguf"; urllib.request.urlretrieve(url, path); h = hashlib.sha256()
    with open(path, "rb") as f:
        while (b := f.read(1 << 24)): h.update(b)
    files[label] = h.hexdigest()
json.dump({**info, "sha256": files}, open("/kaggle/working/machine.json", "w"), indent=1); out = open(OUT, "a")
for r in range(ROUNDS):
    for m, (label, (url, cap)) in enumerate(MODELS.items()):
        cells = [(a, k) for a in ARMS for k in LOADS]; random.Random(7000 + 1000 * m + r).shuffle(cells); cell(f"/tmp/{label}.gguf", "passive", 0, cap)  # one uncounted run so the file is in memory
        for a, k in cells:
            if time.time() - T0 > 10 * 3600: print("out of time", flush=True); sys.exit(0)
            d = {"model": label, "round": r, **cell(f"/tmp/{label}.gguf", a, k, cap)}; out.write(json.dumps(d) + "\n"); out.flush(); print(json.dumps(d), flush=True)
print("finished", round((time.time() - T0) / 60), "minutes", flush=True)
