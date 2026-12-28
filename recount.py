#!/usr/bin/env python3
"""Reads the numbers off the pages, works them out again from the raw files here, and compares the two.

    python3 recount.py

The numbers come from the pages, not from this script, so changing one on a page breaks the check. So does changing the raw data,
unless the change is too small to move the rounded number (most timings here are medians).
Every number in the front page's table is either checked or listed under "can't be checked from here". A new number that is neither is an error.
Column headings have to stay in the order the checks use. Verdicts ("slower", "too close to call") are worked out from the files where they can be.
Where they can't, only the wording is checked, and the script lists them at the end.
Every page is also fingerprinted in pages.sha256, so any edit at all fails until someone reads it again and runs `python3 recount.py --lock`.
That part only shows that a page changed, not that it's wrong.
It checks arithmetic, not whether the experiments were good. Re-running the timings needs the laptop. Standard library only."""
import collections, csv, glob, hashlib, itertools, json, math, os, re, statistics as st, subprocess, sys
os.chdir(os.path.dirname(os.path.abspath(__file__)))
FRONT = 'README.md'
NUM = r'-?\d[\d,]*(?:\.\d+)?'
bad, seen, count, pages, backed, judged = [], set(), collections.Counter(), {}, [], []


def rows(p): return [json.loads(l) for l in open(p) if l.strip()]
def text(p): return pages.setdefault(p, open(p).read())


def report(page, what, shown, got, slack=0.0):
    """Does each number on the page equal the file's number, rounded the way the page rounds it?"""
    got = [float(x) for x in (got if isinstance(got, (list, tuple)) else [got])]
    half = lambda s: 0.5 * 10 ** -(len(s.split('.')[1]) if '.' in s else 0) + 1e-9
    ok = len(shown) == len(got) and all(abs(float(s.replace(',', '')) - g) <= half(s) + slack for s, g in zip(shown, got))
    count[page] += len(shown); bad.append(f'{page}: {what}') if not ok else None
    print(f"{'ok  ' if ok else 'DIFF'} {page}: {what}\n       page says {', '.join(shown) or 'nothing'}; files give {', '.join(f'{x:.4g}' for x in got)}")


def said(page, words, got, slack=0.0):
    """`words` is a piece of the page with # where each number goes."""
    m = re.search(re.escape(words).replace(r'\#', f'({NUM})'), text(page))
    if not m: bad.append(f'{page}: {words}'); print(f"DIFF {page}: these words aren't on the page any more: {words}"); return
    if page == FRONT: seen.update(range(m.start(), m.end()))
    report(page, words, list(m.groups()), got, slack)


def table(page, first):
    """The table whose top left cell starts with `first`, as {row name: [cells]}."""
    lines = text(page).split('\n')
    at = next((i for i, l in enumerate(lines) if l.startswith('| ' + first) or (not first and l.startswith('| |'))), None)
    out = {}
    for l in lines[at + 2:] if at is not None else []:
        if not l.startswith('|'): break
        c = [x.strip().replace('**', '').replace('`', '') for x in l.strip().strip('|').split('|')]
        if c[0] and c[0] in out: bad.append(f'{page}: two rows called {c[0]}'); print(f'DIFF {page}: two table rows are called {c[0]}, so one of them isn\'t checked')
        out.setdefault(c[0], c[1:])
    return out


def drop(page, what, s, out_of):
    """Take out each `/40` or `of 144`, after checking it's the right total."""
    totals = [int(x) for x in re.findall(r'(?:/| of )(\d+)', s)]; want = out_of if isinstance(out_of, list) else [out_of] * len(totals)
    count[page] += len(totals)
    if totals != want: bad.append(f'{page}: totals in {what}'); print(f'DIFF {page}: {what} is out of {totals} on the page; files give {want}')
    return re.sub(r'(?:/| of )\d+', '', s)


def cells(page, first, row, got, out_of=None):
    """Every number in one table row, left to right."""
    c = table(page, first).get(row)
    if c is None: bad.append(f'{page}: {row}'); print(f'DIFF {page}: no table row called {row}'); return
    report(page, f'table row "{row}"', re.findall(NUM, drop(page, f'table row "{row}"', ' | '.join(c), out_of)), got)


def verdict(page, words, true=None):
    """Words that give a verdict. The page has to say exactly this, and `true`, worked out from the files, has to agree.
    Without `true` it rests on a person's call or a run you'd have to repeat, so only the wording is checked."""
    if words not in text(page): bad.append(f'{page}: {words}'); print(f"DIFF {page}: these words aren't on the page any more: {words}")
    elif true is None: judged.append((page, words))
    elif true: backed.append(words); print(f'ok   {page}: the files back "{words}"')
    else: bad.append(f'{page}: {words}'); print(f'DIFF {page}: the files don\'t back "{words}"')


low_high = lambda v: [min(v), max(v)]

less = lambda new, old: 100 * (1 - new / old)

# --- real-model-speedup
P = 'real-model-speedup/README.md'
R = {(r['cfg'], r['order'], r['doc']): r['wall'] for r in rows('real-model-speedup/results.jsonl')}
saved = low_high([less(R['split', o, d], R['daily', o, d]) for o in ('fwd', 'rev') for d in ('doc1.txt', 'doc2.txt')])
said(FRONT, 'Long documents: # to #% less time than the older daily build', saved); said(P, '| # to #% (both documents, both orders)', saved)
C = {r['doc']: r['wall'] for r in rows('real-model-speedup/control.jsonl')}
again = st.mean(less(R['split', 'fwd', d], C[d]) for d in C)
said(FRONT, 'about #% against one later same-build pass', again); said(P, '| about #% against one later pass', again)
bar = int(re.search(r'at least (\d+)% less total time', open('real-model-speedup/PREREGISTRATION.md').read())[1]); off = {r['cfg'] for r in rows('real-model-speedup/control.jsonl')} == {'newcpu'}
verdict(P, '# Long documents took about 40% less time. The quality bar failed.', 37.5 <= saved[0] and saved[1] <= 45); verdict(FRONT, 'Speed bar passed', saved[0] >= bar); verdict(FRONT, 'quality bar failed'); verdict(P, 'The quality bar failed.')
verdict(FRONT, 'one later same-build pass with graphics off', off); verdict(P, '| The same new build with graphics off |', off); verdict(FRONT, "Two documents. Small model's summaries are unreliable either way")
D2 = collections.Counter(); [D2.update({(r['cfg'], k): r[k] for k in ('in_s', 'wall')}) for r in rows('real-model-speedup/results.jsonl')]
verdict(P, 'Savings were concentrated in prompt processing.', D2['daily', 'in_s'] - D2['split', 'in_s'] > .8 * (D2['daily', 'wall'] - D2['split', 'wall']))
S = collections.defaultdict(list); [S[r['run']].append(r) for r in rows('real-model-speedup/short-chores/rows.jsonl')]
total = {k: sum(r['seconds'] for r in v) for k, v in S.items()}; passed = {k: sum(r['ok'] for r in v) for k, v in S.items()}
for row, k in (('old setup, first', 'short-old-1'), ('old setup, last', 'short-old-2'), ('new setup, first', 'short-new-1'), ('new setup, second', 'short-new-2')): cells(P, 'Run', row, [passed[k], total[k]], len(S[k]))
said(P, 'so compare against #: about #% faster', [total['short-old-2'], less(st.mean([total['short-new-1'], total['short-new-2']]), total['short-old-2'])])
verdict(P, 'No slowdown seen.', max(total['short-new-1'], total['short-new-2']) < min(total['short-old-1'], total['short-old-2']))
Q = {(r['format'], r['order'], r['read_tokens']): r['total_s'] for r in rows('real-model-speedup/short-chores/file-format-long-documents.jsonl')}
fmt = [l for l in text(P).split('\n') if l.startswith('| Long document') or l.startswith('| 40 short chores')]
for l, got in zip(fmt, [[x for f in ('Q4_K_M', 'Q4_0') for x in sorted(Q[f, o, n] for o in ('forward', 'reverse'))] for n in (1615, 2499)] + [[passed['q4km-split'], passed['q40-split']], [total['q4km-split'], total['q40-split']]]):
    name, rest = l.strip('| ').split('|', 1); report(P, f'table row "{name.strip()}"', re.findall(NUM, rest), got, .1)
said(P, '(about # to #% less total time)', low_high([less(Q['Q4_0', o, n], Q['Q4_K_M', o, n]) for o in ('forward', 'reverse') for n in (1615, 2499)]))
verdict(P, 'Q4_0 read long documents faster', all(Q['Q4_0', o, n] < Q['Q4_K_M', o, n] for o in ('forward', 'reverse') for n in (1615, 2499)))
verdict(P, 'but was slower and one task worse on short chores', total['q40-split'] > total['q4km-split'] and passed['q4km-split'] - passed['q40-split'] == 1)
F = rows('real-model-speedup/four-models.jsonl'); models = list(dict.fromkeys(r['model'] for r in F))
mid = lambda m, e, key, size=None: st.median(r[key] for r in F if r['model'] == m and r['engine'] == e and size in (None, r['size']))
for m in models:
    read, write = [mid(m, e, 'read_s', 'long') for e in ('old', 'new')], [mid(m, e, 'write_per_s') for e in ('old', 'new')]
    tie = (1 / mid(m, 'old', 'read_per_s', 'long') - 1 / mid(m, 'new', 'read_per_s', 'long')) / (1 / write[1] - 1 / write[0])
    c = table(P, 'Model').get(m) or []; report(P, f'table row "{m}"', re.findall(NUM, ' | '.join(c)), read + [read[0] / read[1]] + write + [tie], .06)
