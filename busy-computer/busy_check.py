#!/usr/bin/env python3
"""Does your local AI crawl when anything else is running?

    python3 busy_check.py                                   finds Ollama, LM Studio, llama.cpp or KoboldCpp here
    python3 busy_check.py --url http://localhost:8080       or point it at any OpenAI-style server
    python3 busy_check.py --model NAME --json

It asks the model for a few words with nothing else running, then with busy programs beside it, and compares the writing speed.
For a few minutes it keeps one, half, or all of your processors busy, in a random order. It sends one made-up note, only to this
computer, and changes no settings. Run it on the computer the model runs on. On Linux it also looks at the program that answered: which waiting library it loaded, four
settings, and how many threads do the work. Python 3.10+, nothing to install.
"""
import argparse, glob, json, math, multiprocessing, os, random, re, signal, statistics, sys, time, urllib.error, urllib.parse, urllib.request

PORTS = {11434: 'Ollama', 1234: 'LM Studio', 8080: 'llama.cpp', 5001: 'KoboldCpp', 8000: 'an OpenAI-style server'}
NOTE = 'The blue van needs two new tires before Friday, the heater in room {} still rattles, and the spare keys are in the top drawer.'
GONE = 'The server closed the connection without an answer. Is it still running?'
SETTINGS = ('OMP_WAIT_POLICY', 'GOMP_SPINCOUNT', 'KMP_BLOCKTIME', 'OMP_NUM_THREADS')


class StayHere(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_): return None  # a redirect could lead to another computer


OPEN = urllib.request.build_opener(urllib.request.ProxyHandler({}), StayHere).open  # and so could a proxy


def get(url, body=None, timeout=10):
    data = json.dumps(body).encode() if body else None
    return OPEN(urllib.request.Request(url, data, {'Content-Type': 'application/json'}), timeout=timeout)


def find_server():
    for port, name in PORTS.items():
        try:
            get(f'http://127.0.0.1:{port}/v1/models', timeout=2).read()
            return f'http://127.0.0.1:{port}', name
        except (OSError, ValueError):
            pass
    sys.exit('No local AI server found. Start one, or give its address with --url.')


def is_ollama(url):
    try: return get(url + '/', timeout=2).read(60).startswith(b'Ollama is running')
    except (OSError, ValueError): return False


def pick(names):
    """The first one that sounds like it can chat. Servers list embedding and speech models too."""
    return next((n for n in names if not re.search('embed|rerank|whisper|tts', n, re.I)), names[0])


def many(n, word): return f'{n} {word}{"s" * (n != 1)}'


def processors():
    """How many this program may use. A container or taskset can allow fewer than the computer has."""
    n = len(os.sched_getaffinity(0)) if hasattr(os, 'sched_getaffinity') else os.cpu_count() or 1
    try:
        quota, period = open('/sys/fs/cgroup/cpu.max').read().split()
        n = min(n, math.ceil(int(quota) / int(period)))
    except (OSError, ValueError):
        pass  # no limit set
    return max(n, 1)


def write_speed(url, model, words, limit):
    """Tokens a second between the first and the last, whether the time limit cut the answer short, and how many pieces arrived."""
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
    except urllib.error.HTTPError as e:
        sys.exit(f'The server said no: {e.code} {e.read()[:200].decode(errors="replace")}')
    except OSError as e:
        if not isinstance(getattr(e, 'reason', e), TimeoutError):
            sys.exit(f'The server stopped answering ({e}). Is it still running?')
    cut = time.monotonic() - begin >= limit
    if len(times) >= 3:
        after_first = len(times) - 1  # nearly every server sends one token per message
        if told > 1.25 * len(times):  # this one sends several at once, so share them out by length
            after_first = told * (1 - sizes[0] / sum(sizes))
        return after_first / (times[-1] - times[0]), cut, len(times)
    if cut:
        return max(len(times), 1) / limit, True, len(times)  # it managed almost nothing in the time allowed
    return None, cut, len(times)  # too short to time


