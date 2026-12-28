#!/usr/bin/env python3
"""Does your local AI crawl when anything else is running?

    python3 busy_check.py                                   finds Ollama, LM Studio or llama.cpp on this computer
    python3 busy_check.py --url http://localhost:8080       or point it at any OpenAI-style server
    python3 busy_check.py --model NAME --json

It asks the model for a few words with nothing else running, then with busy programs beside it, and compares the
writing speed. It only talks to this computer, sends one made-up note, and changes no settings. Python 3.10+, nothing to install.
"""
import argparse, glob, json, multiprocessing, os, random, statistics, sys, time, urllib.error, urllib.parse, urllib.request

PORTS = {11434: 'Ollama', 1234: 'LM Studio', 8080: 'llama.cpp', 8000: 'an OpenAI-style server'}
NOTE = 'The blue van needs two new tires before Friday, the heater in room {} still rattles, and the spare keys are in the top drawer.'
SETTINGS = ('OMP_WAIT_POLICY', 'GOMP_SPINCOUNT', 'KMP_BLOCKTIME', 'OMP_NUM_THREADS')


def get(url, body=None, timeout=10):
    data = json.dumps(body).encode() if body else None
    return urllib.request.urlopen(urllib.request.Request(url, data, {'Content-Type': 'application/json'}), timeout=timeout)


def find_server():
    for port, name in PORTS.items():
        try:
            get(f'http://127.0.0.1:{port}/v1/models', timeout=2).read()
            return f'http://127.0.0.1:{port}', name
        except (OSError, ValueError):
            pass
    sys.exit('No local AI server found. Start one, or give its address with --url.')


def write_speed(url, model, words, limit):
    """Tokens a second between the first token and the last, and whether the time limit cut the answer short."""
    body = {'model': model, 'stream': True, 'max_tokens': words, 'temperature': 0, 'stream_options': {'include_usage': True},
            'messages': [{'role': 'user', 'content': NOTE.format(random.randint(10, 9999)) + ' Retell this in 60 words.'}]}
    times, sizes, told, begin = [], [], 0, time.monotonic()
    try:
        with get(url + '/v1/chat/completions', body, timeout=limit) as r:
            for line in r:
                if not line.startswith(b'data:') or line[5:].strip() == b'[DONE]':
                    continue
                message = json.loads(line[5:])
                told = (message.get('usage') or {}).get('completion_tokens') or told
                delta = (message.get('choices') or [{}])[0].get('delta') or {}
                text = ''.join(delta.get(k) or '' for k in ('content', 'reasoning_content', 'reasoning'))
                if text:
                    times.append(time.monotonic())
                    sizes.append(len(text))
                if time.monotonic() - begin > limit:
                    break
    except (TimeoutError, OSError) as e:
        if isinstance(e, urllib.error.HTTPError):
            sys.exit(f'The server said no: {e.code} {e.read()[:200].decode(errors="replace")}')
    cut = time.monotonic() - begin >= limit
    if len(times) >= 3:
        after_first = len(times) - 1  # nearly every server sends one token per message
        if told > 1.25 * len(times):  # this one sends several at once, so share them out by length
            after_first = told * (1 - sizes[0] / sum(sizes))
        return after_first / (times[-1] - times[0]), cut
    if cut:
        return max(len(times), 1) / limit, True  # it managed almost nothing in the time allowed
    return None, cut  # too short to time


def spin():
    while True:
        sum(range(20000))


class Busy:
    """Ordinary programs that each keep one processor working."""
    def __init__(self, n): self.jobs = [multiprocessing.Process(target=spin, daemon=True) for _ in range(n)]

    def __enter__(self):
        for j in self.jobs: j.start()
        time.sleep(1 if self.jobs else 0)

    def __exit__(self, *_):
        for j in self.jobs: j.terminate()
        for j in self.jobs: j.join()


def owners(port):
    """The program answering on this port, and everything it started. Linux only, and only programs you started yourself."""
    waiting, parent, mine = set(), {}, set()
    for f in glob.glob('/proc/net/tcp*'):
        for c in (l.split() for l in open(f).read().splitlines()[1:]):
            if c[1].endswith(f':{port:04X}') and c[3] == '0A': waiting.add(f'socket:[{c[9]}]')
    for d in glob.glob('/proc/[0-9]*'):
        try: parent[int(d[6:])] = int(open(d + '/stat').read().rsplit(')', 1)[1].split()[1])
        except OSError: continue
        for x in glob.glob(d + '/fd/*'):
            try:
                if os.readlink(x) in waiting: mine.add(int(d[6:]))
            except OSError: pass
    while True:
        more = {p for p, up in parent.items() if up in mine} - mine
        if not more: return mine
        mine |= more


def what_it_uses(port):
    """Which waiting library the AI program loaded, and any setting already in place."""
    found = {}
    for d in (f'/proc/{p}' for p in sorted(owners(port))):
        try:
            exe, maps = os.path.basename(os.readlink(d + '/exe')), open(d + '/maps').read()
            env = dict(e.split('=', 1) for e in open(d + '/environ', errors='replace').read().split('\0') if '=' in e)
        except OSError:
            continue
        lib = 'GNU OpenMP' if 'libgomp' in maps else 'LLVM or Intel OpenMP' if 'libomp' in maps or 'libiomp' in maps else 'no separate OpenMP library'
        if exe in found and lib.startswith('no '): continue
        found[exe] = {'library': lib, 'settings': {k: env[k] for k in SETTINGS if k in env}}
    return found