faster = low_high([mid(m, 'old', 'read_s', 'long') / mid(m, 'new', 'read_s', 'long') for m in models]); slower = low_high([less(mid(m, 'new', 'write_per_s'), mid(m, 'old', 'write_per_s')) for m in models])
said(FRONT, 'four more models: reading # to # times faster, writing # to #% slower', faster + slower)
said(P, '**Reading was # to # times faster. Writing was # to #% slower.**', faster + slower)
verdict(FRONT, 'Yes for four more models', len(models) == 4 and faster[0] > 1); verdict(FRONT, 'Two rounds each on a hot laptop; two program versions')
lost = [r for r in F if not r['found_code']]; by = collections.Counter(r['model'] for r in lost)
said(FRONT, 'and # of # ended without the fact asked for', [len(lost), len(F)]); said(P, 'and # of the # ended without the code', [len(lost), len(F)])
said(P, "That's all # from VibeThinker, # from LFM2.5 and # from SmolLM3. It was # with the usual engine and # with the graphics one.", [by['VibeThinker-3B'], by['LFM2.5-2.6B'], by['SmolLM3-3B']] + [sum(r['engine'] == e for r in lost) for e in ('old', 'new')])
said(P, 'The chip was hot the whole time (# to # C)', low_high([r[k] for r in F for k in ('start_c', 'end_c')]))
vibe = sorted(r['write_per_s'] for r in F if r['model'] == 'VibeThinker-3B' and r['engine'] == 'new'); said(P, '(# tokens a second, against # to #)', [vibe[0], vibe[1], vibe[-1]])
B = rows('real-model-speedup/playback-requests.jsonl'); play = {e: sum(r['read_tokens'] / mid(r['model'], e, 'read_per_s', 'long') + r['write_tokens'] / mid(r['model'], e, 'write_per_s') for r in B) / 60 for e in ('old', 'new')}
said(P, 'I played back # real past requests', len(B)); said(P, 'sooner: # minutes becomes #', [play['old'], play['new']])
said(FRONT, 'answers were cut at # tokens', int(re.search(r'ask\(prompt, (\d+)\)', open('real-model-speedup/four_models.py').read())[1]))

# --- gpu-split
P = 'gpu-split/README.md'; A = collections.defaultdict(list)
for path in ('gpu-split/gpu-vs-cpu.log', 'gpu-split/hybrid.log'):
    name = None
    for l in open(path):
        if l.startswith('=='): name = l.split()[1]
        elif (m := re.search(r'(pp512|tg128) \|\s*([\d.]+)', l)): A[name, m[1]].append(float(m[2]))
for row, k in (('Processor only', 'cpu'), ('Graphics only', 'gpu'), ('Split', 'hybrid')):
    c = table(P, 'Setup')[row]; report(P, f'table row "{row}"', re.findall(NUM, ' | '.join(c[1:])), low_high(A[k, 'pp512']) + low_high(A[k, 'tg128']))
pair = [100 * (f(A['hybrid', 'pp512']) / g(A['cpu', 'pp512']) - 1) for f, g in ((min, max), (max, min))]
said(FRONT, 'prompt reading was # to #% faster, depending on which runs you pair', pair); said(P, 'Reading got # to #% faster', pair)
steady = st.median(A['hybrid', 'tg128']) >= st.median(A['cpu', 'tg128']); verdict(FRONT, 'and writing was no slower', steady); verdict(P, "and writing didn't slow down", steady); verdict(FRONT, 'One model, speed only')
G = collections.defaultdict(dict); [G[r['run']].update({r['id']: r}) for r in rows('gpu-split/chores.jsonl')]
for name, k in (('Processor only', 'granite-cpu'), ('Split', 'granite-split')):
    report(P, f'chores, {name.lower()}', re.search(rf'\| {name} \| ({NUM})/40 \| ({NUM}) s \|', text(P)).groups(), [sum(r['ok'] for r in G[k].values()), sum(r['seconds'] for r in G[k].values())], .1)
said(P, '(# of # word for word the same', [sum(G['granite-cpu'][i]['answer_sha'] == G['granite-split'][i]['answer_sha'] for i in G['granite-cpu']), len(G['granite-cpu'])])
good, secs = ({k: sum(r[f] for r in G[k].values()) for k in ('granite-cpu', 'granite-split')} for f in ('ok', 'seconds'))
verdict(P, 'Answers were as good', good['granite-split'] >= good['granite-cpu']); verdict(P, '**No time saved here**', secs['granite-split'] >= secs['granite-cpu'])

# --- q4-dot-kernel
P = 'q4-dot-kernel/README.md'
def lead(path):
    T = collections.defaultdict(list); [T[r['kernel']].append(float(r['seconds'])) for r in csv.DictReader(open(path))]
    a = sorted((st.median(v), k) for k, v in T.items()); return a[1][0] / a[0][0], a[0][1]
best = {n: [lead(f'q4-dot-kernel/output/pin_{n}_{i}.csv') for i in (1, 2, 3)] for n in ('large', 'small')}; pins = {n: [x for x, _ in v] for n, v in best.items()}
if {k for v in best.values() for _, k in v} != {'vnni_precomputed'}: bad.append('q4-dot-kernel: vnni_precomputed was not fastest in every pinned run')
said(FRONT, 'one method was # to # times faster than the next best', low_high(pins['large'] + pins['small']))
said(P, '`vnni_precomputed` was # to # times faster than the next best on a large matrix and # to # times on a small one', low_high(pins['large']) + low_high(pins['small']))
cloud = [lead(f'q4-dot-kernel/output_dots_cloud/{n}.csv') for n in ('small', 'large')]
if {k for _, k in cloud} != {'avx_vnni'}: bad.append('q4-dot-kernel: avx_vnni was not fastest in the cloud run')
said(FRONT, 'another method came out ahead, by # on small and # on large', [x for x, _ in cloud]); said(P, '`avx_vnni` came out ahead, by # times on the small matrix and # on the large one', [x for x, _ in cloud])
K = collections.defaultdict(list); [K[r['rows'], r['kernel']].append(float(r['us_per_call'])) for r in csv.DictReader(open('q4-dot-kernel/faster/trials.csv')) if r['threads'] == '1']
gain = lambda n, names: [st.median(K[n, 'vnni_precomputed']) / st.median(K[n, k]) for k in names]; six = ('pack4', 'tile4', 'row', 'row_late', 'late4', 'prefetch4')
kernel = low_high(gain('2048', six + ('expand4',))) + low_high(gain('8192', six)) + gain('8192', ('expand4',))
said(FRONT, 'One core: # to #x on small, # to #x on large for six of the seven versions (the seventh gained nothing there: #x)', kernel)
said('q4-dot-kernel/faster/README.md', 'are # to # times faster than `vnni_precomputed` on the small matrix. On the large one six of the seven are # to # times faster and the seventh, `expand4`, gained nothing (#)', kernel)
sums = collections.defaultdict(set); [sums[r['rows'], r['threads']].add(r['checksum']) for r in csv.DictReader(open('q4-dot-kernel/faster/trials.csv')) if r['kernel'] in six + ('expand4', 'vnni_precomputed')]
if any(len(v) > 1 for v in sums.values()): bad.append('q4-dot-kernel/faster: two versions gave different answers')
verdict(FRONT, "On a cloud Xeon it didn't hold", 'vnni_precomputed' not in {k for _, k in cloud}); verdict(FRONT, 'It did not make any AI model faster'); verdict(P, '**No AI model got faster from it.**')
verdict(FRONT, 'Exact-answer tests pass'); verdict(FRONT, 'Synthetic kernel, not a model')
verdict(FRONT, 'Proven in Lean for a model of the code, then tested against the compiled C. Out-of-range sizes are not guarded'); verdict(FRONT, 'The model-to-compiled-code link is tested, not proven. `expand4` is tested only')
verdict(P, 'A model of the code is proven. The compiled program is tested against it, not proven.')

# --- kv-cache-and-threads
P = 'kv-cache-and-threads/README.md'; V = 'kv-cache-and-threads/'
T = {(r['n_threads'], bool(r['n_prompt'])): r['avg_ts'] for r in rows(V + 'threads.jsonl')}; four = [100 * (T[4, k] / T[3, k] - 1) for k in (True, False)]
said(FRONT, '4 beat 3 by only #% on prompt reading and #% on writing', four); said(P, 'Four read the prompt #% faster than three and wrote #% faster', four)
def deep(path, reading, key='avg_ts'): return next(r[key] for r in rows(V + path) if r['n_depth'] == 2048 and bool(r['n_prompt']) == reading)
rounds = ('kv_', 'recheck/r1_', 'recheck/r2_')
for k in ('f16', 'q8_0'): cells(P, 'Cache', k, [deep(f'kv_{k}_{k}.jsonl', True)] + [deep(f'{a}{k}_{k}.jsonl', False) for a in rounds])
q8 = [100 * (deep(a + 'q8_0_q8_0.jsonl', False) / deep(a + 'f16_f16.jsonl', False) - 1) for a in rounds]
said(FRONT, 'q8_0 wrote # to #% faster than f16 in two rounds and #% slower in one', [q8[0], q8[2], -q8[1]]); said(P, 'q8_0 wrote #% and #% faster in two rounds and #% slower in the other', [q8[0], q8[2], -q8[1]])
said(P, 'far off (#)', min(deep('recheck/r1_q8_0_q8_0.jsonl', False, 'samples_ts')))
said(P, 'q8_0/q4_0 wrote # tokens a second against f16\'s #', [deep('recheck/r2_q8_0_q4_0.jsonl', False), deep('recheck/r2_f16_f16.jsonl', False)])
reads = {k: deep(f'kv_{k}.jsonl', True) for k in ('f16_f16', 'q8_0_q8_0', 'q8_0_q4_0', 'q4_0_q4_0')}
said(FRONT, 'At # tokens deep, f16 read the prompt fastest', 2048 if max(reads, key=reads.get) == 'f16_f16' else 0)
wrote = lambda a, k: deep(f'{a}{k}.jsonl', False); four_bit = [(a, k) for a, ks in zip(rounds, (('q8_0_q4_0', 'q4_0_q4_0'), ('q8_0_q4_0',), ('q8_0_q4_0',))) for k in ks]
no_gain = max(reads['q8_0_q4_0'], reads['q4_0_q4_0']) < reads['f16_f16'] and all(wrote(a, k) < 1.02 * wrote(a, 'f16_f16') for a, k in four_bit)
verdict(FRONT, '| 4-bit KV cache? (same folder) | Not faster.', no_gain); verdict(P, 'Neither setup with a 4-bit cache was clearly faster at anything.', no_gain); verdict(P, 'f16 read fastest.', max(reads, key=reads.get) == 'f16_f16')
verdict(FRONT, '(SmolLM3 3B) | One model, one build |'); verdict(FRONT, 'Speed only, answer quality not scored')

