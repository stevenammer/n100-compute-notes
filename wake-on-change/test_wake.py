import json, subprocess, sys, pathlib, time
W = str(pathlib.Path(__file__).with_name("wake.py"))
def run(tmp, *a, **k):
    return subprocess.run([sys.executable, W, "--state", str(tmp/"s.json"), *a], capture_output=True, text=True, timeout=30, **k)
def test_first_look_is_a_baseline(tmp_path):
    (tmp_path/"f").write_text("a\nb\n")
    assert run(tmp_path, "--source", f"x=cat {tmp_path}/f", "--once").returncode == 3
def test_only_new_lines_wake(tmp_path):
    f = tmp_path/"f"; f.write_text("a\n"); s = ["--source", f"x=cat {f}", "--once"]
    run(tmp_path, *s); f.write_text("c\na\n"); r = run(tmp_path, *s)
    assert (r.returncode, r.stdout) == (0, "NEW x: c\n")
    assert run(tmp_path, *s).returncode == 3
def test_returning_item_is_not_news(tmp_path):
    f = tmp_path/"f"; s = ["--source", f"x=cat {f}", "--once"]
    for t in ("a\n", "", "a\n"):
        f.write_text(t); r = run(tmp_path, *s)
    assert r.returncode == 3
def test_empty_baseline_then_item(tmp_path):
    f = tmp_path/"f"; f.write_text(""); s = ["--source", f"x=cat {f}", "--once"]
    run(tmp_path, *s); f.write_text("a\n"); assert run(tmp_path, *s).returncode == 0
def test_failure_is_loud_and_keeps_state(tmp_path):
    f = tmp_path/"f"; f.write_text("a\n"); s = ["--source", f"x=cat {f}", "--once"]
    run(tmp_path, *s); f.unlink(); r = run(tmp_path, *s)
    assert r.returncode == 4 and "BROKEN x" in r.stdout
    f.write_text("a\nb\n"); assert "NEW x: b" in run(tmp_path, *s).stdout
def test_one_broken_source_does_not_hide_news(tmp_path):
    f = tmp_path/"f"; f.write_text("a\n"); s = ["--source", "bad=false", "--source", f"x=cat {f}", "--once"]
    run(tmp_path, *s); f.write_text("a\nb\n"); r = run(tmp_path, *s)
    assert r.returncode == 0 and "NEW x: b" in r.stdout and "BROKEN bad" in r.stdout
def test_wakes_while_waiting(tmp_path):
    f = tmp_path/"f"; f.write_text("a\n")
    p = subprocess.Popen([sys.executable, W, "--state", str(tmp_path/"s"), "--every", "0.1", "--source", f"x=cat {f}"], stdout=subprocess.PIPE, text=True)
    time.sleep(1); assert p.poll() is None
    f.write_text("a\nb\n"); assert p.communicate(timeout=10)[0] == "NEW x: b\n" and p.returncode == 0
def test_damaged_state_stops_instead_of_forgetting(tmp_path):
    (tmp_path/"s.json").write_text("{oops"); r = run(tmp_path, "--source", "x=echo a", "--once")
    assert r.returncode not in (0, 3) and (tmp_path/"s.json").read_text() == "{oops"
