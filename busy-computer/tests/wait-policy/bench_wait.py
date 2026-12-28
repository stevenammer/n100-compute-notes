"""The wait-policy test in RULES.md. Uses the main test's own timing code, unchanged."""
import json, os, random, sys, time, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
ARGS, sys.argv = sys.argv, sys.argv[:1]  # bench.py reads the command line when it's imported
import bench as b
sys.argv = ARGS
SET = {'three-equal': (3, 0, 100, None), 'three-passive': (3, 0, 100, 'passive'), 'four-passive': (4, 0, 100, 'passive'), 'polite-passive': (4, 10, 30, 'passive')}
def start(name):
    t, nice, weight, wait = SET[name]; b.run('systemctl', '--user', 'stop', 'bench-model'); b.run('systemctl', '--user', 'reset-failed', 'bench-model')
    env = [f'--setenv=LD_LIBRARY_PATH={b.B}', '--setenv=OMP_DISPLAY_ENV=verbose'] + ([f'--setenv=OMP_WAIT_POLICY={wait}'] if wait else [])
    r = b.run('systemd-run', '--user', '--unit=bench-model', '-p', f'Nice={nice}', '-p', f'CPUWeight={weight}', *env, b.B + '/llama-server', '-dev', 'Vulkan0', '--model', b.H + '/models/Qwen3.5-4B-Q4_K_M.gguf', '--port', str(b.PORT), '--host', '127.0.0.1',
              '--threads', str(t), '--threads-batch', str(t), '--batch-size', '512', '--ubatch-size', '256', '--ctx-size', '4096', '--parallel', '1', '-fa', 'on', '--cache-ram', '0', '--n-gpu-layers', '0')
    if r.returncode: sys.exit(r.stderr)
    for _ in range(120):
        try:
            if urllib.request.urlopen(f'http://127.0.0.1:{b.PORT}/health', timeout=3).status == 200: return
        except Exception: time.sleep(1)
    sys.exit("model didn't start")
if __name__ == '__main__':
    rounds, out = int(sys.argv[1]), open(sys.argv[2], 'a'); stop_at = sys.argv[3] if len(sys.argv) > 3 else None
    for r in range(rounds):
        names = list(SET); random.Random(2000 + r + int(time.time())).shuffle(names)
        for name in names:
            if stop_at and time.strftime('%H:%M') >= stop_at: print('stopped at', time.strftime('%H:%M'), 'before', r, name); b.run('systemctl', '--user', 'stop', 'bench-model'); sys.exit(0)
            start(name); b.ask(1)
            for k in (0, 1, 2, 4):
                quiet = lambda: b.load(k, lambda: time.sleep(5))[1] if k else 0
                before = quiet(); t, rate, m, took = b.load(k, lambda: b.ask(random.randint(10, 10**6))); alone = (before + quiet()) / 2
                d = {'round': r, 'setting': name, 'busy': k, 'write': round(t['predicted_per_second'], 2), 'read': round(t['prompt_per_second'], 1), 'read_n': t['prompt_n'], 'seconds': round(took, 1), 'work': round(rate, 1), 'alone': round(alone, 1), **m, 'chip': b.zone('x86_pkg_temp'), 'at': time.strftime('%H:%M:%S')}
                out.write(json.dumps(d) + '\n'); out.flush(); print(d, flush=True)
    b.run('systemctl', '--user', 'stop', 'bench-model')