# --- ngram-drafting
P = 'ngram-drafting/README.md'; N = collections.defaultdict(float)
for r in json.load(open('ngram-drafting/rows.json')): N[r['cfg'], r['kind']] += r['wall']
for row, k in (('No drafting', 'none'), ('ngram-simple', 'ngram-simple'), ('ngram-mod', 'ngram-mod')):
    c = [l for l in text(P).split('\n') if l.replace('`', '').startswith(f'| {row} |')][0]; report(P, f'table row "{row}"', re.findall(NUM, c.split('|', 2)[2]), [N[k, 'repetitive'], N[k, 'novel']])
said(FRONT, 'about # s against # s for four jobs', [N['ngram-mod', 'repetitive'], N['none', 'repetitive']])
drift = low_high([100 * (N[k, 'novel'] / N['none', 'novel'] - 1) for k in ('ngram-simple', 'ngram-mod')])
said(FRONT, 'nothing to draft were # to #% slower too', drift); said(P, 'still took # to #% longer', drift); said(P, 'The copying gap is #%', 100 * (N['ngram-mod', 'repetitive'] / N['none', 'repetitive'] - 1))
lost_time = min(N['ngram-mod', 'repetitive'], N['ngram-simple', 'repetitive']) > 1.2 * N['none', 'repetitive']; verdict(FRONT, 'Slower on copy-heavy jobs', lost_time); verdict(P, '**It was slower, by a lot.**', lost_time)
shas = collections.defaultdict(set); [shas[r['kind'], r['i']].add(r['sha']) for r in json.load(open('ngram-drafting/rows.json'))]; verdict(P, 'The answers came out the same.', all(len(v) == 1 for v in shas.values()))
verdict(FRONT, 'One order only; the reversed round never finished', {r['round'] for r in json.load(open('ngram-drafting/rows.json'))} == {0} or len({r['round'] for r in json.load(open('ngram-drafting/rows.json'))}) == 1)

# --- validation-cache
P = 'validation-cache/README.md'; W = json.load(open('validation-cache/rows.json')); hits = {}
for r in W: hits.setdefault(r['repeats'], {})[r['check']] = r
for row, k in zip(table(P, 'Repeats in 132 checks'), hits): cells(P, 'Repeats in 132 checks', row, [hits[k]['in-process']['saved_pct'], hits[k]['new process']['saved_pct']]); report(P, f'repeats in the "{row}" row', [row], hits[k]['in-process']['exact_hits'])
some = hits[.25]; said(FRONT, 'Saved about #% at # repeats in # (#% if every check starts a new process)', [some['in-process']['saved_pct'], some['in-process']['exact_hits'], some['in-process']['n'], some['new process']['saved_pct']])
said(FRONT, 'got all # of the files I changed wrong', st.mean(r['wrong_namekey'] for r in W)); said(P, 'Keyed by file name: # wrong answers', st.mean(r['wrong_namekey'] for r in W))
idle, clean = all(abs(r['saved_pct']) < 2 for r in W if not r['repeats']), not any(r['wrong_exact'] for r in W)
verdict(FRONT, 'nothing at zero repeats', idle); verdict(P, '**No repeats, nothing saved.**', idle); verdict(FRONT, 'no wrong answers', clean); verdict(P, '**Keyed by contents: no wrong answers.**', clean); verdict(FRONT, 'Made-up workload. The real repeat rate is unmeasured')
if any(r['wrong_exact'] for r in W): bad.append('validation-cache: a content key gave a wrong answer')

# --- local-model-chores
P = 'local-model-chores/README.md'; L = collections.defaultdict(list); [L[r['label']].append(r) for f in ('results.jsonl', 'results_room.jsonl') for r in rows('local-model-chores/' + f)]
peak = {r['label']: r['peak_kb'] / 1024 ** 2 for f in ('peaks.jsonl', 'peaks_room.jsonl') for r in rows('local-model-chores/' + f)}
label = {'Granite 4.1 3B': 'granite-3b', 'LFM2.5 2.6B': 'lfm25-2.6b-room', 'LFM2.5 8B': 'lfm25-8b-room', 'Gemma 4 E2B': 'gemma-e2b', 'LFM3 1.7B Q4_K_M': 'lfm3-q4km', 'LFM3 1.7B QAD': 'lfm3-qad', 'Qwen3.5 2B': 'qwen-2b', 'Qwen3.5 0.8B': 'qwen-0.8b'}
for row in table(P, 'Model (file)'):
    k = next(v for n, v in label.items() if row.startswith(n)); cells(P, 'Model (file)', row, [sum(r['ok'] for r in L[k])] + [sum(r['ok'] for r in L[k] if r['fam'] == f) for f in ('classify', 'extract', 'rewrite', 'code', 'edit')] + [st.median(r['wall'] for r in L[k]), peak[k]], len(L[k]))
said(P, 'scored #/40 and #/40', [sum(r['ok'] for r in L[k]) for k in ('lfm25-2.6b', 'lfm25-8b')])
best = {k: sum(r['ok'] for r in L[k]) for k in label.values()}; said(FRONT, 'Granite 4.1 3B passed # of #, more than any other', [best['granite-3b'] if max(best, key=best.get) == 'granite-3b' else 0, len(L['granite-3b'])])
said(FRONT, '# tasks per chore', len({r['id'] for r in L['granite-3b'] if r['fam'] == 'code'}))
wall = {k: sum(r['wall'] for r in v) for k, v in L.items()}
drag = all(wall[f'spec-{d}-{o}'] > wall[f'spec-plain-{o}'] for d in ('dflash2', 'dspark') for o in ('fwd', 'rev')); verdict(FRONT, 'Drafting models made LFM3 slower', drag); verdict(P, 'slower than no drafting in both run orders', drag)
got = lambda k, f: sum(r['ok'] for r in L[k] if r['fam'] == f); pace = lambda k: st.median(r['wall'] for r in L[k]); near = lambda k, f: got(k, f) >= max(got(x, f) for x in label.values()) - 1 and pace(k) < pace('granite-3b')
verdict(P, 'If you can keep only one model loaded, use Granite.', max(best, key=best.get) == 'granite-3b'); verdict(P, 'Granite for code,', got('granite-3b', 'code') == max(got(k, 'code') for k in label.values()))
verdict(P, 'Gemma E2B for sorting, LFM3 Q4_K_M for pulling facts and rewording', near('gemma-e2b', 'classify') and near('lfm3-q4km', 'extract') and near('lfm3-q4km', 'rewrite'))
P = 'local-model-chores/HARD_NUMBERS.md'; D = collections.defaultdict(list); [D[r['model'].split('-Q4')[0], r['task']].append(r) for r in rows('local-model-chores/hard-numbers/rows.jsonl')]
key = {'Qwen3.5 4B': 'Qwen3.5-4B', 'SmolLM3 3B': 'SmolLM3', 'Granite 4.1 3B': 'granite-4.1-3b', 'Qwen3.5 2B': 'Qwen3.5-2B', 'LFM3 1.7B': 'LFM3-1.7B', 'LFM2.5 2.6B': 'LFM2.5-2.6B'}
for row, k in key.items():
    got = [x for t in ('all_at_once', 'quote_then_answer') for x in (sum(r['right'] for r in D[k, t]), st.median(r['seconds'] for r in D[k, t]))]
    cells(P, 'Model', row, got if k != 'LFM2.5-2.6B' else got[1::2], 6 * len(D[k, 'all_at_once']) if k != 'LFM2.5-2.6B' else None)
top = [sum(r['right'] for r in D[k, 'all_at_once']) for k in ('Qwen3.5-4B', 'SmolLM3')]; said(FRONT, 'Qwen3.5 4B and SmolLM3 3B got # of #', [min(top), 6 * len(D['SmolLM3', 'all_at_once'])]); said(FRONT, '# made-up reports', len(D['SmolLM3', 'all_at_once']))
quote_hurt = all(sum(r['right'] for r in D[k, 'quote_then_answer']) < sum(r['right'] for r in D[k, 'all_at_once']) for k in key.values() if k != 'LFM2.5-2.6B')
verdict(FRONT, 'Asking for a quote first made every model that answered worse', quote_hurt); verdict(P, "**Asking for a quote first didn't help.** Every model that answered scored lower that way.", quote_hurt)

