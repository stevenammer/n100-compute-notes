"""Harder number test: 24 made-up reports with corrected figures, targets beside results and near-twin numbers (Gemini G7). CPU only.
Each wrong answer is sorted: a number that isn't in the report (a code check can catch it) or the wrong number from the report (it can't)."""
import glob, json, os, random, re, subprocess, sys, time, urllib.request
OUT = '/kaggle/working' if os.path.isdir('/kaggle/working') else '.'
N = int(os.environ.get('N_DOCS', 12)); LIMIT = float(os.environ.get('HOURS', 9)) * 3600; T0 = time.time()
MODELS = [m for m in [
    ('ibm-granite/granite-4.1-3b-GGUF', 'granite-4.1-3b-Q4_K_M.gguf'),
    ('unsloth/Qwen3.5-4B-GGUF', 'Qwen3.5-4B-Q4_K_M.gguf'),
    ('unsloth/Qwen3.5-2B-GGUF', 'Qwen3.5-2B-Q4_K_M.gguf'),
    ('LiquidAI/LFM3-1.7B-GGUF', 'LFM3-1.7B-Q4_K_M.gguf'),
    ('LiquidAI/LFM2.5-2.6B-GGUF', 'LFM2.5-2.6B-Q4_K_M.gguf'),
    ('ggml-org/SmolLM3-3B-GGUF', 'SmolLM3-Q4_K_M.gguf'),
] if not os.environ.get('ONLY') or os.environ['ONLY'] in m[1]]

HERE = [p for p in glob.glob('/kaggle/input/**/reports.json', recursive=True) + ['data/reports.json'] if os.path.exists(p)][0]
DOCS = json.load(open(HERE))[:int(os.environ.get('N_DOCS', 24))]
KEY = {a['id']: a['facts'] for a in json.load(open(os.path.join(os.path.dirname(HERE), 'answers.json')))}
nums = lambda s: [float(x.replace(',', '')) for x in re.findall(r'(?<![\w.])\d[\d,]*(?:\.\d+)?', s)]

def ask(prompt, max_tokens):
    body = {'messages': [{'role': 'user', 'content': prompt}], 'temperature': 0, 'max_tokens': max_tokens, 'chat_template_kwargs': {'enable_thinking': False}}
    a = time.time()
    r = json.load(urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:8099/v1/chat/completions', json.dumps(body).encode(), {'Content-Type': 'application/json'}), timeout=900))
    return re.sub(r'<think>.*?</think>', '', r['choices'][0]['message'].get('content') or '', flags=re.S), round(time.time() - a, 1), r['choices'][0]['finish_reason']

def read_json(s, keys):
    try: d = json.loads(re.search(r'\{.*\}', s, re.S).group(0))
    except Exception: return {}
    if not isinstance(d, dict): return {}
    return {k: v[0] for k in keys if (v := nums(str(d.get(k, '')).replace('$', '')))}

def grade(got, facts, text):
    known, g = set(nums(text)), {'right': 0, 'wrong_from_text': [], 'not_in_text': [], 'blank': []}
    for k, v in facts.items():
        if k not in got: g['blank'].append(k)
        elif abs(got[k] - v) < 1e-9: g['right'] += 1
        else: g['wrong_from_text' if got[k] in known else 'not_in_text'].append([k, got[k], v])
    return g

def binary():
    if os.environ.get('LLAMA_SERVER'): return os.environ['LLAMA_SERVER']
    for rel in json.load(urllib.request.urlopen('https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=30')):
        for x in rel['assets']:
            if re.search(os.environ.get('ASSET', r'bin-ubuntu-x64\.(tar\.gz|zip)$'), x['name']):
                urllib.request.urlretrieve(x['browser_download_url'], '/tmp/' + x['name']); os.makedirs('/tmp/llama', exist_ok=True)
                subprocess.run(['tar', 'xf', '/tmp/' + x['name'], '-C', '/tmp/llama'] if x['name'].endswith('gz') else ['unzip', '-qo', '/tmp/' + x['name'], '-d', '/tmp/llama'], check=True)
                print('llama.cpp', rel['tag_name'], flush=True)
                b = glob.glob('/tmp/llama/**/llama-server', recursive=True)[0]; os.chmod(b, 0o755); return b
    raise SystemExit('no llama.cpp build found')

def main():
    exe = binary(); docs = DOCS; rows = []
    print('cores', os.cpu_count(), 'docs', len(docs), flush=True)
    for repo, name in MODELS:
        if time.time() - T0 > LIMIT: print('SKIPPED for time', name, flush=True); continue
        try:
            path = os.path.join(os.environ.get('MODEL_DIR', '/tmp'), name)
            if not os.path.exists(path): urllib.request.urlretrieve(f'https://huggingface.co/{repo}/resolve/main/{name}', path)
            env = dict(os.environ, LD_LIBRARY_PATH=os.path.dirname(exe) + ':' + os.environ.get('LD_LIBRARY_PATH', ''))
            srv = subprocess.Popen([exe, '-m', path, '--port', '8099', '-c', '8192', '-np', '1', '--jinja', '-t', str(os.cpu_count()), *os.environ.get('LLAMA_ARGS', '').split()], env=env, stdout=open('/tmp/server.log', 'w'), stderr=subprocess.STDOUT)
            try:
                for _ in range(180):
                    try: urllib.request.urlopen('http://127.0.0.1:8099/health', timeout=2); break
                    except Exception:
                        if srv.poll() is not None: raise RuntimeError(open('/tmp/server.log').read()[-600:])
                        time.sleep(1)
                for r in docs:
                    text, facts, qs = r['text'], KEY[r['id']], r['questions']
                    q = 'Return only one JSON object with these keys and plain number values:\n' + '\n'.join(f'- {k}: {v}' for k, v in qs.items())
                    a, s, f = ask(f'{text}\n\n---\n{q}', 300)
                    rows.append({'model': name, 'id': r['id'], 'style': r['style'], 'task': 'all_at_once', **grade(read_json(a, qs), facts, text), 'seconds': s, 'finish': f, 'out': a})
                    got, t, outs = {}, 0.0, []
                    for k, v in qs.items():  # one question at a time, sentence first, so the number has to sit in a real quote
                        a, s, f = ask(f'{text}\n\n---\n{v}\nFirst copy the one sentence that answers this. If a figure was corrected, use the final one. Then on a new line write ANSWER: and the number.', 160)
                        t += s; outs.append(a); m = re.search(r'ANSWER:\D{0,12}(\d[\d,]*(?:\.\d+)?)', a)
                        if m: got[k] = nums(m.group(1))[0]
                    rows.append({'model': name, 'id': r['id'], 'style': r['style'], 'task': 'quote_then_answer', **grade(got, facts, text), 'seconds': round(t, 1), 'finish': 'stop', 'out': outs})
                    json.dump(rows, open(OUT + '/rows.json', 'w'), indent=1)
            finally: srv.terminate(); srv.wait()
            for task in ('all_at_once', 'quote_then_answer'):
                q = [r for r in rows if r['model'] == name and r['task'] == task]
                print('RESULT', name, task, f"right {sum(r['right'] for r in q)}/{6*len(q)}", 'wrong number from the report', sum(len(r['wrong_from_text']) for r in q), 'number not in the report', sum(len(r['not_in_text']) for r in q), 'blank', sum(len(r['blank']) for r in q), 'median_s', sorted(r['seconds'] for r in q)[len(q)//2], flush=True)
            if 'MODEL_DIR' not in os.environ: os.remove(path)
        except Exception as x: print('FAILED', name, repr(x)[:500], flush=True)
main()
