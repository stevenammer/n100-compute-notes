"""A pretend AI server with known speeds, so the checker's numbers can be checked.   python3 test_busy_check.py"""
import contextlib, http.server, io, json, os, sys, threading, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.dont_write_bytecode = True
import busy_check as b
REAL = '--real-load' in sys.argv  # also start real busy programs for a second
STATE = {'busy': 0, 'speeds': {}, 'mode': 'ok', 'asked': []}

class Pretend(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        out = json.dumps({'data': [{'id': 'pretend-model'}]}).encode(); self.send_response(200); self.send_header('Content-Length', str(len(out))); self.end_headers(); self.wfile.write(out)
    def do_POST(self):
        q = json.loads(self.rfile.read(int(self.headers['Content-Length']))); STATE['asked'].append(q)
        if STATE['mode'] == 'refuse': self.send_response(404); self.end_headers(); self.wfile.write(b'no such model'); return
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

srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Pretend); threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f'http://127.0.0.1:{srv.server_port}'; real, b.Busy = b.Busy, PretendBusy; b.os.cpu_count = lambda: 4
looks, b.what_it_uses = b.what_it_uses, lambda port: {'llama-server': {'library': 'GNU OpenMP', 'settings': {}}}  # so the answer doesn't depend on what this computer is running

def run(speeds, *args, mode='ok', rounds=1):  # only the test about rounds needs three
    STATE.update(busy=0, speeds=speeds, mode=mode, asked=[]); sys.argv = ['busy_check.py', '--url', URL, '--rounds', str(rounds), *args]; out = io.StringIO(); code = None
    with contextlib.redirect_stdout(out):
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
if me: check('it finds the program answering on that address, and only that one', os.getpid() in b.owners(srv.server_port) and list(looks(srv.server_port)) == [me], looks(srv.server_port))
if me: check('nobody answering there: it finds nothing', looks(1) == {})
if REAL:
    import multiprocessing
    with real(2): time.sleep(1); n = sum(p.is_alive() for p in multiprocessing.active_children())
    check('real busy programs start and stop', n == 2 and not multiprocessing.active_children())
print(f'{good} of {checks} right'); sys.exit(good != checks)
