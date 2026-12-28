"""Validate the frozen four-round design before choosing a runtime setting."""
import collections
import hashlib
import itertools
import json
import math
from pathlib import Path

BASE = Path(__file__).resolve().parent
DESIGN = set(itertools.product(range(4), ("live", "three-equal", "two-equal", "three-mid"), (0, 1, 2, 4)))


def load(path):
    hashes = {parts[1]: parts[0] for line in (BASE / 'FROZEN.sha256').read_text().splitlines()
              if len(parts := line.split()) == 2}
    for name in ('RULES.md', 'bench.py'):
        if hashlib.sha256((BASE / name).read_bytes()).hexdigest() != hashes.get(name):
            raise ValueError(f'{name} differs from the frozen experiment')
    rows = []
    for line, raw in enumerate(Path(path).read_text().splitlines(), 1):
        try:
            r = json.loads(raw)
            key = r['round'], r['setting'], r['busy']
            if type(key[0]) is not int or type(key[2]) is not int or key not in DESIGN:
                raise ValueError('unexpected setting, load or round')
            for name in ('read', 'write', 'p99', 'work', 'alone'):
                x = r[name]
                if type(x) not in (int, float) or not math.isfinite(x) or x < 0:
                    raise ValueError(f'invalid {name}')
            if not r['read'] or not r['write'] or (r['busy'] and not r['alone']):
                raise ValueError('missing throughput or busy baseline')
        except (KeyError, ValueError, TypeError, OverflowError) as exc:
            raise ValueError(f'row {line}: {exc}') from exc
        rows.append(r)
    counts = collections.Counter((r['round'], r['setting'], r['busy']) for r in rows)
    duplicates = [k for k, n in counts.items() if n > 1]
    if duplicates:
        raise ValueError(f'duplicate measurements: {duplicates}')
    return rows, sorted(DESIGN - counts.keys())