def spin():
    """Keep one processor working until stopped, or until the program that started this is gone, however it went."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)  # Ctrl-C reaches every program here; the one that started this cleans up
    boss = multiprocessing.parent_process()
    while boss.is_alive():
        for _ in range(200): sum(range(20000))  # under a tenth of a second between looks


class Busy:
    """Ordinary programs that each keep one processor working."""
    def __init__(self, n): self.jobs = [multiprocessing.Process(target=spin, daemon=True) for _ in range(n)]

    def __enter__(self):
        for j in self.jobs: j.start()
        time.sleep(1 if self.jobs else 0)

    def __exit__(self, *_):
        for j in self.jobs: j.terminate()
        for j in self.jobs: j.join()


# the addresses a program can be listening on and still be the one that answers, the way Linux writes them
ANY6 = '0' * 32
HERE = {'127.0.0.1': {'0100007F', '00000000', '0000000000000000FFFF00000100007F', ANY6}, '::1': {'0' * 24 + '01000000', ANY6}}
HERE['localhost'] = HERE['127.0.0.1'] | HERE['::1']


def owners(url):
    """The program answering at this address, and everything it started. Linux only, and only programs you started yourself."""
    at, waiting, parent, mine = urllib.parse.urlparse(url), set(), {}, set()
    for f in glob.glob('/proc/net/tcp*'):
        for c in (l.split() for l in open(f).read().splitlines()[1:]):
            address, port = c[1].split(':')
            if c[3] == '0A' and int(port, 16) == (at.port or 80) and address in HERE[at.hostname]: waiting.add(f'socket:[{c[9]}]')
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


def what_it_uses(url):
    """Which waiting library the AI program loaded, and any setting already in place."""
    found = {}
    for p in sorted(owners(url)):
        try:
            exe, maps = os.path.basename(os.readlink(f'/proc/{p}/exe')), open(f'/proc/{p}/maps').read()
            env = dict(e.split('=', 1) for e in open(f'/proc/{p}/environ', errors='replace').read().split('\0') if '=' in e)
        except OSError:
            continue
        lib = 'GNU OpenMP' if 'libgomp' in maps else 'LLVM or Intel OpenMP' if 'libomp' in maps or 'libiomp' in maps else 'no separate OpenMP library'
        uses = {'library': lib, 'settings': {k: env[k] for k in SETTINGS if k in env}}
        if uses not in [u for name, u in found.items() if name.split(' (process ')[0] == exe]:
            found[f'{exe} (process {p})' if exe in found else exe] = uses
    return found


def time_used(url):
    """Processor time so far, thread by thread, of the program that answers."""
    spent = {}
    for f in (f for p in owners(url) for f in glob.glob(f'/proc/{p}/task/*/stat')):
        try: x = open(f).read().rsplit(')', 1)[1].split()
        except OSError: continue
        spent[f] = int(x[11]) + int(x[12])
    return spent


def working_threads(before, after):
    """How many threads did the work between two looks: the busiest one, and any that used at least a quarter as much."""
    used = [n - before.get(f, 0) for f, n in after.items()]
    most = max(used, default=0)
    return sum(4 * u >= most for u in used) if most >= 5 else None  # under a twentieth of a second is too little to tell


def passes_it_on(work, seconds):
    """Did the program that answered do almost none of the work? Then the model runs somewhere else."""
    return seconds >= .25 and work / seconds < .2


def verdict(one, full):
    if one < .35: return 'CRAWLS', f'It crawls. One busy program is enough to cut your model to {one:.0%} of its speed.'
    if full < .2: return 'CRAWLS WHEN FULL', f'One busy program is fine ({one:.0%} of its speed), but with every processor busy it crawls: {full:.0%}.'
    if one < .6: return 'SLOWS', f'It slows down but doesn\'t crawl: {one:.0%} of its speed with one busy program, {full:.0%} with every processor busy.'
    return 'FINE', f'Fine. It keeps {one:.0%} of its speed with one busy program, and {full:.0%} with every processor busy (an even share would be about half).'


def sleeps(settings):
    """Do its threads already sleep while they wait? GOMP_SPINCOUNT wins when both are set."""
    if 'GOMP_SPINCOUNT' in settings: return settings['GOMP_SPINCOUNT'].strip() == '0'
    return settings.get('OMP_WAIT_POLICY', '').strip().lower() == 'passive'


def advice(uses, name, cores, threads=None):
    if threads == 1: return 'What to try: it already works with 1 thread, so fewer is not an option. Close other programs while you use it, or try a smaller model.'
    fewer = max(1, min(threads or cores, cores) - 1)
    less = (f'Give it {many(fewer, "thread")}, then run this again.\n'
            f'  Ollama:     /set parameter num_thread {fewer}     (inside "ollama run")\n'
            f'  llama.cpp and KoboldCpp:  --threads {fewer}')
    start = "$env:OMP_WAIT_POLICY='passive'; llama-server ...     (PowerShell)" if os.name == 'nt' else 'OMP_WAIT_POLICY=passive llama-server ...'
    waiting = ('Restart it with OMP_WAIT_POLICY=passive, then run this again. It has to be set before the program starts.\n'
               f'  llama.cpp:  {start}\n'
               '  Docker:     add  -e OMP_WAIT_POLICY=passive')
    cost = '\nEither change can cost speed when nothing else is running (up to a third in my tests), so compare that line too.'
    awake = [u['settings'] for u in uses.values() if u['library'] == 'GNU OpenMP' and not sleeps(u['settings'])]
    if awake:
        also = '\nTake out GOMP_SPINCOUNT as well, because it overrides this.' if any('GOMP_SPINCOUNT' in s for s in awake) else ''
        return f'What to try: {waiting}{also}\nIf that is not enough: {less}{cost}'
    if uses or name == 'Ollama':  # Ollama's Linux build does not use OpenMP, so the waiting setting is not meant for it
        return f'What to try: {less}{cost}'
    return f"What to try: {less}\nIf it uses GNU OpenMP, as llama.cpp's Linux downloads do, this may work better: {waiting}{cost}"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--url'); p.add_argument('--model'); p.add_argument('--rounds', type=int, default=3); p.add_argument('--words', type=int, default=24)
    p.add_argument('--limit', type=float, default=90, help='seconds allowed for one answer'); p.add_argument('--json', action='store_true')
    a = p.parse_args()
    if a.rounds < 1 or a.words < 4 or a.limit <= 0: p.error('--rounds has to be 1 or more, --words 4 or more, and --limit more than 0')
    url, name = (('' if '://' in a.url else 'http://') + a.url.rstrip('/'), 'the server') if a.url else find_server()
    url = url[:-3] if url.endswith('/v1') else url
    if urllib.parse.urlparse(url).hostname not in ('localhost', '127.0.0.1', '::1'):
        sys.exit('The busy programs run on this computer, so the model has to as well. Use a localhost address.')
    if a.url and is_ollama(url): name = 'Ollama'
    try: names = [m['id'] for m in json.load(get(url + '/v1/models'))['data']] if not a.model else [a.model]; model = pick(names)
    except OSError as e: sys.exit(f'Nothing useful is answering at {url} ({e}).')
    except (ValueError, LookupError, TypeError): sys.exit('That server did not say which models it has. Name one with --model.')
    cores = processors()
    loads = sorted({0, 1, cores // 2 or 1, cores})
    say = (lambda *x: None) if a.json else (lambda *x: print(*x, flush=True))
    say(f'Testing {model} on {name}, {many(cores, "processor")}. This takes a few minutes. Leave the computer alone if you can.')
    try: _, cut, pieces = write_speed(url, model, 4, 300)  # loads the model; not counted
    except SystemExit as e: sys.exit(f'{e}' + ('' if len(names) < 2 else '\nPick another with --model. It has: ' + ', '.join(names[:8])))
    if not pieces: sys.exit('Nothing arrived in five minutes.' if cut else GONE)
    rows, counts, work, alone = [], [], 0, 0
    for r in range(a.rounds):
        for n in random.sample(loads, len(loads)):
            before = time_used(url) if n == 0 else {}
            with Busy(n):
                begin = time.monotonic()
                speed, cut, pieces = write_speed(url, model, a.words, a.limit)
            if n == 0:
                alone += time.monotonic() - begin
                after = time_used(url)
                counts.append(working_threads(before, after))
                if hasattr(os, 'sysconf'): work += sum(t - before.get(f, 0) for f, t in after.items()) / os.sysconf('SC_CLK_TCK')
            if not pieces and not cut: sys.exit(GONE)
            if not pieces and n == 0: sys.exit(f'Nothing arrived in {a.limit:g} seconds with nothing else running. Try a longer --limit or a smaller model.')
            if speed is None: sys.exit('The model stopped after a word or two, so there is nothing to time. Try another model.')
            time.sleep(3 if cut else 0)  # lets the server drop an unfinished answer before the next one
            rows.append({'round': r + 1, 'busy': n, 'tokens_per_second': round(speed, 3), 'cut_short': cut, 'pieces': pieces})
            say(f"  round {r + 1}, {n} busy: " + (f'nothing arrived in {a.limit:g} seconds, counted as one token' if not pieces else f"{speed:.2f} tokens a second{' (stopped at the time limit)' if cut else ''}"))
    at = lambda r, n: next(x['tokens_per_second'] for x in rows if x['round'] == r and x['busy'] == n)
    middle = {n: statistics.median(at(r + 1, n) for r in range(a.rounds)) for n in loads}
    one, full = (statistics.median(at(r + 1, n) / at(r + 1, 0) for r in range(a.rounds)) for n in (1, cores))
    code, words = verdict(one, full)
    uses, counts = what_it_uses(url), [c for c in counts if c]
    threads = statistics.median_low(counts) if counts else None
    relay = ', '.join(uses) if uses and passes_it_on(work, alone) else ''
    if relay: uses, threads = {}, None  # what it found describes the go-between, not the model
    if a.json:
        print(json.dumps({'model': model, 'processors': cores, 'middle_speed': middle, 'kept_with_1_busy': round(one, 3), 'kept_when_full': round(full, 3), 'verdict': code, 'threads': threads, 'uses': uses, 'passed_on_by': relay, 'rows': rows}))
        return
    print('\nBusy programs   Tokens a second')
    for n in loads: print(f'{n:>13}   {middle[n]:.2f}')
    print(f'\n{words}')
    for exe, u in uses.items(): print(f"{exe}: {u['library']}" + (f", {u['settings']}" if u['settings'] else ', no waiting setting'))
    if threads: print(f'It worked with {many(threads, "thread")}. This computer has {many(cores, "processor")} to share.')
    if relay: print(f'{relay} answered, but did almost none of the work. The model may run on your graphics chip, in another program, or on another computer.\n'
                    'If it is another computer, this test says nothing about it. Run it over there.')
    if code.startswith('CRAWLS'): print('\n' + advice(uses, name, cores, threads))


if __name__ == '__main__':
    try: main()
    except KeyboardInterrupt: sys.exit('\nStopped.')
