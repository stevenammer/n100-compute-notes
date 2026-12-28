#!/usr/bin/env python3
"""Does a busy computer make a local AI model crawl, and what fixes it? This repeats the test from start to finish.

    python3 reproduce.py                      llama.cpp with a small model (a 0.5 GB download)
    python3 reproduce.py --tools all          also Ollama and KoboldCpp, exactly as people download them (1.9 GB more)
    python3 reproduce.py --model big          Qwen3.5 4B instead of Qwen2.5 0.5B (2.7 GB)
    python3 reproduce.py --score rows.jsonl   only work out the answers again from saved results

For Linux on an Intel or AMD processor. Downloads come from each project's own release page, are checked against known fingerprints,
and go into a new temporary folder (or --work). Nothing gets installed and no settings change. The rules are in tests/real-tools/RULES.md.
Python 3.10+, standard library only. Ollama's download also needs the zstd command.
"""
import argparse, collections, glob, hashlib, json, os, random, re, shutil, signal, statistics, subprocess, sys, tempfile, time, urllib.request

HERE, CORES = os.path.dirname(os.path.abspath(__file__)), os.cpu_count() or 1
FILES = {
    'llama.cpp': ('https://github.com/ggml-org/llama.cpp/releases/download/b13712/llama-b13712-bin-ubuntu-x64.tar.gz', 'd3c9ba3865eb52b2eea80f84a3185cf6a2cb4b5a80c8909d43f5eda2368bfeec'),
    'ollama': ('https://github.com/ollama/ollama/releases/download/v0.40.26/ollama-linux-amd64.tar.zst', 'af4d3fd9162092b20626fcf1c28903d45fffe4b32a58a10343121467122a802d'),
    'koboldcpp': ('https://github.com/LostRuins/koboldcpp/releases/download/v1.127.1/koboldcpp-linux-x64-nocuda', '19680f5ba85993259110408ade09d95bb9f191b1bcb372a7a2a3c02abf325e63'),
    'small': ('https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf', '74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db'),
    'big': ('https://huggingface.co/unsloth/Qwen3.5-4B-GGUF/resolve/main/Qwen3.5-4B-Q4_K_M.gguf', '00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4')}
MODEL = {'small': 'Qwen2.5 0.5B', 'big': 'Qwen3.5 4B'}
# tool, threads, with OMP_WAIT_POLICY=passive?
WAYS = [('llama.cpp', 'own', False), ('llama.cpp', 'own', True), ('llama.cpp', 'all', False), ('llama.cpp', 'all', True), ('llama.cpp', 'one fewer', False),
        ('ollama', 'own', False), ('ollama', 'all', False), ('ollama', 'all', True), ('ollama', 'one fewer', False),
        ('koboldcpp', 'own', False), ('koboldcpp', 'all', False), ('koboldcpp', 'one fewer', False)]
THREADS = {'all': str(CORES), 'one fewer': str(max(1, CORES - 1))}
SAY = {'own': 'its own thread count', 'all': 'a thread for every processor', 'one fewer': 'one thread fewer'}
PORT = {'llama.cpp': 18080, 'ollama': 18434, 'koboldcpp': 18501}
LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({})).open  # never through a proxy
READY = {'llama.cpp': '/health', 'ollama': '/api/version', 'koboldcpp': '/api/v1/model'}


def fetch(name, work):
    url, want = FILES[name]; path = os.path.join(work, url.rsplit('/', 1)[1]); h = hashlib.sha256()
    print('downloading', url, flush=True)
    with urllib.request.urlopen(url, timeout=120) as r, open(path, 'wb') as f:
        for block in iter(lambda: r.read(1 << 22), b''): h.update(block); f.write(block)
    if h.hexdigest() != want: sys.exit(f'{name}: this is not the file the test was written for ({h.hexdigest()})')
    return path


def unpack(tool, path, work):
    """The program to start, and any extra environment it needs."""
    if tool == 'koboldcpp': os.chmod(path, 0o755); return path, {}
    d = os.path.join(work, tool); os.makedirs(d)
    if tool == 'ollama':  # leave out the graphics card parts, which are most of it
        subprocess.run(f"zstd -dc '{path}' | tar xf - -C '{d}' --exclude='*cuda*' --exclude='*vulkan*' --exclude='*rocm*' --exclude='*mlx*'", shell=True, check=True)
        os.remove(path); return glob.glob(d + '/**/bin/ollama', recursive=True)[0], {}
    subprocess.run(['tar', 'xf', path, '-C', d], check=True); exe = glob.glob(d + '/**/llama-server', recursive=True)[0]
    return exe, {'LD_LIBRARY_PATH': os.path.dirname(exe)}


def command(tool, exe, threads, model):
    more = lambda flag: [flag, THREADS[threads]] if threads != 'own' else []; port = str(PORT[tool])
    if tool == 'ollama': return [exe, 'serve']
    if tool == 'llama.cpp': return [exe, '-m', model, '--host', '127.0.0.1', '--port', port, '-c', '2048', *more('-t')]
    return [exe, '--model', model, '--host', '127.0.0.1', '--port', port, '--contextsize', '2048', '--usecpu', '--skiplauncher', *more('--threads')]


