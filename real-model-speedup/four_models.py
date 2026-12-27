"""Time every remaining starter's model on the engine it uses now and on the graphics-chip engine, one server at a time.
Order is old, new, old, new for each model, and every run starts with the chip at 80 C or cooler (it idles in the 70s tonight): this laptop slows itself by a third when hot. A fact hidden in the text must come back, so speed can't be bought with a broken answer."""
import json, os, random, signal, subprocess, sys, time, urllib.request
from pathlib import Path
H = Path.home(); PORT = 18555; OUT = Path(__file__).with_name("timings.jsonl")
OLD, NEW = H / "agents/bin/llama/current/llama-server", H / "agents/bin/llama/b13712-vulkan/llama-server"
MODELS = {"LFM2.5-2.6B": "LFM2.5-2.6B-Q4_K_M.gguf", "SmolLM3-3B": "SmolLM3-3B-Q4_K_M.gguf", "VibeThinker-3B": ("VibeThinker-3B-Q4_K_M.gguf", "VibeThinker-3B.Q4_K_M.gguf"),
          "Qwen3.5-9B": "Qwen3.5-9B-Q4_K_M.gguf"}

def text(lines, seed):
    r = random.Random(seed); things = ["crate", "ladder", "cable", "lamp", "radio", "barrel", "map", "toolbox"]
    rows = [f"Day {n}: the {r.choice(things)} went from shelf {r.randint(1, 30)} to shelf {r.randint(1, 30)}, checked at {r.randint(6, 19)}:{r.randint(10, 59)}." for n in range(1, lines + 1)]
    code = str(r.randint(1000, 9999)); rows.insert(lines // 3, f"Note: the spare door code is {code}.")
    return "\n".join(rows) + "\n\nWhat is the spare door code? Reply with the number only.", code

def chip():
    """Temperature in C and the slowest core's MHz."""
    z = next(p for p in Path("/sys/class/thermal").glob("thermal_zone*") if (p / "type").read_text().strip() == "x86_pkg_temp")
    return int((z / "temp").read_text()) // 1000, round(min(float(l.split(":")[1]) for l in open("/proc/cpuinfo") if l.startswith("cpu MHz")))

def ask(prompt, n):
    body = {"messages": [{"role": "user", "content": prompt}], "temperature": 0, "max_tokens": n, "cache_prompt": False, "chat_template_kwargs": {"enable_thinking": False}}
    q = urllib.request.Request(f"http://127.0.0.1:{PORT}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    r = json.load(urllib.request.urlopen(q, timeout=600)); m = r["choices"][0]["message"]
    return r["timings"], (m.get("content") or "") + (m.get("reasoning_content") or "")

def quiet(name):
    """The resident model is idle (and unloaded, before the big one), so it can't slow this down."""
    pid = subprocess.run(["pgrep", "-f", "llama-server.*8082"], capture_output=True, text=True).stdout.split()
    if not pid: return True
    ticks = lambda: sum(int(x) for x in Path(f"/proc/{pid[0]}/stat").read_text().rsplit(")", 1)[1].split()[11:13])
    a = ticks(); time.sleep(3)
    if ticks() - a > 15: return False
    return "9B" not in name or int(subprocess.run(["ps", "-o", "rss=", "-p", pid[0]], capture_output=True, text=True).stdout or 0) < 900_000  # asleep it keeps about 590 MB; loaded it takes over 2.5 GB

for name, files in MODELS.items():
    if sys.argv[1:] and name not in sys.argv[1:]: continue  # name models to time only those
    path = next((H / "models" / f for f in ([files] if isinstance(files, str) else files) if (H / "models" / f).exists()), None)
    if not path: print(name, "isn't on this laptop", flush=True); continue
    for turn, which in enumerate(("old", "new", "old", "new")):
        t0 = time.time()
        while (not quiet(name) or chip()[0] > 80) and time.time() - t0 < 900: time.sleep(5)
        exe = OLD if which == "old" else NEW
        cmd = [str(exe), "--model", str(path), "--port", str(PORT), "--host", "127.0.0.1", "--threads", "4", "--ctx-size", "8192", "--parallel", "1", "-fa", "on", "--n-gpu-layers", "0"]
        cmd += ["-dev", "Vulkan0", "--load-mode", "none", "--cache-ram", "256", "--ctx-checkpoints", "3"] if which == "new" else ["--no-mmap"]  # the new engine has no --no-mmap
        p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=open(Path(__file__).with_name("server.log"), "w"), env={**os.environ, "LD_LIBRARY_PATH": str(exe.parent)})
        try:
            started = time.time()
            while True:
                try: urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=2); break
                except OSError:
                    if p.poll() is not None or time.time() - started > 240: raise RuntimeError(f"didn't start (exit {p.poll()})")
                    time.sleep(1)
            ask("Say hi.", 4); began = chip()[0]
            for size, lines in (("long", 30), ("short", 3)):
                prompt, code = text(lines, turn // 2); t, said = ask(prompt, 40)
                row = {"model": name, "engine": which, "size": size, "round": turn // 2 + 1, "prompt_tokens": t["prompt_n"], "read_per_s": round(t["prompt_per_second"], 1), "read_s": round(t["prompt_ms"] / 1000, 2),
                       "write_per_s": round(t["predicted_per_second"], 1), "found_code": code in said, "said": said[:200], "start_c": began, "end_c": chip()[0], "end_mhz": chip()[1], "load1": round(os.getloadavg()[0], 1), "at": time.strftime("%T")}
                open(OUT, "a").write(json.dumps(row) + "\n"); print(row, flush=True)
        except Exception as exc:
            print(name, which, "FAILED", type(exc).__name__, exc, flush=True); open(OUT, "a").write(json.dumps({"model": name, "engine": which, "failed": str(exc)[:200]}) + "\n")
        finally:
            p.send_signal(signal.SIGTERM)
            try: p.wait(20)
            except subprocess.TimeoutExpired: p.kill()
print("finished", flush=True)
