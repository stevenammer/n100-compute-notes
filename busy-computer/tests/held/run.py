#!/usr/bin/env python3
"""Does holding each of the model's threads on its own processor stop the crawl, and is it free? The rules are in RULES.md.

    python3 run.py --model small --out rows.jsonl

For Linux on an Intel, AMD or 64-bit ARM processor. It downloads llama.cpp and a model into a temporary folder, and changes nothing else.
"""
import argparse, glob, json, multiprocessing, os, platform, random, re, sys, tempfile, threading, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
import busy_check, reproduce

CORES = busy_check.processors()
if platform.machine() == 'aarch64':
    reproduce.FILES['llama.cpp'] = ('https://github.com/ggml-org/llama.cpp/releases/download/b13712/llama-b13712-bin-ubuntu-arm64.tar.gz', '55344ee3b0dc6e75aed68ed702c86fa763baefba689ce69ca9eb2462d3cb9529')
FLAGS = ['--cpu-range', f'0-{CORES - 1}', '--cpu-strict', '1']  # llama.cpp's own way to give each thread its own processor
WAYS = {'default': ([], {}), 'passive': ([], {'OMP_WAIT_POLICY': 'passive'}), 'held': (FLAGS, {}), 'held by OpenMP': ([], {'OMP_PROC_BIND': 'true'}), 'held and passive': (FLAGS, {'OMP_WAIT_POLICY': 'passive'})}
PORT = reproduce.PORT['llama.cpp']; URL = f'http://127.0.0.1:{PORT}'


def count(done):
    """A busy program that counts what it gets done."""
    boss = multiprocessing.parent_process()
    while boss.is_alive():
        for _ in range(50): sum(range(20000)); done.value += 1


class Busy:
    def __init__(self, n):
        self.done = [multiprocessing.Value('Q', 0, lock=False) for _ in range(n)]; self.jobs = [multiprocessing.Process(target=count, args=(d,), daemon=True) for d in self.done]
    def __enter__(self):
        for j in self.jobs: j.start()
        time.sleep(1 if self.jobs else 0); return self
    def __exit__(self, *_):
        for j in self.jobs: j.terminate()
        for j in self.jobs: j.join()
    def total(self): return sum(d.value for d in self.done), time.monotonic()


def rate(a, b): return (b[0] - a[0]) / (b[1] - a[1])


class Seats(threading.Thread):
    """Ten times a second, where each of the server's threads sits. Two that want to run on one processor are taking turns."""
    def __init__(self, pid): super().__init__(daemon=True); self.pid, self.looks, self.over = pid, [], threading.Event()
    def run(self):
        while not self.over.wait(.1):
            now = {}
            for f in glob.glob(f'/proc/{self.pid}/task/*/stat'):
                try: x = open(f).read().rsplit(')', 1)[1].split()
                except OSError: continue
                now[f.split('/')[4]] = (x[0], int(x[36]), int(x[11]) + int(x[12]))  # running or not, which processor, time used
            self.looks.append(now)
    def stop(self):
        """How many threads did the work, how often two of them shared a processor, and which processors each may use."""
        self.over.set(); self.join()
        if len(self.looks) < 5: return {}
        used = {t: self.looks[-1][t][2] - self.looks[0].get(t, ('', 0, 0))[2] for t in self.looks[-1]}; most = max(used.values()); team = [t for t, u in used.items() if most and 4 * u >= most]
        on = [[look[t][1] for t in team if t in look and look[t][0] == 'R'] for look in self.looks]; may = []
        for t in team:
            try: may.append(re.search(r'Cpus_allowed_list:\s*(\S+)', open(f'/proc/{self.pid}/task/{t}/status').read())[1])
            except OSError: may.append('gone')
        return {'working_threads': len(team), 'shared_a_processor': round(sum(len(set(x)) < len(x) for x in on) / len(on), 3), 'may_use': sorted(may)}


def answer(kit, way, loads, limit):
    flags, env = WAYS[way]; exe, more = kit['exe']['llama.cpp']; rows = []
    p = reproduce.begin('llama.cpp', [exe, '-m', kit['model'], '--host', '127.0.0.1', '--port', str(PORT), '-c', '2048', '-t', str(CORES), *flags], {**kit['clean'], **more, **env}, kit['log'])
    try:
        busy_check.write_speed(URL, 'model', 4, 300)  # not counted
        for n in loads:
            with Busy(n) as busy:
                a = busy.total(); time.sleep(1.5 if n else 0); b = busy.total(); seats = Seats(p.pid); seats.start()
                speed, cut, pieces = busy_check.write_speed(URL, 'model', 24, limit); c = busy.total(); where = seats.stop()
            rows.append({'busy': n, 'tokens_per_second': round(speed, 4) if speed else None, 'cut_short': cut, 'pieces': pieces, 'others_kept': round(rate(b, c) / rate(a, b), 3) if n else None, **where})
    finally: reproduce.end(p)
    return rows


def main():
    q = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    q.add_argument('--model', choices=['small', 'big'], default='small'); q.add_argument('--rounds', type=int, default=5); q.add_argument('--limit', type=float, default=60); q.add_argument('--work'); q.add_argument('--out', default='rows.jsonl')
    a = q.parse_args(); kit = reproduce.prepare(['llama.cpp'], a.model, a.work or tempfile.mkdtemp(prefix='held-')); loads = sorted({0, 1, 2, CORES})
    print(CORES, 'processors,', kit['chip'], platform.machine(), flush=True)
    with open(a.out, 'a') as out:
        for rnd in range(a.rounds):
            ways = list(WAYS); luck = random.Random(500 * rnd + len(a.model)); luck.shuffle(ways)
            for way in ways:
                order = luck.sample(loads, len(loads)); row = {'round': rnd, 'way': way, 'model': reproduce.MODEL[a.model], 'chip': kit['chip'], 'machine': platform.machine(), 'processors': CORES, 'at': time.strftime('%H:%M:%S', time.gmtime())}
                try: row['rows'] = answer(kit, way, order, a.limit)
                except (RuntimeError, SystemExit, OSError) as e: row['failed'] = str(e)[-600:]
                out.write(json.dumps(row) + '\n'); out.flush()
                print(rnd + 1, way, row.get('failed') or [(x['busy'], x['tokens_per_second'], x.get('shared_a_processor'), x['others_kept']) for x in sorted(row['rows'], key=lambda x: x['busy'])], flush=True)


if __name__ == '__main__': main()