# --- small-gui-models
P = 'small-gui-models/README.md'; J = lambda f: json.load(open(f'small-gui-models/{f}.json'))
H = collections.defaultdict(list); [H[r['run']].append(r) for r in rows('small-gui-models/more-runs/rows.jsonl')]; first = J('click-test-rows'); app = J('app-ui-venus-7b')
tally = lambda v: [sum(r['ok'] for r in v), st.median(r['seconds'] for r in v)]
tabs = [l for l in text(P).split('\n') if re.match(r'\| (0\.8B|2B|4B) \|', l)]
for l, v in zip(tabs, [J('Sico-GUI-0.8B'), J('Sico-GUI-2B'), J('Sico-GUI-4B'), H['sico-0.8b-cpu-only-15'], H['sico-2b-cpu-only-15']]):
    report(P, f'15 easy taps, {l.strip("| ").split(" |")[0]}', re.findall(NUM, drop(P, '15 easy taps', l.split('|', 2)[2], len(v))), tally(v))
click = {m: next(v for k, v in first.items() if m in k) for m in ('Sico', 'Venus')}
for name, m in (('Sico-GUI 4B (float16)', 'Sico'), ('UI-Venus-Ground 7B (4-bit)', 'Venus')):
    c = table(P, 'Model | Right clicks')[name]; report(P, f'40 clicks, first run, {name}', re.findall(NUM, drop(P, '40 clicks', c[0], len(click[m])) + ' ' + c[-1]), [sum(x[1] for x in click[m]), st.median(x[2] for x in click[m])])
second = {k: H[f'{k}-pages-second-run'] for k in ('venus-7b', 'sico-4b')}
for name, a, b in (('UI-Venus-Ground 7B (4-bit)', app, second['venus-7b']), ('Sico-GUI 4B', H['sico-4b-app-83'], second['sico-4b'])):
    c = drop(P, f'second run, {name}', ' | '.join(table(P, 'Model | Children')[name]), [len(a), len(b)]); report(P, f'second run, {name}', re.findall(NUM, c), tally(a) + tally(b))
said(P, 'Sico 0.8B got #, 2B got # and 4B got #', [tally(H[f'sico-{k}-app-83'])[0] for k in ('0.8b', '2b', '4b')]); said(P, 'On that version Sico 4B got **# of #**', [tally(J('pages-v2-sico-4b'))[0], len(J('pages-v2-sico-4b'))])
said(FRONT, 'UI-Venus 7B hit # of # in one app', [tally(app)[0], len(app)])
said(FRONT, 'On # general tasks it tied with Sico 4B: # each, after # and # the first time', [len(second['sico-4b']), tally(second['venus-7b'])[0], sum(x[1] for x in click['Venus']), sum(x[1] for x in click['Sico'])])
even = tally(second['venus-7b'])[0] == tally(second['sico-4b'])[0]; verdict(FRONT, 'it tied with Sico 4B', even); verdict(P, 'On the 40 pages they still tie', even)
verdict(P, "One click apart is a tie. Bigger didn't win here.", 0 <= sum(x[1] for x in click['Sico']) - sum(x[1] for x in click['Venus']) <= 1); far = tally(app)[0] - tally(H['sico-4b-app-83'])[0] >= 10; verdict(P, 'On the app the bigger model was far better', far); verdict(P, '## Second run: the bigger model wins on the app, ties on the pages', far and even)

# --- write-once (its own overall.py rebuilds this table from the answers)
P = 'write-once/README.md'; O, asked, run = {}, {}, None
for l in open('write-once/overall/table.txt'):
    if not l.startswith(' '): run = l.split(':')[0]
    elif (m := re.match(r'\s+(\w) .*?(same|changed)\s+right (\d+)/(\d+) [\d.]+% \| by code (\d+) \(\d+%\), wrong (\d+)', l)): O[run, m[1], m[2]] = [int(x) for x in m.groups()[2:]]
    elif (m := re.match(r'\s+laptop model calls with B: (\d+) of 480 everyday messages, (\d+) of 240', l)): asked[run] = [int(x) for x in m.groups()]
right = lambda *k: 100 * O[k][0] / O[k][1]; code = lambda *k: 100 * O[k][2] / O[k][1]; three = ('main', 'run 1', 'run 2')
line = lambda start, out_of=None: re.findall(NUM, drop(P, start.strip('| '), next(l for l in text(P).split('\n') if l.startswith(start)).split('|', 2)[2], out_of))
report(P, 'everyday messages answered by code', line('| Everyday messages answered by code'), [0] + [code(r, 'B', 'same') for r in three])
report(P, 'wrong answers by that code', line('| Wrong answers by that code', [O[r, 'B', 'same'][2] for r in three]), [O[r, 'B', 'same'][3] for r in three])
report(P, 'everyday messages right overall', line('| Everyday messages right overall'), [right('main', 'A', 'same')] + [right(r, 'B', 'same') for r in three])
report(P, 'changed messages right overall', line('| Changed messages right overall'), [right('main', 'A', 'changed')] + [right(r, 'B', 'changed') for r in three])
report(P, 'fewer calls to the laptop model', line('| Fewer calls to the laptop model'), [100 * (1 - sum(asked[r]) / 720) for r in three]); said(P, 'On the 480 everyday ones alone it is #%, #% and #%', [100 * (1 - asked[r][0] / 480) for r in three])
said(P, 'With no freshness check, # to # wrong answers got out in runs 1 and 2', low_high([O[r, 'C', 'changed'][3] for r in ('run 1', 'run 2')]))
report(P, 'the same, with no freshness check', line('| The same, with no freshness check'), [right(r, 'C', 'changed') for r in three])
said(FRONT, '#% of everyday messages answered by code, #% right against #%', [code('run 1', 'B', 'same'), right('run 1', 'B', 'same'), right('main', 'A', 'same')]); said(FRONT, 'A second run missed the bar at #%', code('run 2', 'B', 'same'))
kept = [sum(r['accepted'] for r in rows(f'write-once/{f}/code.jsonl')) for f in ('main', 'run1', 'run2')]
said(FRONT, '(# of # chores)', [kept[0], len(rows('write-once/main/code.jsonl'))]); report(P, 'chores turned into code', line('| Chores turned into code', len(rows('write-once/main/code.jsonl'))), kept)
said(P, 'It wrote usable code for # of # chores', [kept[0], 12]); said(P, 'It wrote code for # of # chores', [kept[1], 12]); said(P, 'code then answered #% of everyday messages', code('run 1', 'B', 'same'))
said(P, '(#% against #%)', [right('run 1', 'B', 'same'), right('main', 'A', 'same')]); said(P, 'fell from #% to #% in run 1, #% in run 2 and #% in the main run', [right('main', 'A', 'changed')] + [right(r, 'C', 'changed') for r in ('run 1', 'run 2', 'main')])
said(P, '# wrong of # is a small count', [O['run 1', 'B', 'same'][3], O['run 1', 'B', 'same'][2]])
said(FRONT, 'accuracy held at #%. With that check off it fell to between # and #%', [min(right(r, 'B', 'changed') for r in three)] + low_high([right(r, 'C', 'changed') for r in three]))
rule = [int(re.search(x, open('write-once/DESIGN.md').read())[1]) for x in (r'at least (\d+)% of same-format', r'under (\d+)% of what it answers', r'by more than (\d+) points')]
won = {r: code(r, 'B', 'same') >= rule[0] and 100 * O[r, 'B', 'same'][3] < rule[1] * O[r, 'B', 'same'][2] and right(r, 'B', 'same') >= right('main', 'A', 'same') - rule[2] for r in three}
verdict(P, '| **Passed the bar?** | | ' + ' | '.join('**Yes**' if won[r] else '**No**' for r in three) + ' |', True); verdict(P, 'The bar: code answers at least {}% of everyday messages, under {}% of its answers are wrong, and overall accuracy is no more than {} points worse.'.format(*rule), True)
verdict(FRONT, "Not the laptop's own 4B model", not won['main']); verdict(P, "**The laptop's own 4B model couldn't do it.**", not won['main']); once = won['run 1'] and not won['run 2']; verdict(P, '**A free cloud model could, once.**', once); verdict(FRONT, 'A second run missed the bar', once)
verdict(FRONT, 'Made-up messages, one run each')

# --- cheapest-first
P = 'cheapest-first/README.md'; X = json.load(open('cheapest-first/table.json')); tasks = X['tasks']
wins = lambda who: [tasks[t] for t, v in X['rows'][who].items() if v == 'PASS']; one = lambda w: wins(w + ', one try')
flash, haiku, opus = one('gemini-2.5-flash'), one('claude-code-haiku'), one('claude-code-opus'); both = sorted({*flash, *haiku})
said(FRONT, 'solved # of # real code changes. Opus alone solved #', [len(both), len(tasks), len(opus)])
said(P, 'A free model followed by the cheapest Claude solved # of #, and the most expensive Claude alone solved # of #', [len(both), len(tasks), len(opus), len(tasks)])
report(P, 'how many calls each order needed', re.findall(r'\d+', table(P, 'Who gets the work')['Gemini 2.5 Flash, then Haiku when the test fails'][1] + table(P, 'Who gets the work')['The same, then Opus'][1]), [6, 6 - len(flash), 6, 6 - len(flash), 6 - len(both)])
for row, w in (('Opus', opus), ('Sonnet', one('claude-code-sonnet')), ('Haiku', haiku), ('Gemini 2.5 Flash, free', flash), ('Gemini 2.5 Flash, then Haiku when the test fails', both)):
    c = table(P, 'Who gets the work')[row]; report(P, f'table row "{row}"', re.findall(r'\d+', c[0]), [len(w)] + [int(t[1:]) for t in sorted(w)])
agents = {k: v for k, v in X['rows'].items() if 'on Kaggle' in k}; tab = table(P, 'Free agent on Kaggle'); peeked = lambda v: sorted(tasks[t] for t, x in v.items() if x in ('copied', 'saw'))
def chance(a, b):
    """How often luck alone gives a gap this lopsided, from the tasks where two rows differ (two-sided sign test)."""
    x, y = len(set(a) - set(b)), len(set(b) - set(a)); return min(1, 2 * sum(math.comb(x + y, i) for i in range(min(x, y) + 1)) / 2 ** (x + y))
