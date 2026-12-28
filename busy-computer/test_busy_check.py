"""A pretend AI server with known speeds, so the checker's numbers can be checked.   python3 test_busy_check.py"""
import contextlib, http.server, io, json, multiprocessing, os, signal, subprocess, sys, threading, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.dont_write_bytecode = True
import busy_check as b
REAL = '--real-load' in sys.argv  # also start real busy programs for a second
STATE = {'busy': 0, 'speeds': {}, 'mode': 'ok', 'asked': []}
ELSEWHERE = []  # what reached the second server, which stands in for another computer

class Pretend(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        out = json.dumps({'data': [{'id': 'pretend-model'}]}).encode(); self.send_response(200); self.send_header('Content-Length', str(len(out))); self.end_headers(); self.wfile.write(out)
    def do_POST(self):
        q = json.loads(self.rfile.read(int(self.headers['Content-Length']))); STATE['asked'].append(q)
        if STATE['mode'] == 'refuse': self.send_response(404); self.end_headers(); self.wfile.write(b'no such model'); return
        if STATE['mode'] == 'redirect': self.send_response(302); self.send_header('Location', AWAY + '/v1/models'); self.end_headers(); return
        if STATE['mode'] == 'dies' or STATE['mode'] == 'dies later' and STATE['busy']: self.close_connection = True; self.connection.close(); return
        if STATE['mode'] == 'silent' and len(STATE['asked']) > 1 and not STATE['busy'] or STATE['mode'] == 'silent when busy' and STATE['busy']: time.sleep(1.5); return
        self.send_response(200); self.end_headers(); n = 2 if STATE['mode'] == 'short' else q['max_tokens']; gap = 1 / STATE['speeds'].get(STATE['busy'], 50)
        lumps = [list(range(n))[:9]] + [list(range(n))[i:i + 3] for i in range(9, n, 3)] if STATE['mode'] == 'lumps' else [[i] for i in range(n)]
        try:
            self.wfile.write(b'data: {"choices":[{"delta":{"role":"assistant","content":""}}]}\n\n'); time.sleep(.05)  # opening line and reading time: neither may count
            for k, lump in enumerate(lumps):
                if k: time.sleep(gap * len(lump))
                kind = 'reasoning_content' if STATE['mode'] == 'thinks' else 'content'
                self.wfile.write(b'data: ' + json.dumps({'choices': [{'delta': {kind: ''.join(f'w{i:02d} ' for i in lump)}}]}).encode() + b'\n\n'); self.wfile.flush()
            self.wfile.write(b'data: ' + json.dumps({'choices': [], 'usage': {'completion_tokens': n}}).encode() + b'\n\ndata: [DONE]\n\n')
        except (BrokenPipeError, ConnectionResetError): pass

class PretendBusy:  # no real load, so the test takes seconds and doesn't heat anything
    def __init__(self, n): self.n = n
    def __enter__(self): STATE['busy'] = self.n
    def __exit__(self, *_): STATE['busy'] = 0

class Away(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self): ELSEWHERE.append(self.path); self.send_response(200); self.end_headers(); self.wfile.write(b'{"data": [{"id": "someone-elses-model"}]}')
    do_POST = do_GET

def serve(handler): s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler); s.handle_error = lambda *a: None; threading.Thread(target=s.serve_forever, daemon=True).start(); return s
srv, away = serve(Pretend), serve(Away); AWAY = f'http://127.0.0.1:{away.server_port}'
URL = f'http://127.0.0.1:{srv.server_port}'; real, b.Busy = b.Busy, PretendBusy; b.processors = lambda: 4
looks, b.what_it_uses = b.what_it_uses, lambda url: {'llama-server': {'library': 'GNU OpenMP', 'settings': {}}}  # so the answer doesn't depend on what this computer is running

def run(speeds, *args, mode='ok', rounds=1):  # only the test about rounds needs three
    STATE.update(busy=0, speeds=speeds, mode=mode, asked=[]); sys.argv = ['busy_check.py', '--url', URL, '--rounds', str(rounds), *args]; out = io.StringIO(); code = None
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try: b.main()
        except SystemExit as e: code = str(e.code)
    return out.getvalue(), code

good = 0; checks = 0
def check(name, ok, seen=''):
    global good, checks; checks += 1; good += bool(ok); print(('ok   ' if ok else 'WRONG'), name, '' if ok else seen)