def verdict(one, full):
    if one < .35: return 'CRAWLS', f'It crawls. One busy program is enough to cut your model to {one:.0%} of its speed.'
    if full < .2: return 'CRAWLS WHEN FULL', f'One busy program is fine ({one:.0%} of its speed), but with every processor busy it crawls: {full:.0%}.'
    if one < .6: return 'SLOWS', f'It slows down but doesn\'t crawl: {one:.0%} of its speed with one busy program, {full:.0%} with every processor busy.'
    return 'FINE', f'Fine. It keeps {one:.0%} of its speed with one busy program, and {full:.0%} with every processor busy.'


def advice(uses, name, cores):
    fewer = max(1, cores - 1)
    threads = (f'Give it fewer threads than you have processors, then run this again. Start with {fewer}.\n'
               f'  Ollama:     /set parameter num_thread {fewer}     (inside "ollama run")\n'
               f'  llama.cpp and KoboldCpp:  --threads {fewer}')
    waiting = ('Restart it with OMP_WAIT_POLICY=passive, then run this again. It has to be set before the program starts.\n'
               '  llama.cpp:  OMP_WAIT_POLICY=passive llama-server ...\n'
               '  Docker:     add  -e OMP_WAIT_POLICY=passive')
    gnu = [u for u in uses.values() if u['library'] == 'GNU OpenMP']
    if any('OMP_WAIT_POLICY' not in u['settings'] and 'GOMP_SPINCOUNT' not in u['settings'] for u in gnu):
        return f'What to try: {waiting}\nIf that is not enough: {threads}'
    if uses or name == 'Ollama':  # Ollama's Linux build does not use OpenMP, so the waiting setting does nothing there
        return f'What to try: {threads}'
    return f"What to try: {threads}\nIf it uses GNU OpenMP, as llama.cpp's Linux downloads do, this may work better: {waiting}"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--url'); p.add_argument('--model'); p.add_argument('--rounds', type=int, default=3); p.add_argument('--words', type=int, default=24)
    p.add_argument('--limit', type=float, default=90, help='seconds allowed for one answer'); p.add_argument('--json', action='store_true')
    a = p.parse_args()
    url, name = (a.url.rstrip('/'), 'the server') if a.url else find_server()
    url = url[:-3] if url.endswith('/v1') else url
    if urllib.parse.urlparse(url).hostname not in ('localhost', '127.0.0.1', '::1'):
        sys.exit('The busy programs run on this computer, so the model has to as well. Use a localhost address.')
    model = a.model or json.load(get(url + '/v1/models'))['data'][0]['id']
    cores = os.cpu_count() or 1
    loads = sorted({0, 1, cores // 2 or 1, cores})
    say = (lambda *x: None) if a.json else (lambda *x: print(*x, flush=True))
    say(f'Testing {model} on {name}, {cores} processors. This takes a few minutes. Leave the computer alone if you can.')
    write_speed(url, model, 4, 300)  # loads the model; not counted
    rows = []
    for r in range(a.rounds):
        for n in random.sample(loads, len(loads)):
            with Busy(n):
                speed, cut = write_speed(url, model, a.words, a.limit)
            if speed is None: sys.exit('The model stopped after a word or two, so there is nothing to time. Try another model.')
            time.sleep(3 if cut else 0)  # lets the server drop an unfinished answer before the next one
            rows.append({'round': r + 1, 'busy': n, 'tokens_per_second': round(speed, 3), 'cut_short': cut})
            say(f"  round {r + 1}, {n} busy: {speed:.2f} tokens a second{' (stopped at the time limit)' if cut else ''}")
    at = lambda r, n: next(x['tokens_per_second'] for x in rows if x['round'] == r and x['busy'] == n)
    middle = {n: statistics.median(at(r + 1, n) for r in range(a.rounds)) for n in loads}
    one, full = (statistics.median(at(r + 1, n) / at(r + 1, 0) for r in range(a.rounds)) for n in (1, cores))
    code, words = verdict(one, full)
    uses = what_it_uses(urllib.parse.urlparse(url).port or 80)
    if a.json:
        print(json.dumps({'model': model, 'processors': cores, 'middle_speed': middle, 'kept_with_1_busy': round(one, 3), 'kept_when_full': round(full, 3), 'verdict': code, 'uses': uses, 'rows': rows}))
        return
    print('\nBusy programs   Tokens a second')
    for n in loads: print(f'{n:>13}   {middle[n]:.2f}')
    print(f'\n{words}')
    for exe, u in uses.items(): print(f"{exe}: {u['library']}" + (f", {u['settings']}" if u['settings'] else ', no waiting setting'))
    if code.startswith('CRAWLS'): print('\n' + advice(uses, name, cores))


if __name__ == '__main__':
    main()