close = chance(both, opus) > .05; verdict(FRONT, 'Too close to call.', close); verdict(P, '**Result:** too close to call.', close)
verdict(P, 'every p is 0.125 or higher', min(chance(a, b) for a, b in itertools.combinations((opus, one('claude-code-sonnet'), haiku, flash, both, one('cohere-command-a')), 2)) >= .125)
verdict(P, 'All three Claude models solved the same three tasks.', set(opus) == set(haiku) == set(one('claude-code-sonnet')) and len(opus) == 3)
alone = {t: any(v.get(t) == 'PASS' for k, v in X['rows'].items() if 'control' not in k) for t in tasks}; verdict(P, "**Two tasks (T3, T4) beat everyone who hadn't seen the answer,**", sorted(tasks[t] for t, ok in alone.items() if not ok) == ['T3', 'T4'])
verdict(P, 'All six tasks now pass both.', all(v == ('PASS' if 'real fix' in k else 'fail') for k, r in X['rows'].items() if 'control' in k for v in r.values()))
for name, v in agents.items():
    c = tab.get(name.replace(' agent on Kaggle', '')) or ['', '', '']; mine = wins(name); read = peeked(v)
    report(P, f'agent "{name.replace(" agent on Kaggle", "")}"', re.findall(r'\d+', ' '.join(c)), [len(mine) + len(read)] + [int(t[1:]) for t in read] + [len(mine)] + [int(t[1:]) for t in sorted(mine)])
open_door = {k: v for k, v in agents.items() if 'cut off' not in k}; read = sum(len(peeked(v)) for v in open_door.values()); every = read + sum(len(wins(k)) for k in open_door)
web = sum(x == 'copied' for v in open_door.values() for x in v.values())
said(FRONT, 'In six runs, # of # passes came after the agent had read the real fix: # from GitHub, # in another task\'s folder', [read, every, web, read - web])
said(P, 'On # of their # passes the agent had already read the real fix', [read, every])
said(P, '**GitHub, # times.**', web); said(P, "**Another task's folder, # times.**", read - web); clean = wins('Bonsai 27B 2-bit agent on Kaggle, run 3, cut off'); verdict(P, "**Bonsai's run 3 is the clean one.**", [k[-14:] for k, v in agents.items() if 'Bonsai' in k and not peeked(v)] == ['run 3, cut off']); said(P, 'It scored #, T# and T#,', [len(clean)] + [int(t[1:]) for t in sorted(clean)])
RUNS = {'qwen4-run-1': 'Qwen4-35B-A3B agent on Kaggle, run 1', 'qwen4-run-2': 'Qwen4-35B-A3B agent on Kaggle, run 2', 'qwen3.6': 'Qwen3.6-35B agent on Kaggle', 'bonsai-run-1': 'Bonsai 27B 2-bit agent on Kaggle, run 1',
        'bonsai-run-2': 'Bonsai 27B 2-bit agent on Kaggle, run 2', 'bonsai-run-3-cut-off': 'Bonsai 27B 2-bit agent on Kaggle, run 3, cut off', 'kat-coder': 'KAT-Coder V2.5 agent on Kaggle'}
shown = {(RUNS[m[1]], m[2]): (int(m[3]), m[4]) for m in re.finditer(r'^(\S+) +(\S+) +(\d+) of +\d+ fix lines[^\n]*((?:\n  [^\n]*)*)', open('cheapest-first/saw_first.txt').read(), re.M)}
passing = {(k, t): v for k, r in agents.items() for t, v in r.items() if v in ('PASS', 'saw', 'copied')}
verdict(P, 'Every time, it was before the agent had edited anything.', len(shown) == len(RUNS) * len(tasks) and all((shown[c][0] > 0) == (v != 'PASS') and ('downloaded from the web' in shown[c][1]) == (v == 'copied') and (v == 'PASS' or 'before it had edited anything' in shown[c][1]) for c, v in passing.items()))
part = sorted({tasks[t] for (k, t), (n, _) in shown.items() if n and (k, t) not in passing}); runs3 = sum(n > 0 for (k, t), (n, _) in shown.items() if (k, t) not in passing); said(P, 'Three more runs saw part of the fix for T# and still failed it', [int(x[1:]) for x in part]); verdict(P, 'Three more runs saw part of the fix', runs3 == 3)
verdict(P, 'a 7.7 GB file. KAT-Coder is 21 GB as I ran it'); verdict(FRONT, "Not until you've read what it saw"); verdict(FRONT, "Having seen the fix doesn't prove the agent needed it")

# --- busy-computer
P, T = 'busy-computer/README.md', 'busy-computer/tests/'
def speed(path, key='write', middle=False, **want):
    x = [r[key] for r in rows(T + path) if all(r[k] == v for k, v in want.items())]; return st.median(x) if middle else st.mean(x)
def pairs(path, new, old, loads):
    """The new setting's writing over the old one's, for each round and load."""
    at = {(r['round'], r['setting'], r['busy']): r['write'] for r in rows(T + path)}; return [at[r, new, k] / at[r, old, k] for r in sorted({r for r, _, _ in at}) for k in loads]
def scorer(folder, *args):
    """What the folder's own scorer says when it reads the raw rows again."""
    r = subprocess.run([sys.executable, '-B', *args], cwd=T + folder, capture_output=True, text=True); return r.stdout + r.stderr
lap = lambda s, k, key='write': speed('as-downloaded/runs.jsonl', key, setting=s, busy=k); arm = lambda s, k: speed('arm/rows.jsonl', setting=s, busy=k); xeon = lambda s, k: speed('xeon/first-run.jsonl', middle=True, setting=s, busy=k); full = lambda s, k: 300 / lap(s, k, 'read') + 100 / lap(s, k)
CAP = {'qwen3.5-4b': 300, 'qwen2.5-0.5b': 120}; LARGE, SMALL = CAP
def kag(model, way, k, each=False):  # a test stopped while it was still writing counts as 24 tokens over the whole limit
    x = {r['round']: r['write'] or 24 / CAP[model] for r in rows(T + 'kaggle/rows.jsonl') if (r['model'], r['arm'], r['busy']) == (model, way, k)}; return x if each else st.median(x.values())
def gh(size, tool, threads, passive, k, each=False):
    x = {r['round']: next(q['tokens_per_second'] for q in r['rows'] if q['busy'] == k) for r in rows(f'{T}real-tools/rows-{size}.jsonl') if (r['tool'], r['threads'], r['passive']) == (tool, threads, passive)}; return x if each else st.median(x.values())
def between(model, s, k):  # each round's average first, because each round ran three times with nothing else running
    x = [r for r in rows(T + 'kaggle-middle/rows.jsonl') if (r['model'], r['setting'], r['busy']) == (model, s, k)]; return st.mean(st.mean(r['write'] for r in x if r['round'] == n) for n in {r['round'] for r in x})
ratio = lambda new, old: st.median(new[r] / old[r] for r in old)
A, B = 'four-equal', 'four-passive'; win = pairs('as-downloaded/runs.jsonl', B, A, (1, 2, 4)); idle = pairs('as-downloaded/runs.jsonl', B, A, (0,))
said(P, 'can make a local AI model write # times slower', lap(A, 0) / lap(A, 1))
for name, k in (('Nothing', 0), ('1 busy program', 1), ('2 busy programs', 2), ('4 busy programs', 4)): cells(P, 'What else is running', name, [lap(A, k), lap(B, k)])
said(P, 'Tokens a second, the average of # rounds.', len(idle)); said(P, 'the setting won all # pairs', len(win)); verdict(P, 'the setting won all 9 pairs', min(win) > 1); verdict(P, 'With nothing else running, the two are too close to call.', min(idle) < 1 < max(idle))
said(P, "takes about # seconds with nothing else running. Add one busy program and it's about # seconds, or # with the setting", [full(A, 0), full(A, 1), full(B, 1)])
tools, public = ('llama.cpp', 'ollama', 'koboldcpp'), {s: scorer('real-tools', '../../reproduce.py', '--score', f'rows-{s}.jsonl') for s in ('small', 'big')}
for name, t in (('llama.cpp', 'llama.cpp'), ('Ollama', 'ollama'), ('KoboldCpp', 'koboldcpp')):
    for words, way in (('4 threads', ('all', False)), ('4 threads and the setting', ('all', True)), ('3 threads', ('one fewer', False))):
        if way != ('all', True) or t == 'llama.cpp': cells(P, 'Tool and threads', f'{name}, {words}', [gh('big', t, *way, k) for k in (0, 1, 2, 4)])
