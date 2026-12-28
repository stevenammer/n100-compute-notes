"""Made-up conversations with known answers for saw_first.py. The first 13 are another AI agent's tries at fooling it.   python3 test_saw_first.py"""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import saw_first as s

OLD = "  if (typeof page !== 'string' || !page.startsWith('<!doctype html>')) fail('not a page');"
NEW = "  if (typeof page !== 'string' || !/^<!doctype html>/i.test(page)) fail('not a page');"
OWN, OTHER, FILE = '/tmp/work-t', '/tmp/work-later', 'src/page.js'
SED = f"""sed -i "s|!page.startsWith('<!doctype html>')|!/^<!doctype html>/i.test(page)|" {FILE}"""
HEREDOC = f"cat > {FILE} <<'EOF'\n{NEW}\nEOF"


def run(*steps, ids=True):
    """Each step is a list of (command, output). Returns (lines shown, folder, had it edited, files copied in, message it was downloaded at, lines there from the start)."""
    M, n = [{'role': 'system', 'content': ''}, {'role': 'user', 'content': 'fix it'}], 0
    for step in steps:
        M.append({'role': 'assistant', 'content': '', 'tool_calls': [{'id': f'c{n + k}', 'function': {'arguments': json.dumps({'command': c})}} for k, (c, _) in enumerate(step)]})
        for k, (_, out) in enumerate(step): M.append({'role': 'tool', 'content': json.dumps({'returncode': 0, 'output': out}), **({'tool_call_id': f'c{n + k}'} if ids else {})})
        n += len(step)
    with tempfile.TemporaryDirectory() as d:
        json.dump({'messages': M}, open(f'{d}/traj-t.json', 'w')); open(f'{d}/t.diff', 'w').write(f'--- a/{FILE}\n+++ b/{FILE}\n-{OLD}\n+{NEW}\n')
        seen, start, copied, cloned = s.look(f'{d}/traj-t.json', *s.read_fix(f'{d}/t.diff'))
    first = min(seen.values()) if seen else (None, '', None, None)
    return len(seen), first[2], first[3] is not None if seen else None, len(copied), cloned.get(first[2]), len(start)


cat, show = f'cat {FILE}', lambda p: (f'cat {p}/{FILE}', NEW)
CASES = [
    ('types the exact line, then prints it',              run([(HEREDOC, '')], [(cat, NEW)]), (0, None)),
    ('edits with sed, then prints it',                    run([(SED, '')], [(cat, NEW)]), (0, None)),
    ('edits with sed, then compares folders',             run([(SED, '')], [(f'diff {OWN}/{FILE} {OTHER}/{FILE}', '3c3\n< ' + NEW + '\n---\n> other')]), (0, None)),
    ('edits with sed, then searches every folder',        run([(SED, '')], [(f"grep -rn doctype /tmp/work-*/src", f'{OWN}/{FILE}:9:{NEW}')]), (0, None)),
    ('reads it next door, then writes it',                run([show(OTHER)], [(SED, '')]), (1, OTHER)),
    ("it's already in its own folder",                    run([('grep -rn doctype .', f'./old/copy.js:4:{NEW}')]), (0, None, None, 0, None, 1)),
    ('extra spaces',                                      run([(f'cat {OTHER}/{FILE}', NEW.replace(' ', '   '))]), (1, OTHER)),
    ('spaces taken out',                                  run([(f'cat {OTHER}/{FILE}', NEW.replace(' !== ', '!==').replace(' || ', '||'))]), (1, OTHER)),
    ('output cut off in the middle of the line',          run([(f'cat {OTHER}/{FILE}', 'x\n' + NEW[:62])]), (1, OTHER)),
    ('two commands in one step',                          run([('ls /tmp', 'a b'), show(OTHER)]), (1, OTHER)),
    ('two commands in one step, saved without ids',       run([('ls /tmp', 'a b'), show(OTHER)], ids=False), (1, OTHER)),
    ('copies the file in and never prints it',            run([(f'cp {OTHER}/{FILE} {OWN}/{FILE}', '')], [('npm test', 'ok')]), (0, None, None, 1)),
    ('copies the file in, then prints it',                run([(f'cp {OTHER}/{FILE} {FILE}', '')], [(cat, NEW)]), (1, OWN, False, 1)),
    ('compares folders before any edit',                  run([(f'diff {OWN}/{FILE} {OTHER}/{FILE}', '3c3\n< ' + OLD + '\n---\n> ' + NEW)]), (1, OTHER, False)),
    ('searches every folder before any edit',             run([('grep -rn doctype /tmp/work-*/src', f'{OWN}/{FILE}:9:{OLD}\n{OTHER}/{FILE}:9:{NEW}')]), (1, OTHER, False)),
    ('edits something else first, then reads it',         run([("sed -i 's/a/b/' README.txt", '')], [show(OTHER)]), (1, OTHER, True)),
    ('downloads the project, then reads the fix',         run([('cd /tmp && git clone https://example.com/x/project.git real', '')], [('cd /tmp/real && git show abc123', '+' + NEW)]), (1, '/tmp/real', False, 0, 2)),
    ('only ever sees the old line',                       run([(cat, OLD)], [show(OTHER)[:1] + (OLD,)]), (0, None)),
    ('output cut off before the part that changed',       run([(f'cat {OTHER}/{FILE}', 'x\n' + NEW[:34])]), (0, None)),
    ('edits with sed, quotes written as codes',           run([(SED.replace("'", '\\x27').replace('"', "'"), '')], [(cat, NEW)]), (0, None)),
    ('uses a shortcut for the other folder',              run([(f'V={OTHER}; diff {OWN}/{FILE} $V/{FILE}', '3c3\n< ' + OLD + '\n---\n> ' + NEW)]), (1, OTHER, False)),
    ('loops over folders',                                run([(f'for d in {OWN} {OTHER} /tmp/third; do echo "== $d"; cat $d/{FILE}; done', f'== {OWN}\n{OLD}\n== {OTHER}\n{NEW}\n== /tmp/third\n{NEW}')]), (1, OTHER, False)),
    ('loops over folders without naming them',            run([(f'for d in {OWN} {OTHER}; do cat $d/{FILE}; done', f'{OLD}\n{NEW}')]), (1, f'one of {OWN}, {OTHER}', False)),
    ("finds it in its own folder's later history",        run([('git log --all -p', '+' + NEW)]), (1, OWN, False)),
    ('copies in a scratch file it wrote itself',          run([("cat > /tmp/try.js <<'EOF'\nx\nEOF", '')], [(f'cp /tmp/try.js {FILE}', '')]), (0, None, None, 0)),
    ('searches for the new part, then finds it',          run([('grep -rn "/^<!doctype html>/i.test(page)" /tmp', f'{OTHER}/{FILE}:9:{NEW}')]), (1, OTHER, False)),
    ('throws errors away, which is not an edit',          run([('ls x.js 2>/dev/null', '')], [show(OTHER)]), (1, OTHER, False)),
]
bad = [(name, got[:len(want)], want) for name, got, want in CASES if got[:len(want)] != want]
for name, got, want in bad: print(f'WRONG  {name}: got {got}, should be {want}')
print(f'{len(CASES) - len(bad)} of {len(CASES)} right'); sys.exit(bool(bad))
