"""Follow-up for run.py. Only main starts servers. See REVIEW.md for comparisons."""
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import time
import urllib.request

ROOT = Path(__file__).resolve().parent
H = Path.home()
M = H / 'models/granite-4.1-3b-Q4_K_M.gguf'
VK = H / 'research/model-eval/bin/vk/llama-b13712'
DAILY = (H / 'agents/bin/llama/current').resolve()
CPU = ['--device', 'none']
GPU = ['--device', 'Vulkan0']
CFG = {
    'daily': (DAILY, [], False),
    'newcpu': (VK, CPU, False),
    'split': (VK, GPU, False),
    'split-tb2': (VK, GPU + ['-tb', '2'], False),
    'newcpu-cache': (VK, CPU, True),
    'split-cache': (VK, GPU, True),
}
DOCS = ('doc1.txt', 'doc2.txt')
HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def schedule():
    # Cross both factors. Each configuration occupies mirrored positions twice.
    for block, (order, docs) in enumerate([
        ('fwd', DOCS), ('rev', DOCS), ('rev', DOCS[::-1]), ('fwd', DOCS[::-1])
    ], 1):
        for name in (list(CFG) if order == 'fwd' else list(reversed(CFG))):
            yield block, order, name, docs


def temp():
    try:
        return int(Path('/sys/class/thermal/thermal_zone4/temp').read_text()) / 1000
    except (OSError, ValueError):
        return None


def ready(srv, url):
    deadline = time.monotonic() + 300
    while time.monotonic() < deadline:
        if srv.poll() is not None:
            raise RuntimeError(f'server exited with {srv.returncode}')
        try:
            with HTTP.open(url + '/health', timeout=2) as response:
                if json.load(response).get('status') == 'ok':
                    return
        except (OSError, ValueError):
            pass
        time.sleep(1)
    raise TimeoutError('server never became ready')


def ask(url, prompt, n, cache=False):
    body = {'messages': [{'role': 'user', 'content': prompt}], 'temperature': 0,
            'seed': 1, 'max_tokens': n, 'cache_prompt': cache}
    req = urllib.request.Request(url + '/v1/chat/completions', json.dumps(body).encode(),
                                 {'Content-Type': 'application/json'})
    with HTTP.open(req, timeout=900) as response:
        return json.load(response)


def record(file, row):
    print(json.dumps(row), file=file, flush=True)
    print({k: v for k, v in row.items() if k not in ('out', 'cmd')}, flush=True)


def trial(file, meta, docs, texts):
    build, extra, cache = CFG[meta['cfg']]
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    url = f'http://127.0.0.1:{port}'
    cmd = [str(build / 'llama-server'), '-m', str(M), '-t', '4', '-c', '4096',
           '-ngl', '0', '-np', '1', '-fa', 'on', '--port', str(port),
           '--host', '127.0.0.1', '--jinja'] + extra
    meta.update(cmd=cmd, cache_prompt=cache)
    with (ROOT / meta['log']).open('x') as log:
        srv = subprocess.Popen(cmd, env=dict(os.environ, LD_LIBRARY_PATH=str(build)),
                               stdout=log, stderr=subprocess.STDOUT)
        try:
            ready(srv, url)
            ask(url, 'Say ok.', 4)
            for doc in docs:
                prompt = 'Summarize this document in four short bullets.\n\n' + texts[doc]
                meta.update(doc=doc, prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest())
                for phase in (('prime', 'repeat') if cache else ('uncached',)):
                    meta.update(phase=phase, temp=temp())
                    start = time.perf_counter()
                    r = ask(url, prompt, 120, cache)
                    wall = time.perf_counter() - start
                    t, choice = r['timings'], r['choices'][0]
                    record(file, dict(meta, wall=round(wall, 4), temp_end=temp(),
                                      in_n=t['prompt_n'], in_s=t['prompt_ms']/1000,
                                      out_n=t['predicted_n'], out_s=t['predicted_ms']/1000,
                                      cache_n=t.get('cache_n'), usage=r.get('usage'),
                                      finish=choice.get('finish_reason'),
                                      out=choice['message']['content']))
        finally:
            srv.terminate()
            try:
                srv.wait(timeout=30)
            except subprocess.TimeoutExpired:
                srv.kill()
                srv.wait()


def main():
    source = ROOT if any((ROOT / d).exists() for d in DOCS) else ROOT.parent
    texts = {d: (source / d).read_text(encoding='utf-8')[:7000] for d in DOCS}
    for path in (M, DAILY / 'llama-server', VK / 'llama-server'):
        if not path.is_file():
            raise FileNotFoundError(path)
    run = time.time_ns()
    failed = False
    with (ROOT / 'next.jsonl').open('a') as file:
        for block, order, name, docs in schedule():
            meta = dict(run=run, block=block, order=order, cfg=name, doc_order=docs,
                        log=f'next-{run}-{block}-{name}.log')
            try:
                trial(file, meta, docs, texts)
            except Exception as exc:
                record(file, dict(meta, error=repr(exc)))
                failed = True
            time.sleep(45)
    if failed:
        raise SystemExit('Incomplete trials, see next.jsonl and server logs')
    print('DONE')


if __name__ == '__main__':
    main()