verdict(P, 'It happened in llama.cpp, Ollama and KoboldCpp.', all(gh(s, t, 'all', False, 1) < .35 * gh(s, t, 'all', False, 0) for s in public for t in tools)); verdict(P, 'It worked in all three tools.', all(f'- {t}: does one thread fewer fix it? **yes**' in out for out in public.values() for t in tools))
verdict(P, 'It holds up well beside one busy program, less well beside two or more.', all(gh('big', t, 'one fewer', False, 1) > .9 * gh('big', t, 'one fewer', False, 0) and gh('big', t, 'one fewer', False, 2) < .5 * gh('big', t, 'one fewer', False, 0) for t in tools))
verdict(P, '- **The setting** held up better on this machine when a lot was running. It cost more when nothing was.', all(gh('big', 'llama.cpp', 'all', True, k) > gh('big', 'llama.cpp', 'one fewer', False, k) for k in (2, 4)) and gh('big', 'llama.cpp', 'all', True, 0) < gh('big', 'llama.cpp', 'one fewer', False, 0))
third = scorer('kaggle', 'score.py', 'rows.jsonl'); verdict(P, "**Both together** was the best all-round choice for a small model on Kaggle's free machine, and tied with the setting alone for the 4B one.", '-> tie between D and B' in third.split('=== qwen2.5')[0] and '-> D (lead' in third.split('=== qwen2.5')[1])
four = lambda f, a, b: [f(a, 0), f(b, 0), f(a, 1), f(b, 1)]; M = 'Machine and model'; web = lambda size: lambda s, k: gh(size, 'llama.cpp', 'all', s, k); on = lambda model: lambda s, k: kag(model, s, k)
for name, x in (('N100 laptop, 4 cores: Qwen3.5 4B', four(lap, A, B)), ('ARM cloud server, 2 cores: Qwen3.5 2B', four(arm, 'default', 'passive')), ('Kaggle Xeon, 2 cores: Qwen3.5 4B', four(on(LARGE), 'A', 'B')), ('Kaggle Xeon, 2 cores: Qwen2.5 0.5B', four(on(SMALL), 'A', 'B')),
                ('GitHub EPYC, 4 processors: Qwen3.5 4B', four(web('big'), False, True)), ('GitHub EPYC, 4 processors: Qwen2.5 0.5B', four(web('small'), False, True)), ("Another agent's Xeon, 1 core: Qwen2.5 0.5B", four(xeon, 'default', 'passive'))): cells(P, M + ' | Alone', name, x)
cost = {**{s: 100 * (1 - ratio(gh(s, 'llama.cpp', 'all', True, 0, True), gh(s, 'llama.cpp', 'all', False, 0, True))) for s in ('small', 'big')}, **{m: 100 * (1 - ratio(kag(m, 'B', 0, True), kag(m, 'A', 0, True))) for m in CAP}, 'xeon': 100 * (1 - xeon('passive', 0) / xeon('default', 0)), 'arm': 100 * (1 - arm('passive', 0) / arm('default', 0))}
said(P, 'the setting cost nothing I could measure on the laptop, but up to #% elsewhere', max(cost.values())); verdict(P, 'Small models lose the most.', min(cost['small'], cost[SMALL], cost['xeon']) > max(cost['big'], cost[LARGE], cost['arm']))
half = {m: between(m, '100', 1) / between(m, 'passive', 1) for m in CAP}; said(P, "it kept #% of the setting's speed beside one busy program with both models", 100 * min(half.values())); report(P, 'the same for the other model', ['98'], 100 * max(half.values()))
lone = lambda m, s, n: st.mean(r['write'] for r in rows(T + 'kaggle-middle/rows.jsonl') if (r['model'], r['setting'], r['busy'], r['round']) == (m, s, 0, n)); verdict(P, 'was faster than the setting with nothing else running in all 5 rounds', all(lone(m, '100', n) > lone(m, 'passive', n) for m in CAP for n in range(5)))
two = lambda s: speed('xeon/with-and-without-openmp.jsonl', 'cpu_seconds', True, setting=s, busy=1); said(P, 'used # seconds of processor time with nothing set, and # with the setting', [two('OpenMP default'), two('OpenMP passive')])
mids = scorer('kaggle-middle', 'score.py', 'rows.jsonl'); said(P, "crawled just as badly on Kaggle's machine: # alone, # beside one busy program", [between(LARGE, 'own', 0), between(LARGE, 'own', 1)]); verdict(P, "llama.cpp built without OpenMP crawled just as badly on Kaggle's machine", mids.count('IT COLLAPSES') == 2)
lasts = {m: float(re.search(r'300000 checks: +([\d.]+) microseconds', open(f'busy-computer/how-long/{m}.txt').read())[1]) / 1000 for m in ('arm', 'xeon', 'laptop')}; said(P, "**How long is # checks?** # milliseconds on the ARM server, # on the other agent's Xeon and # on my laptop", [300000, *lasts.values()])
dose = lambda s, k: speed('dose/rows.jsonl', middle=True, setting=s, busy=k)
for name, s, x in (('0 (the setting)', 'passive', 0), ('300,000 (nothing set)', 'default', 1), ('1,500,000', 'x5', 5), ('7,500,000', 'x25', 25), ('30,000,000', 'x100', 100)): cells(P, 'Checks before sleeping', name, [lasts['arm'] * x, dose(s, 0), dose(s, 1)])
verdict(P, "I thought a longer wait would do more harm. On the ARM server it didn't:", dose('x100', 1) > dose('x25', 1) > dose('default', 1) > dose('x5', 1))
never = lambda s: speed('never-sleep/runs.jsonl', setting=s, busy=1); theirs = lambda s: speed('xeon/never-sleep.jsonl', middle=True, setting=s, busy=1); said(P, "On my laptop that was as bad as changing nothing: # against # beside one busy program. On the other agent's Xeon it was much better: # against #.", [never('active'), never('default'), theirs('active'), theirs('default')])
verdict(P, "| N100 laptop: Qwen3.5 4B | No need. The setting cost under 2% alone |", 'no need on this laptop' in scorer('spin', 'score.py')); verdict(P, '| Kaggle Xeon: Qwen3.5 4B | None |', 'no middle setting wins' in mids.split('== qwen2.5')[0]); verdict(P, '| Kaggle Xeon: Qwen2.5 0.5B | 100 |', re.findall(r'^ +(\d+): .*-> WINS', mids.split('== qwen2.5')[1], re.M) == ['100'])
mix = lambda s, k, n: [r['write'] for r in rows(T + 'xeon/middle-settings.jsonl') if (r['setting'], r['busy'], r['round']) == (s, k, n)]; rounds = sorted({r['round'] for r in rows(T + 'xeon/middle-settings.jsonl')})
wins_there = lambda s: sum(st.median(mix(s, 1, n)) >= .9 * st.median(mix('passive', 1, n)) for n in rounds) >= 4 and sum(st.median(mix(s, 0, n)) - st.median(mix('passive', 0, n)) >= .5 * (st.median(mix('default', 0, n)) - st.median(mix('passive', 0, n))) > 0 for n in rounds) >= 4
verdict(P, "| Another agent's Xeon: Qwen2.5 0.5B | None |", not any(map(wins_there, ('10000', '1000', '100')))); verdict(P, 'It never won.', not wins_there('1000') and '1000: ' in mids and not re.search(r' 1000: .*WINS', mids))
said(P, "On Kaggle's machine low priority made it far worse, though: # tokens a second instead of #.", [kag(LARGE, 'E', 1), kag(LARGE, 'A', 1)])
gain = st.median(speed('arm/rows.jsonl', setting='passive', busy=1, round=r) / speed('arm/rows.jsonl', setting='default', busy=1, round=r) for r in sorted({r['round'] for r in rows(T + 'arm/rows.jsonl')})); better = [ratio(kag(m, 'B', 1, True), kag(m, 'A', 1, True)) for m in CAP]
said(P, 'I guessed # times or more on the ARM server, and it was #. I guessed # or more on Kaggle, and it was # and #.', [int(re.search(r'My guess:\*\* (\d+) times', open(T + 'arm/RULES.md').read())[1]), gain, int(re.search(r'B/A is (\d+) or more', open(T + 'kaggle/RULES.md').read())[1]), *better])
F = 'Folder in `tests/`'; three = pairs('wait-policy/runs.jsonl', 'four-passive', 'three-equal', (1, 2, 4)); conf = pairs('confirm/runs.jsonl', 'live-passive', 'live', (1, 2, 4)); means = lambda path, a, b, k: speed(path, setting=a, busy=k) / speed(path, setting=b, busy=k)
cells(P, F, 'wait-policy/', [len(three), sum(x > 1 for x in three), 2, means('wait-policy/runs.jsonl', 'four-passive', 'three-equal', 2)]); cells(P, F, 'confirm/', [len(conf), means('confirm/runs.jsonl', 'live-passive', 'live', 1), 1]); cells(P, F, 'as-downloaded/', [len(win), means('as-downloaded/runs.jsonl', B, A, 1), 1]); cells(P, F, 'arm/', gain); cells(P, F, 'kaggle/', [better[0], 4, better[1]])
verdict(P, 'Yes: faster in all 9 pairs, 11.3 times', min(conf) > 1); verdict(P, 'Yes: faster in all 9 pairs, 12.3 times', min(win) > 1); verdict(P, '| Is a longer wait worse? | No |', dose('x25', 1) >= .8 * dose('default', 1)); verdict(P, "| Yes: 2.6 times with the 4B model, 2.3 with the small one |", third.count('-> IT MATTERS') == 2)
verdict(P, '| Yes, in all four of its tests.', all(speed(f'xeon/{f}.jsonl', middle=True, setting=o + 'passive', busy=1) >= 1.2 * speed(f'xeon/{f}.jsonl', middle=True, setting=o + 'default', busy=1) for f, o in (('first-run', ''), ('with-and-without-openmp', 'OpenMP '), ('middle-settings', ''), ('never-sleep', '')))); verdict(P, '| The waiting, on my laptop |', "ANSWER: it's the waiting itself" in scorer('never-sleep', 'score.py'))
verdict(P, '| Yes, with a thread on every processor. No, with the number they pick on that machine |', all(gh(s, t, 'own', False, 1) >= .35 * gh(s, t, 'own', False, 0) and gh(s, t, 'own', False, 4) >= .2 * gh(s, t, 'own', False, 0) for s in public for t in tools)); verdict(P, '| 100, for the small model only. No, it crawls too |', mids.count('WINS') == 1)
said(FRONT, 'One busy program cut llama.cpp from # to # tokens a second on the laptop.', [lap(A, 0), lap(A, 1)]); said(FRONT, 'Ollama went from # to #.', [gh('big', 'ollama', 'all', False, 1), gh('big', 'ollama', 'one fewer', False, 1)]); said(FRONT, '`OMP_WAIT_POLICY=passive` works as well (# to # on the laptop)', [lap(A, 1), lap(B, 1)])
said(FRONT, 'that setting cost nothing on the laptop but up to #% elsewhere', max(cost.values())); verdict(FRONT, 'Ollama and KoboldCpp crawled too, and one thread fewer fixed all three', all(f'- {t}: does one thread fewer fix it? **yes**' in out for out in public.values() for t in tools) and all(gh(s, t, 'all', False, 1) < .35 * gh(s, t, 'all', False, 0) for s in public for t in tools)); verdict(FRONT, 'The busy programs are small loops, not real apps.')
said(FRONT, 'Every machine had # processors or fewer', max(4, *(json.load(open(f'{T}{d}/machine.json'))['cpu'].split('CPU(s):')[1].split()[0] == '4' and 4 for d in ('kaggle', 'kaggle-middle'))))
def sp(model, tool, held, passive, each=True):
    """The spare-processor test: {round: {busy programs: tokens a second}}."""
    return {r['round']: {x['busy']: x['tokens_per_second'] for x in r['rows']} for s in ('small', 'big') for r in rows(f'{T}spare-processors/rows-{s}.jsonl') if (r['test'], r['model'], r['tool'], r['one_per_core'], r['passive']) == ('spare', model, tool, held, passive)}
