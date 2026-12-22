"""transcript.py <run> : everything Opus says, a minute at a time, to the branch "log" of the public repository; the page on the branch "site" reads it.
GitHub serves a file for five minutes before it looks again, so nothing is ever rewritten: each minute is a file of its own, each full hour another."""
import json, os, re, subprocess, sys, time
from pathlib import Path
RUN = sys.argv[1]; HERE = Path(__file__).resolve().parent; SRC = HERE / "runs" / RUN / "calls.jsonl"; OUT = HERE.parent / "gen7-log"
PRIVATE = re.compile("ksi" + r"a2|seo" + r"nin|gm" + r"ail|/home/\w|users\\\\|/mnt/c", re.I)
g = lambda *a: subprocess.run(["git", "-C", str(OUT), *a], capture_output=True, text=True, timeout=50)


def entries(start):
    """(the new lines as entries, where the file was read to)"""
    out = []
    with open(SRC, encoding="utf-8") as f:
        f.seek(start)
        while True:
            at = f.tell(); l = f.readline()
            if not l.endswith("\n"): return out, at
            d = json.loads(l); k = d.get("kind")
            if k in ("play", "handoff"): e = dict(n=d["n"], t=round(d["t"]), k=k, effort=d.get("effort"), s=(d.get("use") or {}).get("seconds"), text=d.get("reply") or "")
            elif k == "result": r = d.get("result") or {}; e = dict(n=d["n"], t=round(d["t"]), k=k, text="\n".join(c if len(c) < 420 else c[:420] + "…" for c in r.get("commands") or []) + (f"\n{r['error'][-400:]}" if r.get("error") else ""))
            elif k == "vote": e = dict(n=d["n"], t=round(d["t"]), k=k, text=json.dumps(dict(question=d["question"]["question"], votes=d["votes"]), ensure_ascii=False))
            else: continue
            if not PRIVATE.search(e["text"]): out.append(e)


def write(path, rows): p = OUT / path; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")


def push():
    g("add", "-A"); r = g("commit", "-q", "--amend", "-m", "What Opus said, minute by minute") if g("rev-parse", "HEAD").returncode == 0 else g("commit", "-q", "-m", "What Opus said, minute by minute")
    p = g("push", "-q", "-f", "origin", "HEAD:log"); return p.returncode == 0 or p.stderr[-200:]


def main():
    if not (OUT / ".git").exists(): OUT.mkdir(exist_ok=True); g("init", "-q", "-b", "log"); g("config", "user.name", "Herta"); g("config", "user.email", "noreply@localhost"); g("remote", "add", "origin", "https://github.com/ksia2003/opus-plays-ultra-sun.git")
    while not SRC.exists(): time.sleep(1)
    mark = OUT / ".git" / f"at-{RUN}"; at = int(mark.read_text()) if mark.exists() else 0; base = f"{RUN}/"
    while True:
        minute = int(time.time() // 60); time.sleep(max(0, (minute + 1) * 60 - time.time()))      # the minute that just ended
        rows, at2 = entries(at); hour = minute // 60; write(f"{base}m/{minute}.json", rows)
        if not (OUT / base / "start.json").exists(): write(base + "start.json", dict(minute=minute))
        if minute % 60 == 59:
            write(f"{base}h/{hour}.json", [e for k in range(hour * 60, minute + 1) if (OUT / base / f"m/{k}.json").exists() for e in json.loads((OUT / base / f"m/{k}.json").read_text())])
            for k in range(hour * 60 - 120, hour * 60 - 60): (OUT / base / f"m/{k}.json").unlink(missing_ok=True)      # that hour has had a file of its own for long
        ok = push(); at = at2; mark.write_text(str(at))
        if ok is not True: print(time.strftime("%H:%M:%S"), "push:", ok, flush=True)


if __name__ == "__main__": main()