def begin(tool, cmd, env, log):
    shutil.rmtree(env['TMPDIR'], ignore_errors=True); os.makedirs(env['TMPDIR'])  # KoboldCpp unpacks itself there at every start
    p = subprocess.Popen(cmd, env=env, stdout=open(log, 'w'), stderr=subprocess.STDOUT, start_new_session=True); t = time.time()
    while time.time() - t < 240 and p.poll() is None:
        try: LOCAL(f'http://127.0.0.1:{PORT[tool]}{READY[tool]}', timeout=3).read(); return p
        except OSError: time.sleep(.5)
    end(p); raise RuntimeError(f'{tool} did not start: ' + open(log, errors='replace').read()[-600:])


def end(p):
    for s in (signal.SIGTERM, signal.SIGKILL):
        try: os.killpg(p.pid, s); p.wait(15)
        except (ProcessLookupError, subprocess.TimeoutExpired): pass
    p.wait(); time.sleep(2)


def prepare(tools, size, work):
    """Download everything, and return what measure() needs."""
    os.makedirs(work, exist_ok=True); clean = {k: v for k, v in os.environ.items() if not k.startswith(('OMP_', 'GOMP_', 'KMP_'))}
    clean.update(HOME=os.path.join(work, 'home'), OLLAMA_MODELS=os.path.join(work, 'ollama-models'), OLLAMA_HOST=f"127.0.0.1:{PORT['ollama']}", OLLAMA_CONTEXT_LENGTH='2048', TMPDIR=os.path.join(work, 'tmp')); os.makedirs(clean['HOME'], exist_ok=True)
    chip = next((l.split(':', 1)[1].strip() for l in open('/proc/cpuinfo') if l.startswith('model name')), 'unknown')
    model = fetch(size, work); exe = {t: unpack(t, fetch(t, work), work) for t in tools}; log = os.path.join(work, 'server.log')
    if 'ollama' in tools:  # Ollama keeps its own copy of the model, and the thread count belongs to the model
        p = begin('ollama', [exe['ollama'][0], 'serve'], clean, log)
        for t in ('own', 'all', 'one fewer'):
            recipe = os.path.join(work, 'Modelfile'); open(recipe, 'w').write(f'FROM {model}\n' + (f'PARAMETER num_thread {THREADS[t]}\n' if t != 'own' else ''))
            r = subprocess.run([exe['ollama'][0], 'create', 'busy-' + t.replace(' ', '-'), '-f', recipe], env=clean, capture_output=True, text=True)
            if r.returncode: sys.exit('Ollama could not load the model: ' + r.stderr[-500:])
        end(p)
    return dict(clean=clean, chip=chip, model=model, exe=exe, log=log, size=size)


def measure(kit, tool, threads, passive, within=()):
    """Start the tool, time it with busy_check.py, stop it. `within` is a command to run both under, such as taskset. Two tries."""
    env = {**kit['clean'], **kit['exe'][tool][1], **({'OMP_WAIT_POLICY': 'passive'} if passive else {})}; name = 'busy-' + threads.replace(' ', '-') if tool == 'ollama' else 'model'
    t0, d, tries = time.time(), None, 0
    while d is None and tries < 2:
        tries += 1
        try:
            p = begin(tool, [*within, *command(tool, kit['exe'][tool][0], threads, kit['model'])], env, kit['log'])
            try: r = subprocess.run([*within, sys.executable, os.path.join(HERE, 'busy_check.py'), '--url', f'http://127.0.0.1:{PORT[tool]}', '--model', name, '--rounds', '1', '--limit', '60', '--json'], capture_output=True, text=True, timeout=1200)
            finally: end(p)
            if r.returncode: raise RuntimeError((r.stderr or r.stdout)[-600:])
            d = json.loads(r.stdout)
        except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired) as e: print('PROBLEM', tool, threads, str(e)[-700:], flush=True)
    lines = [l.strip()[:200] for l in open(kit['log'], errors='replace')]
    return {'model': MODEL[kit['size']], 'tool': tool, 'threads': threads, 'passive': passive, 'at': time.strftime('%H:%M:%S', time.gmtime()), 'took': round(time.time() - t0), 'chip': kit['chip'],
            'its_threads': sorted({l for l in lines if re.search(r'threads', l, re.I)})[:6], 'its_own_stopwatch': [l for l in lines if re.search(r'eval time|Generat\w+:|T/s|tokens per second', l, re.I)][-12:],
            **({'processors': d['processors'], 'working_threads': d['threads'], 'uses': d['uses'], 'rows': d['rows']} if d else {'failed': True})}, tries - bool(d)


def show(row): return [(x['busy'], x['tokens_per_second']) for x in sorted(row.get('rows', []), key=lambda x: x['busy'])] or 'FAILED'


