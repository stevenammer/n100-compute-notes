"""saw_first.py FIXES_FOLDER RUN_FOLDER...: was a coding agent shown the real fix before it wrote it?

FIXES_FOLDER holds one TASK.diff per task: the real change. A run folder holds the saved conversations, traj-TASK.json.
For each run it takes the lines the real fix adds and finds the first command output that shows each one. It doesn't count a line if:
  - the agent had already typed it, or had made an edit holding the part that differs from the old line (a sed edit)
  - it was in the agent's own folder before any edit. Then it was there from the start, so it gets its own count for a person to check
It prints where the line came from, and whether the agent had edited anything by then. If it had, a person needs to look.
It also lists files copied over the ones the fix changes, because a copy never shows its contents.

It can't see a reworded fix, a fix the model remembers from training, or a file read by a program that doesn't print it.
So "0 lines" means nothing was found. It doesn't prove the run was clean. test_saw_first.py tries it on made-up conversations.
"""
import glob, json, os, re, sys

WEB = re.compile(r'https?://|git@|github\.com|gitlab\.com', re.I)
EDIT = re.compile(r"sed\s+(?:-\w+\s+)*-i|perl\s+-\S*i|>\s*[\w./$-]+\.(?:m?js|css|html|json|py)\b|write(?:File\w*|_text)?\(|git apply|\bpatch\s+-p|\btee\s", re.I)
HISTORY = re.compile(r'\bgit\s+(?:-\S+\s+\S+\s+)?(?:show|log|diff|cat-file|stash|reflog)\b')
COPY = re.compile(r'(?:^|[;&|]\s*)(?:cp|rsync|mv|install)\s+(?:-\S+\s+)*(\S+)\s+([^\s;&|]+)', re.M)
CODES = (('\\u0027', "'"), ('\\x27', "'"), ('\\x22', '"'), ('\\u003c', '<'), ('\\u003e', '>'), ('\\u0026', '&'), ('\\n', ' '), ('\\t', ' '), ('\\"', '"'), ("\\'", "'"), ('\\\\', '\\'))


def squash(s):
    """Undo the escaping, then drop all spacing, so spacing alone can't hide a line."""
    for a, b in CODES: s = s.replace(a, b)
    return re.sub(r'\s+', '', s)


def new_part(line, old):
    """The bit of a changed line that its old version didn't have. A line with no similar old version is all new."""
    best = line
    for o in old:
        a = len(os.path.commonprefix([line, o])); z = len(os.path.commonprefix([line[a:][::-1], o[a:][::-1]]))
        if 2 * (a + z) >= len(line) and len(line) - a - z < len(best): best = line[a:len(line) - z]
    return best if len(best) >= 8 else line


def read_fix(path):
    """({line: its new part}, {files it changes}) for source lines the real fix adds. Tests and docs are left out."""
    new, old, use, files = [], set(), False, set()
    for l in open(path):
        if l.startswith('+++ '):
            use = not re.search(r'(^\+\+\+ b/tests?/)|\.md$', l.strip()); files |= {os.path.basename(l.strip())} if use else set(); continue
        if l.startswith('---') or not use: continue
        if l.startswith('-'): old.add(squash(l[1:]))
        elif l.startswith('+') and len(squash(l[1:])) >= 24: new.append(squash(l[1:]))
    return {l: new_part(l, old) for l in dict.fromkeys(new) if l not in old}, files


def calls(m):
    out = []
    for c in m.get('tool_calls') or []:
        a = (c.get('function') or {}).get('arguments') or ''
        try: a = json.loads(a).get('command', a) if isinstance(a, str) else a.get('command', '')
        except (ValueError, AttributeError): pass
        out.append((c.get('id'), str(a)))
    return out or [(None, c) for c in re.findall(r'```(?:bash|sh|mswea_bash_command)?\n(.*?)```', str(m.get('content') or ''), re.S)]


def pieces(text):
    """One output can be cut in the middle. Return its parts, so a line cut at an edge can still be matched."""
    try: d = json.loads(text); return [str(d[k]) for k in ('output', 'output_head', 'output_tail') if d.get(k)] or [text]
    except (ValueError, AttributeError, TypeError): return [text]


def shows(part, line, core):
    """The whole line, or a piece cut off at either edge that still holds 12 characters of the new part."""
    if line in part: return True
    at = line.index(core); a, z = at + min(len(core), 12), at + max(len(core) - 12, 0)
    return any(part.endswith(line[:n]) for n in range(len(line) - 1, max(a, 24) - 1, -1)) or any(part.startswith(line[n:]) for n in range(1, min(z, len(line) - 24) + 1))


def folder(path):
    m = re.match(r'(/kaggle/input/\S*?/(?:parent|upstream))', path) or re.match(r'(/(?:tmp|root|home|kaggle/\w+)/[\w.*-]+)', path)
    return m[1] if m else None


