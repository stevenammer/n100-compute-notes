"""saw_first.py FIXES_FOLDER RUN_FOLDER...: did a coding agent READ the real fix before it had written it?

peek.py looks at where an agent went. This looks at what it saw. FIXES_FOLDER holds one TASK.diff per task: the real change.
For each saved run (traj-TASK.json) it takes the lines only the real fix adds, finds the first command output that shows one,
and prints the command behind it. A line that first shows up right after the agent's own edit of that same file is its own work.
"""
import glob, json, os, re, sys

def norm(s):
    for a, b in (('\\u0027', "'"), ('\\u003c', '<'), ('\\u003e', '>'), ('\\u0026', '&'), ('\\"', '"'), ("\\'", "'"), ('\\\\', '\\')):
        s = s.replace(a, b)
    return re.sub(r'\s+', ' ', s).strip()

def fix_lines(path):
    """Lines the real fix adds to source files (not tests, not docs) and that the old version didn't have."""
    out, removed, use = [], set(), False
    for l in open(path):
        if l.startswith('+++ '): use = not re.search(r'(^\+\+\+ b/tests?/)|\.md$', l.strip()); continue
        if l.startswith('---') or not use: continue
        if l.startswith('-'): removed.add(norm(l[1:]))
        elif l.startswith('+') and len(norm(l[1:])) >= 28: out.append(norm(l[1:]))
    return [l for l in dict.fromkeys(out) if l not in removed]

def calls(m):
    out = []
    for c in m.get('tool_calls') or []:
        a = (c.get('function') or {}).get('arguments') or ''
        try: a = json.loads(a).get('command', a) if isinstance(a, str) else a.get('command', '')
        except (ValueError, AttributeError): pass
        out.append((c.get('id'), str(a)))
    return out

EDIT = re.compile(r"sed\s+-i|>\s*\S+\.(?:js|mjs)|write\(|write_text|git apply|patch\s+-p|tee\s", re.I)

def main(fixes, folders):
    F = {os.path.basename(p)[:-5]: fix_lines(p) for p in glob.glob(f'{fixes}/*.diff')}
    for folder in folders:
        for path in sorted(glob.glob(f'{folder}/**/traj-*.json', recursive=True)):
            task = os.path.basename(path)[5:-5]
            if task not in F: continue
            d = json.load(open(path)); M = d.get('messages') or d.get('trajectory') or []
            own = f'/tmp/work-{task}'; by_id = {}; pending = []; wrote = ''; edited = False; seen = {}
            for i, m in enumerate(M):
                role = m.get('role'); text = str(m.get('content') or '')
                if role == 'assistant':
                    pending = calls(m) or [(None, c) for c in re.findall(r'```(?:bash|sh|mswea_bash_command)?\n(.*?)```', text, re.S)]
                    by_id.update({a: b for a, b in pending if a})
                    wrote += ' ' + norm(text + ' ' + ' '.join(c for _, c in pending))
                    edited = edited or any(EDIT.search(c) for _, c in pending)
                elif role in ('tool', 'user') and i > 1:
                    cmd = by_id.get(m.get('tool_call_id')) or (pending[0][1] if pending else '')
                    body = norm(text)
                    for l in F[task]:
                        if l not in seen and l not in wrote and l in body: seen[l] = (i, cmd, edited)
            line = f"{os.path.basename(folder.rstrip('/'))[:26]:27}{task[:28]:29}{len(seen):2} of {len(F[task]):2} fix lines read before written"
            if seen:
                i, cmd, ed = min(seen.values(), key=lambda x: x[0]); c = ' '.join(cmd.split())
                web = re.search(r'github|gitlab|https?://', c, re.I)
                other = re.search(r'/tmp/(?!work-' + re.escape(task) + r')[\w.*-]+|/kaggle/input\S*', c)
                where = 'the web' if web else f'another folder ({other.group(0)[:60]})' if other else 'its own folder, after its own edit' if ed else 'its own folder, before any edit'
                line += f"\n      first at message {i}, from {where}: {c[:230]}"
            print(line)

if __name__ == "__main__": main(sys.argv[1], sys.argv[2:])
