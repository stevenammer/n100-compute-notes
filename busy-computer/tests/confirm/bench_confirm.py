"""The test in RULES.md. Uses the main test's timing code, unchanged."""
import json, os, random, re, subprocess, sys, time, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
ARGS, sys.argv = sys.argv, sys.argv[:1]  # bench.py reads the command line when it's imported
import bench as b
SET = {'live': (4, 10, 30, None, 390), 'live-passive': (4, 10, 30, 'passive', 135), 'three-equal': (3, 0, 100, None, 135), 'four-passive': (4, 0, 100, 'passive', 135)}  # threads, nice, weight, waiting, seconds a block needs
JOBS = [40, 100 * 7 + 50, 100 * 8 + 10, 100 * 9 + 35, 20]  # minutes past the hour (under 60) or a clock time
def next_job():
    now = time.localtime(); at = now.tm_hour * 3600 + now.tm_min * 60 + now.tm_sec
    marks = [h * 3600 + j * 60 for h in range(24) for j in JOBS if j < 60] + [(j // 100) * 3600 + j % 100 * 60 for j in JOBS if j >= 60]
    since = min((at - m for m in marks if m <= at), default=9999); return min(m - at for m in marks if m > at), since
def idle():
    try: return int(re.search(r'uint64 (\d+)', subprocess.run(['gdbus', 'call', '--session', '--dest', 'org.gnome.Mutter.IdleMonitor', '--object-path', '/org/gnome/Mutter/IdleMonitor/Core', '--method', 'org.gnome.Mutter.IdleMonitor.GetIdletime'], capture_output=True, text=True).stdout).group(1)) / 1000
    except AttributeError: return 1e9
def away():
    if idle() < 300: print('someone is using the laptop, stopping', flush=True); b.run('systemctl', '--user', 'stop', 'bench-model'); sys.exit(3)
def quiet_for(seconds):
    while True:
        away(); ahead, since = next_job()
        if ahead > seconds + 20 and since >= 120: return
        time.sleep(15)
def start(name):
    t, nice, weight, wait, _ = SET[name]; b.run('systemctl', '--user', 'stop', 'bench-model'); b.run('systemctl', '--user', 'reset-failed', 'bench-model')
    env = [f'--setenv=LD_LIBRARY_PATH={b.B}'] + ([f'--setenv=OMP_WAIT_POLICY={wait}'] if wait else [])
    r = b.run('systemd-run', '--user', '--unit=bench-model', '-p', f'Nice={nice}', '-p', f'CPUWeight={weight}', *env, b.B + '/llama-server', '-dev', 'Vulkan0', '--model', b.H + '/models/Qwen3.5-4B-Q4_K_M.gguf', '--port', str(b.PORT), '--host', '127.0.0.1',
              '--threads', str(t), '--threads-batch', str(t), '--batch-size', '512', '--ubatch-size', '256', '--ctx-size', '4096', '--parallel', '1', '-fa', 'on', '--cache-ram', '0', '--n-gpu-layers', '0')
    if r.returncode: sys.exit(r.stderr)
    for _ in range(120):
        try:
            if urllib.request.urlopen(f'http://127.0.0.1:{b.PORT}/health', timeout=3).status == 200: break
        except Exception: time.sleep(1)
    else: sys.exit("model didn't start")
    pid = b.run('systemctl', '--user', 'show', 'bench-model', '-p', 'MainPID', '--value').stdout.strip(); on = b'OMP_WAIT_POLICY=passive' in open(f'/proc/{pid}/environ', 'rb').read()
    if on != bool(wait): sys.exit('the waiting setting is not what it should be')
if __name__ == '__main__':
    out = open(ARGS[2], 'a')
    for r in range(int(ARGS[1])):
        names = list(SET); random.Random(3000 + r + int(time.time())).shuffle(names)
        for name in names:
            quiet_for(SET[name][4]); start(name); b.ask(1)
            for k in (0, 1, 2, 4):
                away(); quiet = lambda: b.load(k, lambda: time.sleep(5))[1] if k else 0
                before = quiet(); t, rate, m, took = b.load(k, lambda: b.ask(random.randint(10, 10**6))); alone = (before + quiet()) / 2
                d = {'round': r, 'setting': name, 'busy': k, 'write': round(t['predicted_per_second'], 3), 'read': round(t['prompt_per_second'], 1), 'read_n': t['prompt_n'], 'seconds': round(took, 1), 'work': round(rate, 1), 'alone': round(alone, 1), **m, 'chip': b.zone('x86_pkg_temp'), 'at': time.strftime('%H:%M:%S')}
                out.write(json.dumps(d) + '\n'); out.flush(); print(d, flush=True)
            b.run('systemctl', '--user', 'stop', 'bench-model')