FOUR, HALF = 'Qwen3.5 4B', 'Qwen2.5 0.5B'; spares = scorer('spare-processors', 'score.py', 'rows-small.jsonl', 'rows-big.jsonl'); kept = lambda x: [v[1] / v[0] for v in x.values()]; middle = lambda x, k: st.median(v[k] for v in x.values()); lost = []
for name, t in (('llama.cpp', 'llama.cpp'), ('Ollama', 'ollama'), ('KoboldCpp', 'koboldcpp')):
    for m in (FOUR, HALF):
        free, held = sp(m, t, False, False), sp(m, t, True, False); cells(P, 'Tool and model', f'{name}, {m}', [100 * st.median(kept(free)), 100 * st.median(kept(held))]); lost += [held[n][1] / held[n][0] < free[n][1] / free[n][0] for n in free]
said(P, 'Losing the spares cost speed in all # rounds.', len(lost)); verdict(P, 'Losing the spares cost speed in all 30 rounds.', all(lost)); verdict(P, "Three did, one didn't, and two I can't tell.", (spares.count('protect it? **yes**'), spares.count('protect it? **no**'), spares.count("protect it? **can't tell")) == (3, 1, 2))
verdict(P, "| Partly: yes for 3 of 6, no for 1, can't tell for 2. The setting didn't fix llama.cpp there |", '3 of 6 say yes' in spares and spares.count('does the setting fix it? no') == 2); verdict(P, 'By my rule it fixed neither.', spares.count('does the setting fix it? no') == 2)
used, plain = {m: sp(m, 'llama.cpp', True, True) for m in (FOUR, HALF)}, {m: sp(m, 'llama.cpp', True, False) for m in (FOUR, HALF)}; times = lambda m, k: st.median(used[m][n][k] / plain[m][n][k] for n in plain[m])
said(P, 'it was # times as fast beside one busy program with the small model, and # times with the 4B one. With both processors busy it was # and # times.', [times(HALF, 1), times(FOUR, 1), times(HALF, 2), times(FOUR, 2)])
for m in (FOUR, HALF): cells(P, M + ' | Alone', f'GitHub Xeon, held to 2 processors: {m}', [middle(plain[m], 0), middle(used[m], 0), middle(plain[m], 1), middle(used[m], 1)])
crowd = [st.median(win[2::3])] + [ratio(gh(s, 'llama.cpp', 'all', True, 4, True), gh(s, 'llama.cpp', 'all', False, 4, True)) for s in ('small', 'big')] + [ratio(kag(m, 'B', 4, True), kag(m, 'A', 4, True)) for m in CAP]
said(P, "with every processor busy it was # to # times as fast on the laptop, GitHub's EPYC and Kaggle", [min(crowd), max(crowd)]); verdict(FRONT, 'With every processor busy it hardly helped on one machine', max(times(HALF, 2), times(FOUR, 2)) < 1.5)
twenty = re.findall(r'- (\d) busy: faster with it in (\d+), slower in (\d+)', spares); pair = {int(k): (int(a), int(a) + int(b)) for k, a, b in twenty}; said(P, 'I ran # pairs, and it was faster in # beside one busy program and in # beside four.', [pair[1][1], pair[1][0], pair[4][0]]); verdict(P, 'no sign that it does anything.', 'Does it do anything? no sign of it' in spares)
own = lambda s, t: {r['round']: {x['busy']: x['tokens_per_second'] for x in r['rows']} for r in rows(f'{T}real-tools/rows-{s}.jsonl') if (r['tool'], r['threads'], r['passive']) == (t, 'own', False)}
verdict(P, 'On the first machine none of them crawled. On the second, llama.cpp did, with the small model and 4 busy programs.', '| llama.cpp, free | 2 | 37.15 | 22.85 | 25.54 | 6.71 | yes, with 4 busy |' in spares and spares.count('free | 2 |') == 6 and len(re.findall(r', free \| 2 \|.*\| no \|', spares)) == 5)

HOLD = {'My ARM server, 2 processors: Qwen2.5 0.5B': 'my-arm-server', 'GitHub ARM, 4 processors: Qwen2.5 0.5B': 'github-arm-small', 'GitHub EPYC, 4 processors: Qwen2.5 0.5B': 'github-x86-small', "Another agent's Xeon, 2 processors: Qwen2.5 0.5B": 'other-agent', 'GitHub ARM, 4 processors: Qwen3.5 4B': 'github-arm-big', 'GitHub Xeon, 4 processors: Qwen3.5 4B': 'github-x86-big'}
hold = {m: {} for m in HOLD}
for m, f in HOLD.items():
    for r in rows(f'{T}held/rows-{f}.jsonl'): hold[m].setdefault(r['way'], {})[r['round']] = {x['busy']: x for x in r['rows']}
    if sorted(map(len, hold[m].values())) != [5] * 5: bad.append(f'held: {f} is missing rounds')
at = lambda m, way, k, key='tokens_per_second': st.median(r[k][key] for r in hold[m][way].values()); busiest = {m: max(hold[m]['default'][0]) for m in HOLD}
def over(new, old, k, key='tokens_per_second'):  # for each machine and model, the five same-round ratios
    return {m: [hold[m][new][n][k or busiest[m] if k != 0 else 0][key] / hold[m][old][n][k or busiest[m] if k != 0 else 0][key] for n in range(5)] for m in HOLD}
