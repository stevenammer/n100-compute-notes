"""The test in RULES.md. Uses ../confirm/bench_confirm.py and ../bench.py, unchanged."""
import json, os, random, sys, time, urllib.request
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(H, '..', 'confirm'), os.path.join(H, '..')]
ARGS, sys.argv = sys.argv, sys.argv[:1]
import bench_confirm as c
b = c.b; SET = {'default': {}, '10000': {'GOMP_SPINCOUNT': '10000'}, '1000': {'GOMP_SPINCOUNT': '1000'}, '100': {'GOMP_SPINCOUNT': '100'}, 'passive': {'OMP_WAIT_POLICY': 'passive'}}; NEED = {'default': 330}
def start(name):
    b.run('systemctl', '--user', 'stop', 'bench-model'); b.run('systemctl', '--user', 'reset-failed', 'bench-model')
    r = b.run('systemd-run', '--user', '--unit=bench-model', '-p', 'Nice=0', '-p', 'CPUWeight=100', f'--setenv=LD_LIBRARY_PATH={b.B}', *[f'--setenv={k}={v}' for k, v in SET[name].items()], b.B + '/llama-server', '-dev', 'Vulkan0', '--model', b.H + '/models/Qwen3.5-4B-Q4_K_M.gguf', '--port', str(b.PORT),
              '--host', '127.0.0.1', '--threads', '4', '--threads-batch', '4', '--batch-size', '512', '--ubatch-size', '256', '--ctx-size', '4096', '--parallel', '1', '-fa', 'on', '--cache-ram', '0', '--n-gpu-layers', '0')
    if r.returncode: sys.exit(r.stderr)
    for _ in range(120):
        try:
            if urllib.request.urlopen(f'http://127.0.0.1:{b.PORT}/health', timeout=3).status == 200: break
        except Exception: time.sleep(1)
    else: sys.exit("model didn't start")
    pid = b.run('systemctl', '--user', 'show', 'bench-model', '-p', 'MainPID', '--value').stdout.strip(); env = dict(e.split('=', 1) for e in open(f'/proc/{pid}/environ').read().split('\0') if '=' in e)
    if {k: v for k, v in env.items() if k.startswith(('OMP_', 'GOMP_'))} != SET[name]: sys.exit('the waiting setting is not what it should be')
def main(rounds, path):
    rows = [json.loads(l) for l in open(path)] if os.path.exists(path) else []; full = [r for r in {x['round'] for x in rows} if sum(x['round'] == r for x in rows) == 5 * len(SET)]
    out = open(path, 'a'); n = max((x['round'] for x in rows), default=-1) + 1
    for r in range(n, n + rounds - len(full)):
        names = list(SET); random.Random(5000 + r + int(time.time())).shuffle(names)
        for name in names:
            c.quiet_for(NEED.get(name, 130)); start(name); b.ask(1)
            for k in (0, 0, 0, 1, 2):
                c.away(); quiet = lambda: b.load(k, lambda: time.sleep(5))[1] if k else 0
                before = quiet(); t, rate, m, took = b.load(k, lambda: b.ask(random.randint(10, 10**6))); alone = (before + quiet()) / 2
                d = {'round': r, 'setting': name, 'busy': k, 'write': round(t['predicted_per_second'], 3), 'read': round(t['prompt_per_second'], 1), 'read_n': t['prompt_n'], 'seconds': round(took, 1), 'work': round(rate, 1), 'alone': round(alone, 1), **m, 'chip': b.zone('x86_pkg_temp'), 'at': time.strftime('%H:%M:%S')}
                out.write(json.dumps(d) + '\n'); out.flush(); print(d, flush=True)
            b.run('systemctl', '--user', 'stop', 'bench-model')
if __name__ == '__main__': main(int(ARGS[1]), ARGS[2])
