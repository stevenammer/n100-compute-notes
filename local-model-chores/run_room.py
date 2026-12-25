#!/usr/bin/env python3
"""python3 run.py <label> <model.gguf> [extra llama-server args]. Appends to results.jsonl."""
import json, os, subprocess, sys, time, urllib.request, pathlib
os.chdir(pathlib.Path(__file__).parent); sys.path.insert(0, '.')
from tasks import T
label, model, extra = sys.argv[1], sys.argv[2], sys.argv[3:]
B = 'bin/llama-b13712'; U = 'http://127.0.0.1:18766'
srv = subprocess.Popen([B+'/llama-server', '-m', os.path.expanduser(model), '-t', '4', '-c', '8192', '-ngl', '0', '-np', '1', '--port', '18766', '--host', '127.0.0.1', '--jinja', '--reasoning', 'off'] + extra,
                       env=dict(os.environ, LD_LIBRARY_PATH=B), stdout=open(f'logs/{label}.log', 'w'), stderr=subprocess.STDOUT)
try:
    for _ in range(300):
        if srv.poll() is not None: sys.exit(f'{label}: server exited, see logs')
        try: urllib.request.urlopen(U + '/health', timeout=2); break
        except Exception: time.sleep(1)
    def ask(prompt, n):
        body = {'messages': [{'role': 'user', 'content': prompt}], 'temperature': 0, 'seed': 1, 'max_tokens': n, 'cache_prompt': False}
        return json.load(urllib.request.urlopen(urllib.request.Request(U + '/v1/chat/completions', json.dumps(body).encode(), {'Content-Type': 'application/json'}), timeout=900))
    ask('Say ok.', 8)
    for t in T:
        a = time.perf_counter(); r = ask(t['prompt'], t['n'] + 2000); wall = time.perf_counter() - a
        out = r['choices'][0]['message'].get('content') or ''; tm = r.get('timings', {})
        rec = dict(label=label, id=t['id'], fam=t['fam'], ok=bool(t['grade'](out)), wall=round(wall, 3), n=tm.get('predicted_n'), draft=tm.get('draft_n'), acc=tm.get('draft_n_accepted'), out=out)
        print(json.dumps(rec), file=open('results_room.jsonl', 'a'))
    hwm = [l.split()[1] for l in open(f'/proc/{srv.pid}/status') if l.startswith('VmHWM')][0]
    print(json.dumps(dict(label=label, peak_kb=int(hwm))), file=open('peaks_room.jsonl', 'a'))
    R = [json.loads(l) for l in open('results_room.jsonl')]; R = [r for r in R if r['label'] == label]
    print(label, sum(r['ok'] for r in R), '/', len(R), 'sec', round(sum(r['wall'] for r in R)), 'peakGB', round(int(hwm)/1048576, 2), flush=True)
finally:
    srv.terminate(); srv.wait(timeout=30)