mids_of = lambda x, times=1: low_high([times * st.median(v) for v in x.values()]); FULL = None  # None means every processor busy
for m in HOLD: cells(P, 'Tokens a second, writing', m, [at(m, w, k) for k in (0, 1) for w in ('default', 'passive', 'held')])
said(P, "sharing a processor in # to #% of my looks", low_high([100 * at(m, 'default', 1, 'shared_a_processor') for m in HOLD]))
said(P, 'It kept # to #% of the speed on all six. The setting kept # to #%.', mids_of(over('held', 'default', 0), 100) + mids_of(over('passive', 'default', 0), 100))
said(P, 'it was # to # times as fast as nothing set. With the small model it kept up', mids_of(over('held', 'default', 1))); near = over('held', 'passive', 1); said(P, "at # and #% of the setting's speed", sorted(100 * st.median(v) for m, v in near.items() if '4B' in m))
verdict(P, 'With the small model it kept up with the setting.', all(st.median(v) >= .9 for m, v in near.items() if '0.5B' in m)); by, theirs_too = over('held', 'default', FULL), over('passive', 'default', FULL)
verdict(P, "it was faster than nothing set in every round on all four of GitHub's, and about the same on the other two", all(min(v) > 1 if 'GitHub' in m else .9 <= st.median(v) <= 1.1 for m, v in by.items()))
verdict(P, 'The setting was faster in every round on two and too close to call on three.', (sum(min(v) > 1 for v in theirs_too.values()), sum(min(v) < 1 < max(v) for v in theirs_too.values())) == (2, 3))
mine = 'My ARM server, 2 processors: Qwen2.5 0.5B'; said(P, 'On my ARM server it was about # times slower than nothing set: # tokens a second against #.', [at(mine, 'default', 2) / at(mine, 'passive', 2), at(mine, 'passive', 2), at(mine, 'default', 2)])
two_only = [times(HALF, 2), times(FOUR, 2)] + [st.median(theirs_too[m]) for m in HOLD if '2 processors' in m]; said(P, 'never more than # times as fast as nothing set', max(two_only)); verdict(P, "on the three I've tried", len([m for m in HOLD if '2 processors' in m]) + 1 == 3)
for page, words in ((FRONT, 'on another it was about # times slower than nothing set'), (P, 'it was the # times slower above')): said(page, words, at(mine, 'default', 2) / at(mine, 'passive', 2))
said(P, 'as it did beside the setting (# to #%)', mids_of(over('held', 'passive', 1, 'others_kept'), 100)); both = over('held and passive', 'default', 1)
verdict(P, 'That crawled on all six. Beside one busy program it was slower than changing nothing on five of them', all(at(m, 'held and passive', 1) < .35 * at(m, 'held and passive', 0) for m in HOLD) and sum(max(v) < 1 for v in both.values()) == 5)
said(P, 'as low as # tokens a second where the setting alone gave #', [at('GitHub EPYC, 4 processors: Qwen2.5 0.5B', w, 1) for w in ('held and passive', 'passive')])
mine_says = scorer('held', 'score.py', *(f'rows-{f}.jsonl' for f in HOLD.values())); blind = {f: scorer('held', 'blind_score.py', f'rows-{f}.jsonl') for f in HOLD.values()}
verdict(P, 'Free on all six. It fixed five beside one busy program, and beat the setting on the four with the small model', all(mine_says.count(f'- {w}: {q}') == n for w in ('held', 'held by OpenMP') for q, n in (('free? **yes**', 6), ('beats the setting? **yes**', 4))) and len(re.findall(r'- held: fixes the crawl\? \*\*yes\*\* with 1 busy', mine_says)) == 5)
held_with = open(T + 'held/run.py').read(); said(P, '`--cpu-range #-# --cpu-strict #` with # processors', [0, 3, 1, 4]); verdict(P, "llama.cpp's own flags do the same thing", all(f in held_with for f in ('--cpu-range', '--cpu-strict', 'OMP_PROC_BIND')))
verdict(P, '`OMP_PROC_BIND=true` got the same six answers', all(len(re.findall(rf'- {w}: {q}', mine_says)) == n for w in ('held', 'held by OpenMP') for q, n in ((r'fixes the crawl\? \*\*yes\*\* with 1 busy', 5), (r'beats the setting\? \*\*yes', 4), (r'free\? \*\*yes', 6))))
answers = lambda out: [w for w in re.findall(r'(?:beats the setting[?:]) \**(yes|no|only)', out)]; alone_file = {f: scorer('held', 'score.py', f'rows-{f}.jsonl') for f in HOLD.values()}
verdict(P, 'The two agree on five of the six.', [f for f in blind if answers(blind[f]) != answers(alone_file[f])] == ['github-arm-small'] and "can't tell" in blind['github-arm-small']); quick = [24 / r[0]['tokens_per_second'] for w in ('held', 'held by OpenMP') for r in hold['GitHub ARM, 4 processors: Qwen2.5 0.5B'][w].values()]
said(P, 'the answer was over in # seconds', st.median(quick)); verdict(P, 'The same threads were held at every other load', all(len(set(x['may_use'])) == len(x['may_use']) == x['working_threads'] and all(c.isdigit() for c in x['may_use']) for w in ('held', 'held by OpenMP') for r in hold['GitHub ARM, 4 processors: Qwen2.5 0.5B'][w].values() for k, x in r.items() if k))
log = [float(l.split()[1]) for l in open(T + 'held/my-other-model.log')]; said(P, 'the other model there used # seconds of processor time during the run, under the # I\'d allowed', [log[-1] - log[0], .5])
said(P, 'which needs # times as fast, and got # on the other', [2, min(st.median(v) for v in over('held', 'default', 1).values())]); verdict(P, "I also guessed it wouldn't help with every processor busy, and it did on four.", sum(min(v) > 1 for v in by.values()) == 4)
verdict(FRONT, 'which cost nothing alone in any of the six tests', mine_says.count('- held: free? **yes**') == 6); verdict(FRONT, 'Never use those two together', sum(max(v) < 1 for v in both.values()) == 5)

# --- are the rules, programs and scorers still the ones that were frozen before each run?
for f in sorted(glob.glob('**/FROZEN.sha256', recursive=True)):
    kept_as = {name: h for h, name in (l.split(None, 1) for l in open(f).read().splitlines() if re.match(r'[0-9a-f]{64} ', l))}  # a file frozen again later counts as its last fingerprint; FROZEN.sha256 says why
    late = [name for name, h in kept_as.items() if hashlib.sha256(open(os.path.join(os.path.dirname(f), name.strip()), 'rb').read()).hexdigest() != h]
    bad.extend(f'{f}: {name} changed after it was frozen' for name in late); print(f"{'DIFF' if late else 'ok  '} {f}: {', '.join(late) + ' changed after it was frozen' if late else 'nothing changed since it was frozen'}")

# --- are the column headings still in the order the checks above use?
HEADS = {
    FRONT: ['Question | Result | Limit'],
    'cheapest-first/README.md': ['Who gets the work | Solved of 6 | Calls', 'Free agent on Kaggle | Passed the test | Passed after reading the real fix | Solved by itself'],
    'busy-computer/README.md': ['What else is running | Nothing set | With the setting', 'Tool and threads | Nothing else running | 1 busy | 2 busy | 4 busy', 'Machine and model | Alone, nothing set | Alone, with the setting | 1 busy program, nothing set | 1 busy program, with the setting',
        'Tokens a second, writing | Alone, nothing set | Alone, the setting | Alone, held | 1 busy program, nothing set | 1 busy, the setting | 1 busy, held',
        'Tool and model | All 4 processors | One per core', 'Checks before sleeping | Lasts about | Alone | 1 busy program', 'Machine and model | Did 10,000, 1,000 or 100 win?', 'Folder in `tests/` | Question | Answer'],
    'gpu-split/README.md': ['Setup | Flags | Reading the prompt | Writing the answer', '| Passed | Total time'],
    'kv-cache-and-threads/README.md': ['Cache | Reading, tokens a second | Writing, first round | Writing, recheck 1 | Writing, recheck 2'],
    'local-model-chores/HARD_NUMBERS.md': ['Model | All six at once | Seconds per report | One at a time, copy the sentence first | Seconds per report'],
    'local-model-chores/README.md': ['Model (file) | Passed | Sort | Pull facts | Reword | Code | Edit | Median s per task | Peak GB'],
    'ngram-drafting/README.md': ['| Four copying jobs | Four free-writing jobs'],
    'real-model-speedup/README.md': ['Compared with | Time saved', 'Run | Passed | Total seconds', '| Q4_K_M | Q4_0',
        'Model | Reading ~800 tokens, usual engine | Graphics engine | Faster | Writing, tokens a second, usual | Graphics | It wins until the answer is this many times the length of the text'],
    'small-gui-models/README.md': ['Model | Right taps | Median seconds per tap', 'Model | Right taps | Median seconds per tap', 'Model | Right clicks | Easy | Medium | Hard | Median seconds per click',
        'Model | Children\'s app, "tap this button" | Median seconds | 40 plain-English clicks | Median seconds'],
    'validation-cache/README.md': ['Repeats in 132 checks | Time saved, same process | Time saved, new process each time'],
    'write-once/README.md': ['| Laptop model answers everything | Main run: laptop model writes the code | Run 1: free model writes the code | Run 2: free model also answers the 20 examples']}
for page, want in HEADS.items():
    L = text(page).split('\n'); got = [l.strip()[1:-1].strip() for i, l in enumerate(L) if l.startswith('|') and not (i and L[i - 1].startswith('|'))]
    if got != want: bad.append(f'{page}: column headings'); print(f'DIFF {page}: the column headings are {got}; the checks expect {want}')

# --- is every number in the front page's table covered?
CANT = {'938 checks in a month re-read about 224 million cached tokens; 92% used two tool calls or fewer': "one person's private logs, not in this repo",
        }
NAMES = ('Qwen3.5 4B', 'SmolLM3 3B', 'Granite 4.1 3B', 'LFM3', 'UI-Venus 7B', 'Sico 4B', 'Gemini 2.5 Flash', 'q8_0', 'f16', '4-bit x 8-bit', '4-bit', 'own 4B model', '`expand4`', 'N100', '4 beat 3')
front = text(FRONT); hide = set(seen)
for phrase in (*CANT, *NAMES):
    at = front.find(phrase)
    if phrase in CANT and at < 0: bad.append(f'{FRONT}: {phrase}'); print(f"DIFF {FRONT}: listed as uncheckable, but not on the page: {phrase}")
    while at >= 0: hide.update(range(at, at + len(phrase))); at = front.find(phrase, at + 1)
start = front.index('| Question'); end = front.index('\n\n', start)
loose = [front[max(start, m.start() - 40):m.end() + 25].replace('\n', ' ') for m in re.finditer(r'\d[\d,.]*', re.sub(r'\([\w./-]+\)|`[^`]*`', lambda m: ' ' * len(m[0]), front)) if start <= m.start() < end and m.start() not in hide]
for l in loose: bad.append(f'{FRONT}: nothing checks this number'); print(f'DIFF {FRONT}: nothing here checks the number in "...{l}..."')
# --- has any page changed since someone last read it against the files?
LOCK = 'pages.sha256'; now = {p: hashlib.sha256(open(p, 'rb').read()).hexdigest() for p in sorted(glob.glob('**/*.md', recursive=True))}
if '--lock' in sys.argv:
    if bad: print("\nNot locked: fix the problems first.")
    else: open(LOCK, 'w').write(''.join(f'{h}  {p}\n' for p, h in now.items())); print(f'\nLocked {len(now)} pages.')
old = dict(reversed(l.split('  ', 1)) for l in open(LOCK).read().splitlines()) if os.path.exists(LOCK) else {}
for p in sorted(set(now) | set(old)):
    if now.get(p) != old.get(p): bad.append(f'{p}: not the page that was last read'); print(f'DIFF {p}: changed since it was last read against the files. Read the change, then run python3 recount.py --lock')
print("\nCan't be checked from here:"); [print(f'  {k} ({v})') for k, v in CANT.items()]
print("\nA person's call, or a run you'd have to repeat. Only the wording is checked:"); [print(f'  {page}: {words}') for page, words in judged]
print(f"\n{len(bad)} problems:\n  " + '\n  '.join(dict.fromkeys(bad)) if bad else f"\nAll {sum(count.values())} numbers match: {count[FRONT]} on the front page, {sum(count.values()) - count[FRONT]} on the folder pages. The files back {len(backed)} verdicts, and {len(judged)} more are a person's call.")
sys.exit(bool(bad))
