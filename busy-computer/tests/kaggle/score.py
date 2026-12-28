#!/usr/bin/env python3
"""Score the third-machine test exactly as RULES.md says. Usage: python3 score.py rows.jsonl

Written before any row was looked at. RULES.md doesn't say what to do when a test was stopped while it was
still reading, so that is decided here: its writing speed is unknown, and that round can't count as a win."""
import json, statistics, sys

CAP = {"qwen3.5-4b": 300, "qwen2.5-0.5b": 120}
ARMS = {"A": "all threads, as downloaded", "B": "all threads, passive", "C": "one fewer, as downloaded",
        "D": "one fewer, passive", "E": "A at nice 10", "F": "B at nice 10"}
LOADS, ROUNDS, WRITE = (0, 1, 2, 4), (0, 1, 2), 24
med = statistics.median


def load(path):
    rows = {}
    for line in open(path):
        r = json.loads(line)
        key = r["model"], r["round"], r["arm"], r["busy"]
        if key in rows:
            sys.exit(f"the same test appears twice: {key}")
        r["bound"] = False
        if r.get("write") is None and r["stopped"] and r.get("read") is not None:
            r["write"], r["bound"] = WRITE / CAP[r["model"]], True  # still writing when it was stopped
        rows[key] = r
    return rows


def pairs(rows, model, top, bottom, busy, field="write"):
    """The same-round ratio top/bottom for each round, or None where either one is unknown."""
    out = []
    for n in ROUNDS:
        a, b = rows.get((model, n, top, busy), {}).get(field), rows.get((model, n, bottom, busy), {}).get(field)
        out.append(a / b if a and b else None)
    return out


def middle(rows, model, arm, busy, field="write"):
    v = [rows[k].get(field) for k in rows if k[0] == model and k[2] == arm and k[3] == busy]
    v = [x for x in v if x is not None]
    return med(v) if v else None


def show(x, digits=2):
    return "  -  " if x is None else f"{x:.{digits}f}"


def score(rows):
    result = {}
    for model in CAP:
        mine = [k for k in rows if k[0] == model]
        want = len(ARMS) * len(LOADS) * len(ROUNDS)
        print(f"\n=== {model}: {len(mine)} of {want} tests")
        if not mine:
            continue
        cut = [k for k in mine if rows[k]["stopped"]]
        print(f"stopped at the {CAP[model]}-second limit: {len(cut)}, {sum(rows[k]['bound'] for k in cut)} of them while writing "
              f"(counted at {WRITE / CAP[model]:.2f} tokens a second, faster than the truth)")
        failed = [k for k in mine if not rows[k]["stopped"] and rows[k].get("write") is None]
        if failed:
            print("FAILED without being stopped:", failed)
        for field in ("write", "read"):
            print(f"median {field}ing speed, tokens a second, with 0 / 1 / 2 / 4 busy programs")
            for a, name in ARMS.items():
                print(f"  {a} {name:28}", "  ".join(f"{show(middle(rows, model, a, k, field)):>7}" for k in LOADS))
        # 1. does it matter
        r1 = pairs(rows, model, "B", "A", 1)
        known = all(x is not None for x in r1)
        matters = known and med(r1) >= 1.2 and all(x > 1 for x in r1)
        print("1. B/A for writing with 1 busy program, each round:", [show(x) for x in r1],
              "-> IT MATTERS" if matters else "-> NOT SHOWN" if known else "-> CAN'T TELL, a speed is unknown")
        for k in (2, 4):
            print(f"   (with {k} busy: {[show(x) for x in pairs(rows, model, 'B', 'A', k)]})")
        # 2. what it costs with nothing else running
        r0 = pairs(rows, model, "B", "A", 0)
        idle = med([x for x in r0 if x is not None]) if any(r0) else None
        print("2. B/A with nothing else running, each round:", [show(x) for x in r0],
              "" if idle is None else f"-> {abs(idle - 1):.0%} {'faster' if idle > 1 else 'slower'}")
        # 3. best all-round at normal priority
        gm = {}
        for a in ARMS:
            v = [middle(rows, model, a, k) for k in LOADS]
            gm[a] = None if any(x is None for x in v) else statistics.geometric_mean(v)
        ranked = sorted((a for a in "ABCD" if gm[a]), key=lambda a: -gm[a])
        best = None
        if len(ranked) == 4:
            lead = gm[ranked[0]] / gm[ranked[1]] - 1
            best = ranked[0] if lead >= 0.05 else f"tie between {ranked[0]} and {ranked[1]}"
            print("3. geometric mean of the four medians:", {a: round(gm[a], 3) for a in ranked}, f"-> {best} (lead {lead:.0%})")
        else:
            print("3. can't rank A to D: a median is missing", {a: gm[a] for a in "ABCD"})
        # 4. what the other programs keep
        print("4. share of their own speed the busy programs kept, with 1 / 2 / 4 of them")
        for a in ARMS:
            print(f"  {a}", "  ".join(f"{(middle(rows, model, a, k, 'others_kept') or 0):7.0%}" for k in LOADS[1:]))
        # 5. why: processor time for the same work, finished tests only
        print("5. processor seconds per test, and times a thread gave up the processor by choice / was pushed off (medians)")
        for a in ARMS:
            cells = []
            for k in LOADS:
                rs = [rows[x] for x in mine if x[2] == a and x[3] == k]
                if not rs:
                    cells.append("-"); continue
                cpu = med([r["cpu_user"] + r["cpu_system"] for r in rs])
                cells.append(f"{cpu:.0f}s {med([r['gave_up_by_choice'] for r in rs]):.0f}/{med([r['pushed_off'] for r in rs]):.0f}"
                             + ("*" if any(r["stopped"] for r in rs) else ""))
            print(f"  {a}", " | ".join(f"{c:>20}" for c in cells))
        print("   (* at least one of those was stopped before it finished, so its processor time is too low)")
        worst = min((a for a in ARMS if gm[a]), key=lambda a: gm[a]) if any(gm.values()) else None
        print("guess: B/A 3 or more ->", "right" if known and med(r1) >= 3 else "wrong or unknown",
              "| costs 5 to 20% idle ->", "right" if idle and 0.05 <= 1 - idle <= 0.20 else "wrong",
              "| D best ->", "right" if best == "D" else "wrong", "| E worst ->", "right" if worst == "E" else "wrong")
        result[model] = {"matters": matters, "ratio_1_busy": r1, "ratio_idle": r0, "best": best, "worst": worst, "gm": gm}
    return result


if __name__ == "__main__":
    score(load(sys.argv[1]))
