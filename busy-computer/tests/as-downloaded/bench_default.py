"""The test in RULES.md. Uses ../confirm/bench_confirm.py and ../bench.py, unchanged."""
import json, os, random, sys, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(H, '..', 'confirm'), os.path.join(H, '..')]
ARGS, sys.argv = sys.argv, sys.argv[:1]
import bench_confirm as c
b = c.b; c.SET = SET = {'four-equal': (4, 0, 100, None, 390), 'four-passive': (4, 0, 100, 'passive', 135)}  # threads, nice, weight, waiting, seconds a block needs
def main(rounds, path):
    out = open(path, 'a')
    for r in range(rounds):
        names = list(SET); random.Random(4000 + r + int(time.time())).shuffle(names)
        for name in names:
            c.quiet_for(SET[name][4]); c.start(name); b.ask(1)
            for k in (0, 1, 2, 4):
                c.away(); quiet = lambda: b.load(k, lambda: time.sleep(5))[1] if k else 0
                before = quiet(); t, rate, m, took = b.load(k, lambda: b.ask(random.randint(10, 10**6))); alone = (before + quiet()) / 2
                d = {'round': r, 'setting': name, 'busy': k, 'write': round(t['predicted_per_second'], 3), 'read': round(t['prompt_per_second'], 1), 'read_n': t['prompt_n'], 'seconds': round(took, 1), 'work': round(rate, 1), 'alone': round(alone, 1), **m, 'chip': b.zone('x86_pkg_temp'), 'at': time.strftime('%H:%M:%S')}
                out.write(json.dumps(d) + '\n'); out.flush(); print(d, flush=True)
            b.run('systemctl', '--user', 'stop', 'bench-model')
if __name__ == '__main__': main(int(ARGS[1]), ARGS[2])
