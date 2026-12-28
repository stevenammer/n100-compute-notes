#!/usr/bin/env python3
"""Recomputes the numbers on the front page from the raw files in this repo. Standard library only.

    python3 recount.py

Each line shows what the page says and what the files give. It exits with an error if any of them disagree.
Two pages have their own: `write-once/overall.py` and `cheapest-first/ladder.py`.
It checks arithmetic, not whether the experiments were good. Re-running the timings needs the laptop."""
import collections, csv, json, os, re, statistics as st, sys
os.chdir(os.path.dirname(os.path.abspath(__file__)))
def rows(p): return [json.loads(l) for l in open(p) if l.strip()]
bad = []
def check(page, says, got, low, high=None):
    """`got` is a number or a list of numbers. All of them have to fall between low and high."""
    g = got if isinstance(got, list) else [got]; ok = all(low <= x <= (low if high is None else high) for x in g); bad.append(page) if not ok else None
    print(f"{'ok  ' if ok else 'DIFF'} {page}: {says}\n       files give {', '.join(f'{x:.4g}' for x in g)}")

def same(page, says, got, want, off=0.0):
    """Each file number has to equal the page's number in the same position, give or take `off` for rounding."""
    ok = len(got) == len(want) and all(abs(a - b) <= off for a, b in zip(got, want)); bad.append(page) if not ok else None
    print(f"{'ok  ' if ok else 'DIFF'} {page}: {says}\n       files give {', '.join(f'{x:.4g}' for x in got)}")

# --- real-model-speedup
R = {(r['cfg'], r['order'], r['doc']): r['wall'] for r in rows('real-model-speedup/results.jsonl')}
check('real-model-speedup', 'long documents take 40 to 44% less time than the older daily build', [100 * (1 - R['split', o, d] / R['daily', o, d]) for o in ('fwd', 'rev') for d in ('doc1.txt', 'doc2.txt')], 39.5, 44.5)
C = {r['doc']: r['wall'] for r in rows('real-model-speedup/control.jsonl')}
check('real-model-speedup', 'about 30% less than the same build with graphics off', [100 * (1 - R['split', 'fwd', d] / C[d]) for d in C], 29, 30.5)
S = collections.defaultdict(list); [S[r['run']].append(r) for r in rows('real-model-speedup/short-chores/rows.jsonl')]
total = {k: sum(r['seconds'] for r in v) for k, v in S.items()}; passed = {k: sum(r['ok'] for r in v) for k, v in S.items()}
check('real-model-speedup', 'short chores: 39 of 40 every time', [passed[k] for k in S if k.startswith('short')], 39)
check('real-model-speedup', 'short chores: about 14% faster than the clean older run', 100 * (1 - st.mean([total['short-new-1'], total['short-new-2']]) / total['short-old-2']), 13.5, 15)
same('real-model-speedup', 'Q4_0 file: 38 of 40 chores, against 39', [passed['q40-split'], passed['q4km-split']], [38, 39])
same('real-model-speedup', 'Q4_0 file: chores took 483 s, against 434', [total['q40-split'], total['q4km-split']], [483, 434], .6)
Q = {(r['format'], r['order'], r['read_tokens']): r['total_s'] for r in rows('real-model-speedup/short-chores/file-format-long-documents.jsonl')}
check('real-model-speedup', 'Q4_0 file: long documents take 9 to 12% less time', [100 * (1 - Q['Q4_0', o, n] / Q['Q4_K_M', o, n]) for o in ('forward', 'reverse') for n in (1615, 2499)], 8.5, 12.4)
F = rows('real-model-speedup/four-models.jsonl'); models = sorted({r['model'] for r in F}); mid = lambda m, e, key, size=None: st.median(r[key] for r in F if r['model'] == m and r['engine'] == e and size in (None, r['size']))
check('real-model-speedup', 'four more models: reading 2.6 to 3 times faster', [mid(m, 'old', 'read_s', 'long') / mid(m, 'new', 'read_s', 'long') for m in models], 2.6, 3.05)
check('real-model-speedup', 'four more models: writing 13 to 31% slower', [100 * (1 - mid(m, 'new', 'write_per_s') / mid(m, 'old', 'write_per_s')) for m in models], 12.5, 31.5)
check('real-model-speedup', 'four more models: the hidden code was missing from 15 of 32 answers', sum(not r['found_code'] for r in F), 15)
P = rows('real-model-speedup/playback-requests.jsonl'); play = {e: sum(r['read_tokens'] / mid(r['model'], e, 'read_per_s', 'long') + r['write_tokens'] / mid(r['model'], e, 'write_per_s') for r in P) / 60 for e in ('old', 'new')}
same('real-model-speedup', '26 past requests: 378 minutes becomes 221 (a calculation)', [play['old'], play['new']], [378, 221], .5)