# the pretend server runs at hundreds of tokens a second, so the whole test takes seconds
d = json.loads(run({0: 200, 1: 20, 2: 15, 4: 10}, '--json', rounds=3)[0]); check('a model that drops to a tenth is called a crawl', d['verdict'] == 'CRAWLS' and .07 < d['kept_with_1_busy'] < .14 and .03 < d['kept_when_full'] < .08, d)
check('the speed is right to within 15 percent', abs(d['middle_speed']['0'] / 200 - 1) < .15 and abs(d['middle_speed']['1'] / 20 - 1) < .15, d['middle_speed'])
e = json.loads(run({0: 200, 1: 20, 2: 15, 4: 10}, '--json', mode='lumps')[0]); check('a server that sends words in lumps gets the same speeds', all(abs(e['middle_speed'][k] / v - 1) < .15 for k, v in (('0', 200), ('1', 20), ('4', 10))), e['middle_speed'])
check('every load is timed in every round', sorted((r['round'], r['busy']) for r in d['rows']) == [(r, n) for r in (1, 2, 3) for n in (0, 1, 2, 4)], d['rows'])
d = json.loads(run({0: 200, 1: 170, 2: 120, 4: 100}, '--json')[0]); check('a healthy model is called fine', d['verdict'] == 'FINE', d)
d = json.loads(run({0: 200, 1: 90, 2: 70, 4: 60}, '--json')[0]); check('half speed is slow, not a crawl', d['verdict'] == 'SLOWS', d)
d = json.loads(run({0: 200, 1: 180, 2: 150, 4: 12}, '--json')[0]); check('fine with one, crawling when full, is its own answer', d['verdict'] == 'CRAWLS WHEN FULL', d)
d = json.loads(run({0: 200, 1: 20, 2: 15, 4: 10}, '--json', mode='thinks')[0]); check('thinking words count too', d['verdict'] == 'CRAWLS', d)
d = json.loads(run({0: 200, 1: 4, 2: 4, 4: 4}, '--json', '--limit', '1')[0]); check('an answer cut off at the limit still counts, and says so', d['verdict'] == 'CRAWLS' and all(r['cut_short'] == (r['busy'] > 0) for r in d['rows']), d['rows'])
out, _ = run({0: 200, 1: 20, 2: 15, 4: 10}); check('the plain report says what to try', 'crawls' in out and 'OMP_WAIT_POLICY=passive' in out, out)
out, _ = run({0: 200, 1: 170, 2: 120, 4: 100}); check('a healthy report suggests nothing', 'What to try' not in out and 'Fine' in out, out)
A = lambda lib, name='the server', **s: b.advice({'llama-server': {'library': lib, 'settings': s}} if lib else {}, name, 4)
check('GNU OpenMP: the waiting setting comes first', A('GNU OpenMP').index('OMP_WAIT_POLICY') < A('GNU OpenMP').index('num_thread'))
check('already set: only fewer threads', 'OMP_WAIT_POLICY' not in A('GNU OpenMP', OMP_WAIT_POLICY='passive') and '--threads 3' in A('GNU OpenMP', OMP_WAIT_POLICY='passive'))
check('no OpenMP, or Ollama: the waiting setting is not suggested', 'OMP_WAIT_POLICY' not in A('no separate OpenMP library') + A('LLVM or Intel OpenMP') + A('', 'Ollama'))
check('unknown: both, and it says when each fits', all(w in A('') for w in ('OMP_WAIT_POLICY', '--threads 3', 'If it uses GNU OpenMP')))
_, code = run({}, mode='refuse'); check('a refusal is passed on', code and '404' in code and 'no such model' in code, code)
_, code = run({}, mode='short'); check('too short an answer is not timed', code and 'nothing to time' in code, code)
sys.argv = ['x', '--url', 'http://example.com']
try: b.main(); code = ''
except SystemExit as e: code = str(e.code)
check('it refuses to talk to another computer', 'localhost' in code, code)
run({0: 200, 1: 170, 2: 120, 4: 100}, '--json'); check('the note it sends is the made-up one', all('blue van' in q['messages'][0]['content'] and len(q['messages']) == 1 for q in STATE['asked']))
me = os.path.basename(os.readlink('/proc/self/exe')) if os.path.exists('/proc/self/exe') else None
if me: check('it finds the program answering on that address, and only that one', os.getpid() in b.owners(URL) and list(looks(URL)) == [me], looks(URL))
if me: check('nobody answering there: it finds nothing', looks('http://127.0.0.1:1') == {})

# The rest are bugs someone found by using it as a stranger.
def tool(code, *args, **k): return subprocess.Popen([sys.executable, '-B', '-c', f'import sys; sys.path.insert(0, {os.path.dirname(os.path.abspath(__file__))!r})\nimport busy_check as b, multiprocessing, os, time\n{code}', *map(str, args)], stdout=subprocess.PIPE, text=True, **k)
def running(p):
    try: return open(f'/proc/{p}/stat').read().rsplit(')', 1)[1].split()[0] != 'Z'
    except OSError: return False