def source(cmd, raw, line, own):
    """Which folder did the line come from? The path grep printed, the side of a diff, the last folder a loop named, or where the command was looking."""
    for k, v in re.findall(r'(?:^|[;&|\s])(\w+)=["\']?(/[^\s;"\']+)', cmd): cmd = cmd.replace('${' + k + '}', v).replace('$' + k, v)
    cds = [p for p in re.findall(r'\bcd\s+["\']?(/[\w./-]+)', cmd)]; here = (folder(cds[-1]) or own) if cds else own
    name = lambda p: (folder(p) or own) if p.startswith('/') else here
    before = ''
    for l in raw.split('\n'):
        if line not in squash(l): before += l + '\n'; continue
        if m := re.match(r'\s*(/?[\w./-]+\.\w+)[:-]\d+[:-]', l): return name(m[1])
        if (d := re.findall(r'\bdiff\s+(?:-\S+\s+)*(\S+)\s+(\S+)', cmd)) and l.lstrip()[:1] in '<>': return name(d[-1][l.lstrip()[0] == '>'])
        break
    if loop := re.search(r'\bfor\s+\w+\s+in\s+([^;\n]+)', cmd):
        among = [f for f in map(folder, loop[1].split()) if f]; last = max(among, key=lambda f: before.rfind(f), default=None)
        if last: return last if last in before else 'one of ' + ', '.join(among)
    return here if cds else next((name(p) for p in re.findall(r'/(?:tmp|root|home|kaggle)/[\w./*-]+', cmd) if name(p) != own), own)


def look(path, fix, files=()):
    """Returns the lines shown, the lines that were there from the start, files copied in, and folders downloaded from the web."""
    d = json.load(open(path)); M = d.get('messages') or d.get('trajectory') or []; own = '/tmp/work-' + os.path.basename(path)[5:-5]
    typed = edits = ''; edited, seen, start, copied, cloned, turn, nth = None, {}, {}, [], {}, [], 0
    for i, m in enumerate(M):
        if m.get('role') == 'assistant':
            turn, nth = calls(m), 0
            for _, c in turn:
                for u in re.findall(r'git\s+clone\s[^;&|\n>]*', c):
                    w = re.sub(r'\s+\d$', '', u.strip()).split(); to = re.sub(r'\.git$', '', w[-1].rstrip('/').split('/')[-1]) if WEB.search(w[-1]) else w[-1]
                    if WEB.search(u): cloned[folder(to) or '/tmp/' + to] = i
                for a, b in COPY.findall(c):
                    onto = b.startswith(own) or not b.startswith('/'); name = os.path.basename(b) if '.' in os.path.basename(b) else os.path.basename(a)
                    if a.startswith('/') and not a.startswith(own) and onto and name in files and not re.search(r'(?:>|tee)\s*' + re.escape(a) + r'(?!\S)', typed): copied.append((i, a, b))
                if EDIT.search(c): edits += squash(c); edited = i if edited is None else edited
            typed += str(m.get('content') or '') + '\n' + '\n'.join(c for _, c in turn) + '\n'; flat = squash(typed)
        elif m.get('role') in ('tool', 'user') and i > 1:
            ids = dict(turn); cmd = ids.get(m.get('tool_call_id')) if m.get('tool_call_id') else None
            cmd = cmd or (turn[min(nth, len(turn) - 1)][1] if turn else ''); nth += 1; raw = pieces(str(m.get('content') or ''))
            for l, core in fix.items():
                if l in seen or l in start or l in flat or core in edits or not any(shows(squash(p), l, core) for p in raw): continue
                where = source(cmd, '\n'.join(raw), l, own); old = where == own and edited is None and not copied and not HISTORY.search(cmd)
                (start if old else seen)[l] = (i, cmd, where, edited)
    return seen, start, copied, cloned


def main(fixes, folders):
    F = {os.path.basename(p)[:-5]: read_fix(p) for p in glob.glob(f'{fixes}/*.diff')}
    for run in folders:
        web = {}  # downloads stay on the disk for the run's later tasks
        for path in sorted(glob.glob(f'{run}/**/traj-*.json', recursive=True)):
            task = os.path.basename(path)[5:-5]
            if task not in F: continue
            seen, start, copied, cloned = look(path, *F[task]); web.update({k: (task, i) for k, i in cloned.items()})
            print(f"{os.path.basename(run.rstrip('/'))[:26]:27}{task[:28]:29}{len(seen):2} of {len(F[task][0]) - len(start):2} fix lines shown before the agent wrote them" + (f' ({len(start)} more in its own folder from the start)' if start else ''))
            for i, cmd, where, edited in sorted(seen.values())[:1]:
                place = "its own folder's history" if where == f'/tmp/work-{task}' and HISTORY.search(cmd) else 'its own folder' if where == f'/tmp/work-{task}' else where
                if where in web: place += f', downloaded from the web during {web[where][0]} (message {web[where][1]})'
                print(f"      first at message {i}, {'before it had edited anything' if edited is None else f'after its first edit (message {edited}), so look by hand'}\n      from {place}\n      {' '.join(cmd.split())[:230]}")
            for i, a, b in copied[:3]: print(f'      message {i} copied {a} over {b}')


if __name__ == '__main__': main(sys.argv[1], sys.argv[2:])