# --- gpu-split
def bench(path):
    out, name = collections.defaultdict(list), None
    for l in open(path):
        if l.startswith('=='): name = l.split()[1]
        elif (m := re.search(r'(pp512|tg128) \|\s*([\d.]+)', l)): out[name, m[1]].append(float(m[2]))
    return out
A, B = bench('gpu-split/gpu-vs-cpu.log'), bench('gpu-split/hybrid.log'); cpu = {t: A['cpu', t] + B['cpu', t] for t in ('pp512', 'tg128')}
same('gpu-split', 'reading 37 to 67% faster, depending on which runs you pair', [100 * (f(B['hybrid', 'pp512']) / g(cpu['pp512']) - 1) for f, g in ((min, max), (max, min))], [37, 67], .5)
same('gpu-split', 'writing no slower: 6.48 to 6.80 split, 6.45 to 6.52 on the processor', [min(B['hybrid', 'tg128']), max(B['hybrid', 'tg128']), min(cpu['tg128']), max(cpu['tg128'])], [6.48, 6.80, 6.45, 6.52], .005)
G = collections.defaultdict(dict); [G[r['run']].update({r['id']: r}) for r in rows('gpu-split/chores.jsonl')]
same('gpu-split', '40 chores: 38 passed on the processor, 39 split', [sum(r['ok'] for r in G[k].values()) for k in ('granite-cpu', 'granite-split')], [38, 39])
same('gpu-split', '40 chores: 594 s on the processor, 654 s split', [sum(r['seconds'] for r in G[k].values()) for k in ('granite-cpu', 'granite-split')], [594, 654], .6)
check('gpu-split', '34 of 40 answers word for word the same', sum(G['granite-cpu'][i]['answer_sha'] == G['granite-split'][i]['answer_sha'] for i in G['granite-cpu']), 34)

# --- q4-dot-kernel
def pin(name):
    T = collections.defaultdict(list); [T[r['kernel']].append(float(r['seconds'])) for r in csv.DictReader(open(f'q4-dot-kernel/output/pin_{name}.csv'))]
    a = sorted(st.median(v) for v in T.values()); return a[1] / a[0]
check('q4-dot-kernel', 'one method 1.23 to 1.34 times faster than the next best', [pin(f'{n}_{i}') for n in ('large', 'small') for i in (1, 2, 3)], 1.225, 1.345)
K = collections.defaultdict(list); [K[r['rows'], r['kernel']].append(float(r['us_per_call'])) for r in csv.DictReader(open('q4-dot-kernel/faster/trials.csv')) if r['threads'] == '1']
fast = lambda n, names: [st.median(K[n, 'vnni_precomputed']) / st.median(K[n, k]) for k in names]
check('q4-dot-kernel/faster', 'small matrix: 2.3 to 2.7 times faster, one core', fast('2048', ('expand4', 'pack4', 'tile4', 'row', 'row_late', 'late4', 'prefetch4')), 2.3, 2.7)
check('q4-dot-kernel/faster', 'large matrix: 1.7 to 1.8 times faster, one core', fast('8192', ('pack4', 'tile4', 'row', 'row_late', 'late4', 'prefetch4')), 1.65, 1.8)

# --- kv-cache-and-threads
T = {(r['n_threads'], bool(r['n_prompt'])): r['avg_ts'] for r in rows('kv-cache-and-threads/threads.jsonl')}
same('kv-cache-and-threads', '4 threads beat 3 by 6% reading and 3% writing', [100 * (T[4, k] / T[3, k] - 1) for k in (True, False)], [6, 3], .5)
def deep(path, reading): return next(r['avg_ts'] for r in rows(path) if r['n_depth'] == 2048 and bool(r['n_prompt']) == reading)
V = 'kv-cache-and-threads/'; read = {k: deep(V + f'kv_{k}.jsonl', True) for k in ('f16_f16', 'q8_0_q8_0', 'q8_0_q4_0', 'q4_0_q4_0')}
check('kv-cache-and-threads', 'at 2048 tokens deep, f16 read the prompt fastest', max(v for k, v in read.items() if k != 'f16_f16') / read['f16_f16'], 0, .999)
ratio = [100 * (deep(V + a + 'q8_0_q8_0.jsonl', False) / deep(V + a + 'f16_f16.jsonl', False) - 1) for a in ('kv_', 'recheck/r1_', 'recheck/r2_')]
same('kv-cache-and-threads', 'q8_0 wrote 12% faster in one round, 4% slower in the next, 14% faster in the last', ratio, [12, -4, 14], .5)

# --- ngram-drafting
N = collections.defaultdict(float)
for r in json.load(open('ngram-drafting/rows.json')): N[r['cfg'], r['kind']] += r['wall']
same('ngram-drafting', 'four copy-heavy jobs: 228 s without drafting, 394 and 393 s with it', [N['none', 'repetitive'], N['ngram-simple', 'repetitive'], N['ngram-mod', 'repetitive']], [228, 394, 393], .5)
check('ngram-drafting', 'the free-writing jobs, where nothing was drafted, were also 11 to 12% slower', 100 * (N['ngram-simple', 'novel'] / N['none', 'novel'] - 1), 11, 12)

