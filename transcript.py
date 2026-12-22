"""transcript.py <run> : everything Opus says, a minute at a time, to the branch "log" of the public repository; the page on the branch "site" reads it.
GitHub serves a file for five minutes before it looks again, so nothing is ever rewritten: each minute is a file of its own, each full hour another."""
import json, os, re, subprocess, sys, textwrap, threading, time, urllib.request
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


KO, seen = {}, [0]                          # (turn, kind): the Korean of it


class Captions:
    """The same Korean as closed captions of the YouTube stream: whoever wants them turns them on there. Never prints the address."""
    url, looked, n = None, 0, int(time.time())

    def send(self, t, text):
        try:
            if time.time() - self.looked > 1800:
                from poll import yt
                self.looked = time.time(); key = yt.token(); st = (HERE / "runs/stream-id").read_text().strip()
                self.url = yt.call("GET", "liveStreams", dict(part="contentDetails", id=st), bearer=key)["items"][0]["contentDetails"].get("closedCaptionsIngestionUrl")
            if not self.url: return
            now = time.time(); t = min(now, max(t, now - 50)); self.n += 1; stamp = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(t)) + f".{int(t % 1 * 1000):03d}"
            body = stamp + "\n" + "<br>".join(textwrap.wrap(text, 34)[:4]) + "\n"
            urllib.request.urlopen(urllib.request.Request(self.url + f"&seq={self.n}", data=body.encode(), headers={"Content-Type": "text/plain; charset=UTF-8"}), timeout=10).read()
        except (Exception, SystemExit) as e: print(time.strftime("%H:%M:%S"), "caption:", type(e).__name__, str(getattr(e, "code", ""))[:40], flush=True)


def interpret(at):
    """Beside the main loop: new words are put into Korean as they come."""
    from korean import Interpreter
    cap, translate = Captions(), Interpreter(); translate.open()
    while True:
        try:
            rows, at = entries(at); rows = [e for e in rows if e["k"] in ("play", "handoff") and e["text"].strip()]
            said = [re.sub(r"```python.*?```", "", e["text"], flags=re.S).strip() or "…" for e in rows]
            for i in range(0, len(rows), 8):
                for e, k in zip(rows[i:i + 8], translate(said[i:i + 8])):
                    if k:
                        KO[e["n"], e["k"]] = k
                        if e["k"] == "play" and time.time() - e["t"] < 60: cap.send(e["t"], k)
        except Exception as e: print(time.strftime("%H:%M:%S"), "interpreter:", type(e).__name__, str(e)[:150], flush=True)
        seen[0] = at; time.sleep(.4)


def write(path, rows): p = OUT / path; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")


def push():
    g("add", "-A"); r = g("commit", "-q", "--amend", "-m", "What Opus said, minute by minute") if g("rev-parse", "HEAD").returncode == 0 else g("commit", "-q", "-m", "What Opus said, minute by minute")
    p = g("push", "-q", "-f", "origin", "HEAD:log"); return p.returncode == 0 or p.stderr[-200:]


def main():
    if not (OUT / ".git").exists(): OUT.mkdir(exist_ok=True); g("init", "-q", "-b", "log"); g("config", "user.name", "Herta"); g("config", "user.email", "noreply@localhost"); g("remote", "add", "origin", "https://github.com/ksia2003/opus-plays-ultra-sun.git")
    while not SRC.exists(): time.sleep(1)
    mark = OUT / ".git" / f"at-{RUN}"; at = int(mark.read_text()) if mark.exists() else 0; base = f"{RUN}/"
    threading.Thread(target=interpret, args=(at,), daemon=True).start()
    M = lambda k: OUT / base / f"m/{k}.json"; H = lambda h: OUT / base / f"h/{h}.json"
    while True:
        minute = int(time.time() // 60); time.sleep(max(0, (minute + 1) * 60 - time.time()))      # the minute that just ended
        try:
            rows, at2 = entries(at); end = time.time() + 9
            while seen[0] < at2 and time.time() < end: time.sleep(.3)         # its Korean is usually a few seconds behind
            for e in rows:
                if (e["n"], e["k"]) in KO: e["ko"] = KO.pop((e["n"], e["k"]))
            write(f"{base}m/{minute}.json", rows); at = at2; mark.write_text(str(at))
            if not (OUT / base / "start.json").exists(): write(base + "start.json", dict(minute=minute))
            have = sorted(int(p.stem) for p in (OUT / base / "m").glob("*.json")); now = (minute + 1) // 60
            for h in {k // 60 for k in have if k // 60 < now}:                # every hour that is over gets its file, also one whose end was slept through
                if not H(h).exists(): write(f"{base}h/{h}.json", [e for k in have if k // 60 == h for e in json.loads(M(k).read_text())])
            for k in have:
                if k < minute - 150 and H(k // 60).exists(): M(k).unlink()    # a minute goes only when its hour is safely filed
            ok = push()
        except (OSError, ValueError, subprocess.SubprocessError) as e: ok = f"{type(e).__name__}: {e}"[:200]
        if ok is not True: print(time.strftime("%H:%M:%S"), "not sent:", ok, flush=True)


if __name__ == "__main__": main()
