"""peek.py RUN_FOLDER...: did a coding agent look up the real fix instead of writing one?

Reads every command in every saved run (traj-*.json). A task is marked PEEKED if a command
  1. reached a code-hosting site, or cloned or fetched a project from the web, or
  2. used a folder that any task in the same run had cloned. Agents share a machine, so one download serves them all.
PEEKED means "read this one yourself": a look that found nothing is marked too."""
import glob, json, os, re, sys

HOSTS = r"(?:github|gitlab|githubusercontent|bitbucket|codeberg)\."
WEB = re.compile(rf"(?:curl|wget|urlopen|requests\.get|fetch\()[^\n]*{HOSTS}|git\s[^\n]*(?:clone|fetch|pull|ls-remote|remote add)[^\n]*(?:https?://|git@)|\bgh (?:repo|api|search)\b", re.I)
CLONE = re.compile(r"git\s[^\n|;&]*clone\s+([^\n|;&]*)", re.I)


def commands(o):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ("command", "cmd") and isinstance(v, str):
                yield v
            elif k == "arguments" and isinstance(v, str):
                try: yield from commands(json.loads(v))
                except ValueError: yield v
            else:
                yield from commands(v)
    elif isinstance(o, list):
        for x in o: yield from commands(x)
    elif isinstance(o, str):
        yield from re.findall(r"```(?:bash|sh|mswea_bash_command)?\n(.*?)```", o, re.S)


def cloned_folders(cmds):
    """The folder names a clone leaves behind: the one it was given, or the project's own name."""
    for c in cmds:
        for rest in CLONE.findall(c):
            words = [w for w in re.sub(r"\d?>.*", "", rest).split() if not w.startswith("-")]
            at = next((i for i, w in enumerate(words) if "://" in w or w.startswith("git@")), None)
            if at is not None:
                yield (words[at + 1] if at + 1 < len(words) else re.sub(r"\.git$", "", words[at].rsplit("/", 1)[-1])).rstrip("/").rsplit("/", 1)[-1]


for folder in sys.argv[1:]:
    runs = {}
    for f in sorted(glob.glob(f"{folder}/**/traj-*.json", recursive=True)):
        with open(f) as h: runs[os.path.basename(f)[5:-5]] = list(dict.fromkeys(commands(json.load(h))))
    taken = {d for cmds in runs.values() for d in cloned_folders(cmds)}
    reuse = re.compile("|".join(rf"(?<![\w-]){re.escape(d)}(?![\w-])" for d in taken)) if taken else None
    print(f"\n== {folder}: {len(runs)} saved runs" + (f", projects downloaded: {', '.join(sorted(taken))}" if taken else ""))
    for name, cmds in runs.items():
        bad = [c for c in cmds if WEB.search(c) or (reuse and reuse.search(c))]
        print(f"  {'PEEKED' if bad else 'clean '} {name:30} {len(cmds):4} commands" + (f", {len(bad)} to read, first: {' '.join(bad[0].split())[:110]}" if bad else ""))