# --- validation-cache
W = json.load(open('validation-cache/rows.json')); w = {(r['check'], r['repeats']): r for r in W}
same('validation-cache', 'at 40 repeats in 132: saves 34%, or 30% when each check is a new process', [w['in-process', .25]['saved_pct'], w['new process', .25]['saved_pct']], [34, 30], .5)
check('validation-cache', 'nothing saved at zero repeats', [w[c, 0]['saved_pct'] for c in ('in-process', 'new process')], -1.5, .5)
check('validation-cache', 'no wrong answers keyed by content', [r['wrong_exact'] for r in W], 0)
check('validation-cache', '12 wrong answers keyed by file name: all 12 files I changed', [r['wrong_namekey'] for r in W], 12)

# --- local-model-chores
L = collections.defaultdict(list); [L[r['label']].append(r) for f in ('results.jsonl', 'results_room.jsonl') for r in rows('local-model-chores/' + f)]
table = {'granite-3b': 38, 'lfm25-2.6b-room': 37, 'lfm25-8b-room': 36, 'gemma-e2b': 34, 'lfm3-q4km': 33, 'lfm3-qad': 32, 'qwen-2b': 31, 'qwen-0.8b': 21}
for k, v in table.items(): check('local-model-chores', f'{k}: {v} of 40', sum(r['ok'] for r in L[k]), v)
wall = {k: sum(r['wall'] for r in v) for k, v in L.items()}
check('local-model-chores', 'drafting made LFM3 slower in both orders', [wall[f'spec-{d}-{o}'] / wall[f'spec-plain-{o}'] for d in ('dflash2', 'dspark') for o in ('fwd', 'rev')], 1.2, 1.45)
D = collections.defaultdict(list); [D[r['model'].split('-Q4')[0], r['task']].append(r) for r in rows('local-model-chores/hard-numbers/rows.jsonl')]
hard = {'Qwen3.5-4B': (144, 142), 'SmolLM3': (144, 141), 'granite-4.1-3b': (143, 139), 'Qwen3.5-2B': (143, 125), 'LFM3-1.7B': (142, 99), 'LFM2.5-2.6B': (0, 0)}
for m, v in hard.items():
    for t, want in zip(('all_at_once', 'quote_then_answer'), v): check('local-model-chores/HARD_NUMBERS', f"{m}, {t.replace('_', ' ')}: {want} of 144", sum(r['right'] for r in D[m, t]), want)

# --- small-gui-models
H = collections.defaultdict(list); [H[r['run']].append(r) for r in rows('small-gui-models/more-runs/rows.jsonl')]; first = json.load(open('small-gui-models/click-test-rows.json'))
app = json.load(open('small-gui-models/app-ui-venus-7b.json')); fixed = json.load(open('small-gui-models/pages-v2-sico-4b.json'))
check('small-gui-models', 'UI-Venus 7B: 80 of 83 on one app', sum(r['ok'] for r in app), 80)
same('small-gui-models', 'Sico 0.8B, 2B, 4B on the same app: 47, 42, 65 of 83', [sum(r['ok'] for r in H[f'sico-{k}-app-83']) for k in ('0.8b', '2b', '4b')], [47, 42, 65])
same('small-gui-models', '40 general clicks, first run: Sico 4B 35, UI-Venus 34', [sum(x[1] for x in next(v for k, v in first.items() if m in k)) for m in ('Sico', 'Venus')], [35, 34])
check('small-gui-models', '40 general clicks, second run: 35 each', [sum(r['ok'] for r in H[k]) for k in ('venus-7b-pages-second-run', 'sico-4b-pages-second-run')], 35)
check('small-gui-models', 'corrected 40 clicks: Sico 4B 38', sum(r['ok'] for r in fixed), 38)
check('small-gui-models', 'on the 40 clicks UI-Venus is about 7 times slower (66 s against 9)', st.median(r['seconds'] for r in H['venus-7b-pages-second-run']) / st.median(r['seconds'] for r in H['sico-4b-pages-second-run']), 7, 7.9)
same('small-gui-models', 'without a graphics card: 13 and 15 of 15', [sum(r['ok'] for r in H[f'sico-{k}-cpu-only-15']) for k in ('0.8b', '2b')], [13, 15])
same('small-gui-models', 'on the app, UI-Venus took 67 s a tap and Sico 4B 47', [st.median(r['seconds'] for r in app), st.median(r['seconds'] for r in H['sico-4b-app-83'])], [67, 47], .6)

print(f"\n{len(bad)} of the page's numbers don't match the files: {', '.join(sorted(set(bad)))}" if bad else "\nEvery number checked here matches its raw file.")
sys.exit(bool(bad))
