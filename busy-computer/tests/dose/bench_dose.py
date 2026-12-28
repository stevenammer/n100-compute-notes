"""The test in RULES.md.   bench_arm.py LLAMA_BENCH MODEL OUT [name of the other model's program]"""
import json, os, random, signal, struct, subprocess, sys, time
EXE, MODEL, OUT, OTHER = (sys.argv[1:] + ['llama-server'])[:4]
ARMS = {"passive": {"OMP_WAIT_POLICY": "passive"}, "default": {}, "x5": {"GOMP_SPINCOUNT": "1500000"}, "x25": {"GOMP_SPINCOUNT": "7500000"}, "x100": {"GOMP_SPINCOUNT": "30000000"}}; CAP = 180
SPIN = "import mmap,struct,sys\nf=open(sys.argv[1],'r+b'); m=mmap.mmap(f.fileno(),8); n=0\nwhile True:\n for _ in range(20000): n+=1\n m[:8]=struct.pack('q',n)\n"
T = '/tmp/busydose'; os.makedirs(T, exist_ok=True)
def other():  # processor time the other model has used so far
    n = 0
    for p in subprocess.run(['pgrep', '-x', OTHER], capture_output=True, text=True).stdout.split():
        try: f = open(f'/proc/{p}/stat').read().rsplit(')', 1)[1].split(); n += int(f[11]) + int(f[12])
        except OSError: pass
    return n / os.sysconf('SC_CLK_TCK')
def counts(k): return [struct.unpack('q', open(f'{T}/spin{i}', 'rb').read(8))[0] for i in range(k)]
def rate(k, s):
    a, t = counts(k), time.time(); time.sleep(s); return sum(y - x for x, y in zip(a, counts(k))) / (time.time() - t)
def cell(arm, k):
    busy = []
    for i in range(k): open(f'{T}/spin{i}', 'wb').write(b'\0' * 8); busy.append(subprocess.Popen([sys.executable, '-c', SPIN, f'{T}/spin{i}']))
    try:
        time.sleep(1); before = rate(k, 3) if k else 0; env = {x: v for x, v in os.environ.items() if not x.startswith(('OMP_', 'GOMP_'))}; c0, t = counts(k), time.time()
        p = subprocess.Popen([EXE, '-m', MODEL, '-t', '2', '-p', '64', '-n', '24', '-r', '1', '-o', 'jsonl'], stdout=open(T + '/out', 'w'), stderr=subprocess.DEVNULL, env={**env, **ARMS[arm]}); stopped = False
        while True:
            pid, status, ru = os.wait4(p.pid, os.WNOHANG)
            if pid: break
            if time.time() - t > CAP and not stopped: os.kill(p.pid, signal.SIGKILL); stopped = True
            time.sleep(.05)
        p.returncode = status; took = time.time() - t; during = sum(y - x for x, y in zip(c0, counts(k))) / took if k else 0; after = rate(k, 3) if k else 0
    finally:
        for b in busy: b.kill(); b.wait()
    d = {}
    for l in open(T + '/out'):
        try: r = json.loads(l)
        except ValueError: continue
        d['read' if r['n_prompt'] else 'write'] = round(r['avg_ts'], 4); d['build'] = r.get('build_commit')
    return {'setting': arm, 'busy': k, **d, 'seconds': round(took, 2), 'stopped': stopped, 'code': status, 'cpu_user': round(ru.ru_utime, 2), 'cpu_system': round(ru.ru_stime, 2), 'gave_up_by_choice': ru.ru_nvcsw, 'pushed_off': ru.ru_nivcsw, 'others_kept': round(during / ((before + after) / 2), 3) if k else None, 'at': time.strftime('%H:%M:%S')}
out = open(OUT, 'a'); cell('passive', 0)
for r in range(4):
    cells = [(a, k) for a in ARMS for k in (0, 1)]; random.Random(9100 + r).shuffle(cells)
    for a, k in cells:
        while True:
            before = other(); d = {'round': r, **cell(a, k)}; used = other() - before
            if used < .3: break
            print('the other model was working, repeating', a, k, round(used, 1), flush=True); time.sleep(20)
        out.write(json.dumps(d) + '\n'); out.flush()
print('finished', flush=True)
