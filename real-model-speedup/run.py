import json, os, subprocess, sys, time, urllib.request, pathlib
os.chdir(pathlib.Path(__file__).parent); H = os.path.expanduser('~')
M = H+'/models/granite-4.1-3b-Q4_K_M.gguf'
VK = H+'/research/model-eval/bin/vk/llama-b13712'; DAILY = H+'/agents/bin/llama/current'
CFG = {'daily': (DAILY, []), 'split': (VK, ['--device', 'Vulkan0']), 'split-ub1024': (VK, ['--device', 'Vulkan0', '-ub', '1024', '-b', '1024'])}
DOCS = {k: open(k).read()[:7000] for k in ('doc1.txt', 'doc2.txt')}
def temp(): return int(open('/sys/class/thermal/thermal_zone4/temp').read())//1000
for order, names in (('fwd', list(CFG)), ('rev', list(CFG)[::-1])):
    for name in names:
        B, extra = CFG[name]
        srv = subprocess.Popen([B+'/llama-server', '-m', M, '-t', '4', '-c', '4096', '-ngl', '0', '-np', '1', '-fa', 'on', '--port', '18767', '--host', '127.0.0.1', '--jinja'] + extra,
                               env=dict(os.environ, LD_LIBRARY_PATH=B), stdout=open(f'{name}-{order}.log', 'w'), stderr=subprocess.STDOUT)
        try:
            for _ in range(300):
                if srv.poll() is not None: raise SystemExit(name+' server exited')
                try: urllib.request.urlopen('http://127.0.0.1:18767/health', timeout=2); break
                except Exception: time.sleep(1)
            def ask(p, n):
                body = {'messages': [{'role': 'user', 'content': p}], 'temperature': 0, 'seed': 1, 'max_tokens': n, 'cache_prompt': False}
                return json.load(urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:18767/v1/chat/completions', json.dumps(body).encode(), {'Content-Type': 'application/json'}), timeout=900))
            ask('Say ok.', 4)
            for d, text in DOCS.items():
                t0 = temp(); a = time.perf_counter(); r = ask('Summarize this document in four short bullets.\n\n'+text, 120); w = time.perf_counter()-a; t = r['timings']
                rec = dict(cfg=name, order=order, doc=d, wall=round(w, 1), in_n=t['prompt_n'], in_s=round(t['prompt_ms']/1000, 1), out_n=t['predicted_n'], out_s=round(t['predicted_ms']/1000, 1), temp=t0, out=r['choices'][0]['message']['content'])
                print(json.dumps(rec), file=open('results.jsonl', 'a'), flush=True)
                print({k: v for k, v in rec.items() if k != 'out'}, flush=True)
        finally:
            srv.terminate(); srv.wait(timeout=30)
        time.sleep(45)
print('DONE')
