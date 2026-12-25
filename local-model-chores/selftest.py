"""Every grader must pass a right answer and fail an empty one."""
import json, re, ast
from tasks import T
assert not any(t['grade']('') for t in T), 'empty answer passed'
good = {'count_vowels': 'def count_vowels(s): return sum(c in "aeiou" for c in s.lower())'}
t = next(t for t in T if 'count_vowels' in t['prompt']); assert t['grade']('```python\n' + good['count_vowels'] + '\n```'), 'good code failed'
t = next(t for t in T if t['fam'] == 'edit'); rows = json.loads(t['prompt'].split('\n')[1]); st = re.search(r'to "(\w+)"', t['prompt']).group(1)
assert t['grade'](json.dumps([dict(r, status=st) for r in rows]))
assert next(t for t in T if t['fam'] == 'classify')['grade']('confirmation')
assert next(t for t in T if t['fam'] == 'rewrite')['grade']("We're unable to ship your order until Friday.")
assert next(t for t in T if t['fam'] == 'extract')['grade']('{"name":"Dana Reyes","company":"Contoso","date":"March 3","amount":420}')
print('graders ok')
