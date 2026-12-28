#!/usr/bin/env python3
"""Works out the answers RULES.md asks for.   python3 score.py rows-*.jsonl"""
import collections, json, statistics, sys

WAYS = ['default', 'passive', 'held', 'held by OpenMP', 'held and passive']; mid = statistics.median


def tables(files):
    """{(machine, chip, model): {way: {round: {busy: row}}}}, leaving out failed runs and held runs that weren't held."""
    out = collections.defaultdict(lambda: collections.defaultdict(dict)); left_out = collections.Counter()
    for r in (json.loads(l) for f in files for l in open(f)):
        key, rows = (r['machine'], r['chip'], r['processors'], r['model']), {x['busy']: x for x in r.get('rows', [])}
        def apart(x): return len(set(x['may_use'])) == len(x['may_use']) > 1 and all(p.isdigit() for p in x['may_use'])
        if r.get('failed') or not all(x['tokens_per_second'] for x in rows.values()): left_out[key, r['way'], 'failed'] += 1
        elif r['way'].startswith('held') and not all(apart(x) for x in rows.values() if x.get('may_use')): left_out[key, r['way'], 'not held'] += 1
        else: out[key][r['way']][r['round']] = rows
    return out, left_out


def main(files):
    T, left_out = tables(files)
    for (machine, chip, cores, model), S in sorted(T.items()):
        loads = sorted({n for way in S.values() for rows in way.values() for n in rows}); full = loads[-1]
        enough = lambda *ways: all(len(S.get(w, {})) >= 5 for w in ways)
        speed = lambda w, n: mid(rows[n]['tokens_per_second'] for rows in S[w].values())
        ratio = lambda new, old, n: [S[new][r][n]['tokens_per_second'] / S[old][r][n]['tokens_per_second'] for r in sorted(set(S[new]) & set(S[old]))]
        keeps = lambda w, n: mid(rows[n]['tokens_per_second'] / rows[0]['tokens_per_second'] for rows in S[w].values())
        crawls = lambda w: [n for n, limit in ((1, .35), (full, .2)) if keeps(w, n) < limit]
        print(f'\n### {model} on {chip} ({machine}, {cores} processors)\n\n| Tokens a second, writing | ' + ' | '.join('Nothing else running' if n == 0 else f'{n} busy' for n in loads) + ' | Crawls? |\n|' + '---|' * (len(loads) + 2))
        for w in WAYS:
            if S.get(w): print(f'| {w} | ' + ' | '.join(f'{speed(w, n):.2f}' for n in loads) + ' | ' + ("can't tell" if not enough(w) else 'yes, with ' + ' and '.join(map(str, crawls(w))) + ' busy' if crawls(w) else 'no') + ' |')
        for title, field in (('What the busy programs keep', 'others_kept'), ('How often two of the model\'s threads shared a processor', 'shared_a_processor')):
            print(f'\n| {title} | ' + ' | '.join(f'{n} busy' for n in loads if n or field != 'others_kept') + ' |\n|' + '---|' * (len(loads) + (field != 'others_kept')))
            for w in WAYS:
                if S.get(w): print(f'| {w} | ' + ' | '.join(f'{mid(v):.0%}' if (v := [rows[n][field] for rows in S[w].values() if rows[n].get(field) is not None]) else '?' for n in loads if n or field != 'others_kept') + ' |')
        print()
        for w in ('held', 'held by OpenMP'):
            if not enough(w, 'default', 'passive'): print(f"- {w}: can't tell (fewer than five good rounds)"); continue
            fixed = {n: mid(q := ratio(w, 'default', n)) >= 2 and min(q) > 1 for n in crawls('default')}; free = mid(ratio(w, 'default', 0)); near = {n: mid(ratio(w, 'passive', n)) for n in (0, 1, full)}
            print(f"- {w}: fixes the crawl? " + ('nothing to fix' if not fixed else ', '.join(f"{'**yes**' if ok else 'no'} with {n} busy ({mid(ratio(w, 'default', n)):.1f} times as fast)" for n, ok in fixed.items())))
            print(f"- {w}: free? {'**yes**' if free >= .97 else 'no'} ({free:.0%} of the speed with nothing else running; the setting has {mid(ratio('passive', 'default', 0)):.0%})")
            good = {n: near[n] >= .9 for n in (1, full)}; first = free >= .97 and fixed.get(1, True) and good[1]
            print(f"- {w}: beats the setting? " + ('**yes**' if first and all(fixed.values()) and good[full] else 'only with 1 busy program' if first else 'no') + f' (against the setting: {near[0]:.2f} times its speed alone, {near[1]:.2f} with 1 busy, {near[full]:.2f} with every processor busy)')
        if enough('default', 'held') and 1 in crawls('default'):
            seen = {w: mid(rows[1].get('shared_a_processor', 0) for rows in S[w].values()) for w in ('default', 'held')}
            print(f"- The model's own threads taking turns explains the crawl with 1 busy? {'**yes**' if seen['default'] > .5 and seen['held'] < .05 else 'no'} (they shared a processor in {seen['default']:.0%} of looks by default, {seen['held']:.0%} held)")
    for (key, way, why), n in sorted(left_out.items(), key=str): print(f'Left out: {n} runs of {way} on {key[1]} with {key[3]}: {why}')


if __name__ == '__main__': main(sys.argv[1:])
