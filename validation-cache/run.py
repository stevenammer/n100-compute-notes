import hashlib, json, os, random, statistics, subprocess, sys, sysconfig, time
LIB = sysconfig.get_path('stdlib')
files = sorted(os.path.join(LIB, f) for f in os.listdir(LIB) if f.endswith('.py') and os.path.getsize(os.path.join(LIB, f)) < 60000)
random.seed(7); files = random.sample(files, 120)
src = [open(f, 'rb').read() for f in files]
# every fourth item is broken on purpose: a checker that accepts it is wrong
items = [(files[i], s + b'\ndef (:\n' if i % 4 == 3 else s) for i, s in enumerate(src)]
VER = sys.version + '|compile|dont_inherit'
CHILD = "import sys\ntry:\n compile(sys.stdin.buffer.read(),'x','exec',dont_inherit=True)\nexcept SyntaxError: sys.exit(1)"
def inproc(b):
    try: compile(b, 'x', 'exec', dont_inherit=True); return True
    except SyntaxError: return False
def proc(b): return subprocess.run([sys.executable, '-I', '-S', '-c', CHILD], input=b).returncode == 0
def workload(rate, n=120):
    r = random.Random(100 + int(rate * 100)); out = []; fresh = list(range(len(items))); r.shuffle(fresh); seen = []
    for _ in range(n):
        if seen and r.random() < rate: k = r.choice(seen)
        else: k = fresh.pop(); seen.append(k)
        name, body = items[k]; out.append((name, body))
    # same name, changed content: what a sloppy key gets wrong
    for name, body in r.sample(out, 12):
        flipped = src[files.index(name)] if body.endswith(b'def (:\n') else body + b'\ndef (:\n'
        out.append((name, flipped))
    return out
def run(load, check, mode):
    cache = {}; t = time.perf_counter(); res = []; hits = 0
    for name, body in load:
        if mode == 'none': res.append(check(body)); continue
        key = hashlib.sha256(VER.encode() + b'\0' + body).digest() if mode == 'exact' else name
        if key in cache: hits += 1
        else: cache[key] = check(body)
        res.append(cache[key])
    return time.perf_counter() - t, res, hits
rows = []
for cname, check in (('in-process', inproc), ('new process', proc)):
    for rate in (0, .25, .5, .75):
        load = workload(rate); truth = [inproc(b) for _, b in load]; times = {m: [] for m in ('none', 'exact', 'name')}; wrong = {}; hits = {}
        for rep in range(5):
            for m in (('none', 'exact', 'name') if rep % 2 == 0 else ('name', 'exact', 'none')):
                t, res, h = run(load, check, m); times[m].append(t); wrong[m] = sum(a != b for a, b in zip(res, truth)); hits[m] = h
        med = {m: statistics.median(v) for m, v in times.items()}
        rows.append(dict(check=cname, repeats=rate, none_s=round(med['none'], 4), exact_s=round(med['exact'], 4), saved_pct=round(100 * (1 - med['exact'] / med['none']), 1), exact_hits=hits['exact'], n=len(load), wrong_exact=wrong['exact'], wrong_none=wrong['none'], wrong_namekey=wrong['name']))
        print(rows[-1], flush=True)
json.dump(rows, open('rows.json', 'w'), indent=1)
