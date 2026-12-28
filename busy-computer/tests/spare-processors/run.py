#!/usr/bin/env python3
"""Does a tool crawl once its spare processors are gone? The rules are in RULES.md.

    python3 run.py --model small --out rows-small.jsonl
    python3 run.py --model big --out rows-big.jsonl

For Linux on an Intel or AMD processor whose cores run two threads each. It downloads what ../../reproduce.py does.
"""
import argparse, glob, json, os, random, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
import reproduce

WAYS = [('llama.cpp', False, False), ('llama.cpp', True, False), ('llama.cpp', True, True), ('ollama', False, False), ('ollama', True, False), ('koboldcpp', False, False), ('koboldcpp', True, False)]  # tool, one processor per core?, passive?


def one_per_core():
    """The first processor of every core, for taskset."""
    cores = {open(f).read().strip() for f in glob.glob('/sys/devices/system/cpu/cpu[0-9]*/topology/thread_siblings_list')}
    first = sorted(int(c.replace('-', ',').split(',')[0]) for c in cores)
    if not first or len(first) == os.cpu_count(): sys.exit('Every core here runs one thread, so there are no spare processors to take away.')
    return ','.join(map(str, first))


p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument('--model', choices=['small', 'big'], default='small'); p.add_argument('--rounds', type=int, default=5); p.add_argument('--pairs', type=int, default=20, help='Ollama with and without the setting; small model only')
p.add_argument('--tools', default='llama.cpp,ollama,koboldcpp'); p.add_argument('--work'); p.add_argument('--out', default='rows.jsonl')
a = p.parse_args(); tools = a.tools.split(','); hold = ['taskset', '-c', one_per_core()]
print('one per core:', hold[-1], 'of', os.cpu_count(), flush=True); kit = reproduce.prepare(tools, a.model, a.work or tempfile.mkdtemp(prefix='spare-'))
jobs = []
for rnd in range(a.rounds):
    ways = [('spare', rnd, tool, 'own', held, passive) for tool, held, passive in WAYS if tool in tools]; random.Random(1000 * rnd + len(a.model)).shuffle(ways); jobs += ways
if a.model == 'small' and 'ollama' in tools:
    for rnd in range(a.pairs):
        pair = [('ollama pairs', rnd, 'ollama', 'all', False, passive) for passive in (False, True)]; random.Random(7000 + rnd).shuffle(pair); jobs += pair
with open(a.out, 'a') as out:
    for test, rnd, tool, threads, held, passive in jobs:
        row, _ = reproduce.measure(kit, tool, threads, passive, hold if held else ())
        out.write(json.dumps({'test': test, 'round': rnd, 'one_per_core': held, **row}) + '\n'); out.flush()
        print(test, rnd + 1, tool, 'one per core' if held else 'free', 'passive' if passive else '', f"{row.get('working_threads')} threads", reproduce.show(row), flush=True)