out, code = run({0: 200, 1: 170, 2: 120, 4: 100}, mode='redirect'); check('it does not follow a redirect to another computer', code and '302' in code and not ELSEWHERE, (code, ELSEWHERE))
said = tool("print(b.get(sys.argv[1] + '/v1/models').read().decode())", URL, env={**os.environ, 'http_proxy': AWAY, 'HTTP_PROXY': AWAY, 'no_proxy': '', 'NO_PROXY': ''}).communicate()[0]; check('it does not send the question through a proxy', 'pretend-model' in said and not ELSEWHERE, (said, ELSEWHERE))
_, code = run({}, '--limit', '1', mode='silent'); check('nothing arriving with nothing else running is not a speed', code and 'Nothing arrived in 1 seconds' in code, code)
out, code = run({0: 200}, '--limit', '1', mode='silent when busy'); check('nothing arriving beside a busy program is said in words', code is None and out.count('nothing arrived in 1 seconds, counted as one token') == 3 and 'crawls' in out, (out, code))
_, code = run({}, mode='dies'); check('a dead server is not blamed on the model', code and 'Is it still running?' in code and 'another model' not in code, code)
_, code = run({0: 200}, mode='dies later'); check('nor one that dies partway', code and 'Is it still running?' in code and 'another model' not in code, code)
check('threads told to keep spinning get the waiting setting too', all('OMP_WAIT_POLICY=passive' in A('GNU OpenMP', **s) for s in ({'OMP_WAIT_POLICY': 'active'}, {'GOMP_SPINCOUNT': '300000'}, {'GOMP_SPINCOUNT': '300000', 'OMP_WAIT_POLICY': 'passive'})))
check('and hear about the setting that would override it', 'Take out GOMP_SPINCOUNT' in A('GNU OpenMP', GOMP_SPINCOUNT='300000') and 'Take out' not in A('GNU OpenMP') + A('GNU OpenMP', OMP_WAIT_POLICY='active'))
check('threads that already sleep do not', 'OMP_WAIT_POLICY' not in A('GNU OpenMP', GOMP_SPINCOUNT='0') + A('GNU OpenMP', OMP_WAIT_POLICY=' PASSIVE '))
check('it says a fix can cost speed', all('cost speed when nothing else is running' in x for x in (A(''), A('GNU OpenMP'), A('no separate OpenMP library'), A('', 'Ollama'))))
uses = {'llama-server': {'library': 'GNU OpenMP', 'settings': {}}}; check('fewer threads means fewer than it uses now', '--threads 1' in b.advice(uses, 'x', 4, 2) and '--threads 3' in b.advice(uses, 'x', 4, 9) and '--threads 3' in b.advice(uses, 'x', 4, None))
check('it counts the threads that did the work', b.working_threads({'a': 0, 'b': 7, 'e': 90}, {'a': 100, 'b': 102, 'c': 90, 'd': 26, 'e': 101, 'f': 2}) == 4)
check('and does not guess from almost nothing', b.working_threads({}, {'a': 4, 'b': 1}) is None and b.working_threads({}, {}) is None)
port = URL.split('//')[1]; sys.argv = ['x', '--url', port, '--rounds', '1', '--json']; STATE.update(mode='ok', speeds={0: 200, 1: 170, 2: 120, 4: 100}); out = io.StringIO()
with contextlib.redirect_stdout(out): b.main()
check('an address without http:// works', json.loads(out.getvalue())['verdict'] == 'FINE', out.getvalue())
out, code = run({}, '--rounds', '0'); check('zero rounds gets an answer, not a crash', code == '2' and '--rounds has to be 1 or more' in out, (out, code))
sys.argv = ['x', '--url', 'http://127.0.0.1:1']
try: b.main(); code = ''
except SystemExit as e: code = str(e.code)
check('no server at that address: it says so', 'Nothing useful is answering' in code, code)
if me:
    check('it counts the processors it may use, not all of them', tool('os.sched_setaffinity(0, {min(os.sched_getaffinity(0))}); print(b.processors())').communicate()[0].strip() == '1')
    # it lets go of its parent first, because everything the real server started does count as the server
    other = int(tool("import socket\nif os.fork(): os._exit(0)\ns = socket.socket(); s.bind(('127.0.0.2', int(sys.argv[1]))); s.listen(); print(os.getpid(), flush=True); time.sleep(60)", srv.server_port).stdout.readline())
    mine = b.owners(URL); check('a program on another address with the same port is not the one answering', running(other) and os.getpid() in mine and other not in mine, (other, mine)); os.kill(other, signal.SIGKILL)
    for how in multiprocessing.get_all_start_methods():  # Python 3.14 starts programs a different way, so try them all
        p = tool('multiprocessing.set_start_method(sys.argv[1])\nwith b.Busy(2):\n    print(*[c.pid for c in multiprocessing.active_children()], flush=True); time.sleep(60)', how); jobs = [int(x) for x in p.stdout.readline().split()]
        try:
            began = len(jobs) == 2 and all(map(running, jobs)); p.kill(); p.wait(); end = time.time() + 5
            while any(map(running, jobs)) and time.time() < end: time.sleep(.05)
            check(f'killed outright, it leaves no busy programs behind ({how})', began and not any(map(running, jobs)), [j for j in jobs if running(j)])
        finally:
            for j in filter(running, jobs): os.kill(j, signal.SIGKILL)
if REAL:
    with real(2): time.sleep(1); n = sum(p.is_alive() for p in multiprocessing.active_children())
    check('real busy programs start and stop', n == 2 and not multiprocessing.active_children())
print(f'{good} of {checks} right'); sys.exit(good != checks)