def run(a):
    tools = ['llama.cpp', 'ollama', 'koboldcpp'] if a.tools == 'all' else [a.tools]; began = time.time()
    kit = prepare(tools, a.model, a.work or tempfile.mkdtemp(prefix='busy-')); good, bad = collections.Counter(), collections.Counter()
    with open(a.out, 'a') as out:
        for rnd in range(a.rounds):
            ways = [w for w in WAYS if w[0] in tools]; random.Random(100 * rnd + len(a.model)).shuffle(ways)
            for tool, threads, passive in ways:
                if a.minutes and time.time() - began > 60 * a.minutes: print('out of time', flush=True); return
                if bad[tool] >= 4 and not good[tool]: continue  # it never worked here, so don't let it stop the others
                row, failures = measure(kit, tool, threads, passive); bad[tool] += failures; good[tool] += 'rows' in row
                out.write(json.dumps({'round': rnd, **row}) + '\n'); out.flush()
                print(rnd + 1, tool, f'({threads} threads{", passive" if passive else ""})', show(row), flush=True)


def score(path):
    R = [json.loads(l) for l in open(path)]; mid = statistics.median; S = collections.defaultdict(dict); loaded = collections.defaultdict(set); failed = collections.Counter()
    for r in R:
        way = (r['model'], r['tool'], r['threads'], r['passive'])
        if r.get('failed'): failed[way] += 1; continue
        S[way][r['round']] = {x['busy']: x['tokens_per_second'] for x in r['rows']}; loaded[r['tool']] |= {u['library'] for u in r['uses'].values()}
    print('Processor: ' + '; '.join(sorted({r['chip'] for r in R})))
    print('Library each tool waits with: ' + '; '.join(f"{t}: {', '.join(sorted(v)) or 'could not see'}" for t, v in sorted(loaded.items())) + '.' + (f' Failed starts: {dict(failed)}.' if failed else ''))
    for m in sorted({w[0] for w in S}):
        loads = sorted({n for w in S if w[0] == m for s in S[w].values() for n in s}); full = loads[-1]
        def keeps(w): return [mid(s[n] / s[0] for s in S[w].values()) for n in (1, full)]
        def crawls(w): one, all_busy = keeps(w); return [n for n, yes in ((1, one < .35), (full, all_busy < .2)) if yes]
        def ratio(new, old, n): return [S[new][r][n] / S[old][r][n] for r in sorted(set(S[new]) & set(S[old]))]
        def enough(*ways): return all(len(S.get(w, {})) >= 5 for w in ways)
        def fixes(new, old):
            if not enough(new, old): return "can't tell (fewer than five good rounds)"
            at = crawls(old)
            if not at: return 'nothing to fix'
            q = {n: ratio(new, old, n) for n in at}
            return ('**yes**' if all(mid(v) >= 2 and min(v) > 1 for v in q.values()) else 'no') + ' (' + ', '.join(f'{mid(v):.1f} times as fast with {n} busy' for n, v in q.items()) + f'; {mid(ratio(new, old, 0)):.0%} of the speed with nothing else running)'
        print(f"\n### {m}\n\n| Tokens a second, writing | " + ' | '.join('Nothing else running' if n == 0 else f'{n} busy' for n in loads) + ' | Crawls? |\n|' + '---|' * (len(loads) + 2))
        for w in WAYS:
            k = (m, *w)
            if S.get(k): print(f"| {w[0]}, {SAY[w[1]]}{', with the setting' if w[2] else ''} | " + ' | '.join(f'{mid(s[n] for s in S[k].values()):.2f}' for n in loads) + ' | ' + ("can't tell" if not enough(k) else 'yes, with ' + ' and '.join(map(str, crawls(k))) + ' busy' if crawls(k) else 'no') + ' |')
        print()
        for t in ('own', 'all'):
            if S.get((m, 'llama.cpp', t, True)): print(f"- llama.cpp, {SAY[t]}: does the setting fix it? {fixes((m, 'llama.cpp', t, True), (m, 'llama.cpp', t, False))}")
        for t in ('llama.cpp', 'ollama', 'koboldcpp'):
            if S.get((m, t, 'one fewer', False)): print(f"- {t}: does one thread fewer fix it? {fixes((m, t, 'one fewer', False), (m, t, 'all', False))}")
        new, old = (m, 'ollama', 'all', True), (m, 'ollama', 'all', False)
        if S.get(new) and S.get(old):
            q = [mid(ratio(new, old, n)) for n in loads]; print("- Does the setting do anything in Ollama? " + ("can't tell" if not enough(new, old) else 'no, as expected' if all(.8 <= x <= 1.25 for x in q) else '**yes, so the explanation is wrong or incomplete**') + ' (' + ', '.join(f'{x:.2f}' for x in q) + ')')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--tools', choices=['llama.cpp', 'all'], default='llama.cpp'); p.add_argument('--model', choices=['small', 'big'], default='small'); p.add_argument('--rounds', type=int, default=5)
    p.add_argument('--work', help='folder for the downloads'); p.add_argument('--out', default='rows.jsonl'); p.add_argument('--minutes', type=float, help='start nothing new after this long'); p.add_argument('--score', metavar='ROWS')
    a = p.parse_args()
    if a.score: score(a.score)
    else: run(a); print(); score(a.out)
