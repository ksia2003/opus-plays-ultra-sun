"""Plays Pokemon Sun with Opus: asks for one piece of code at a time and has the PC host run it.

  player.py <run folder> [--turns N] [--minutes M] [--effort medium] [--goal TEXT]

The folder keeps everything a later start needs: calls.jsonl, note.md, session.json. Touch <folder>/stop to end after a turn.
"""
import argparse, json, os, re, select, subprocess, sys, threading, time, uuid
from pathlib import Path
import poll

HERE = Path(__file__).resolve().parent
AUTH = Path.home() / ".config/bb2"
PC_PYTHON = "/mnt/c/Users/player/AppData/Local/Programs/Python/Python313/python.exe"
PC_DIR = "C:\\Users\\player\\poke3ds\\t\\"
MODEL = "claude-opus-5-6"
CONTEXT, PICTURES = 150_000, 20e6     # hand over at whichever comes first: tokens, or bytes of pictures. Measured 12-22 on CLI 2.1.354: 24 MB of
                                      # base64 pictures in a session is fine, at 30 MB the CLI drops early ones and the whole cache is written again
PRICE = dict(input=4, output=20, read=.2, w5=5, w1=8)      # dollars a million tokens; reproduces the CLI's own bill of 12-22 to the last digit
DEPTH = ["low", "medium", "high", "xhigh", "max"]
CODE = re.compile(r"^```python[ \t]*\n(.*?)^```[ \t]*$", re.S | re.M)


# ---------------------------------------------------------------- the PC
def host(request, seconds=60, tries=6):
    """One request to the PC host. The same id is sent again after a dropped line, so nothing runs twice."""
    request = dict(request, id=request.get("id") or uuid.uuid4().hex); why = ""
    for k in range(tries):
        try:
            p = subprocess.run(["pc-run", PC_PYTHON, PC_DIR + "ask.py", str(seconds + 60)], input=json.dumps(request) + "\n", capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=seconds + 90)
            line = next((x for x in p.stdout.splitlines() if x.startswith("{")), None)
            if line:
                r = json.loads(line)
                if "host_error" in r: raise RuntimeError(r["host_error"])
                return r
            why = p.stderr[-600:]
        except subprocess.TimeoutExpired: why = "timeout"
        time.sleep(min(30, 3 * 2 ** k))
    raise RuntimeError(f"the PC host did not answer: {why}")


# ---------------------------------------------------------------- the player
class Player:
    """One Claude CLI process per session, fed over stdin, so the conversation and its cache stay put."""

    def __init__(self, folder, system, effort):
        self.folder, self.system, self.effort, self.proc = folder, system, effort, None
        try: s = json.loads((folder / "session.json").read_text())
        except OSError: s = {}
        self.id, self.started, self.pictures, self.context = s.get("id") or str(uuid.uuid4()), s.get("started", False), s.get("pictures", 0), s.get("context", 0)
        self.usd, self.clock, self.since = s.get("usd", 0), s.get("clock", 0), time.time(); self.said = s.get("said", 0); self.slot = s.get("slot", 0)      # over the whole run, sessions and restarts included

    def view(self): return dict(model="Opus 5.6", effort=self.effort, usd=round(self.usd, 2), clock=round(self.clock + time.time() - self.since), rest=False)

    def save(self): (self.folder / "session.json").write_text(json.dumps(dict(id=self.id, started=self.started, pictures=self.pictures, context=self.context, said=self.said, slot=self.slot, usd=round(self.usd, 4), clock=round(self.clock + time.time() - self.since))))

    def fresh(self): self.close(); self.id, self.started, self.pictures, self.context = str(uuid.uuid4()), False, 0, 0; self.save()

    def think(self, effort):
        """The depth of the next answer. The CLI takes it only at its start; measured 12-22: the cache stays whole across a change."""
        if effort != self.effort: self.close(); self.effort = effort

    def close(self):
        if self.proc:
            self.proc.stdin.close()
            try: self.proc.wait(5)
            except subprocess.TimeoutExpired: self.proc.kill(); self.proc.wait()
            self.proc = None

    def open(self):
        env = {k: os.environ[k] for k in ("HOME", "PATH", "LANG", "USER") if k in os.environ}
        env.update(CLAUDE_CONFIG_DIR=str(AUTH / "claude-home"), CLAUDE_CODE_OAUTH_TOKEN=(AUTH / "claude-oauth-token").read_text().strip(), DISABLE_AUTO_COMPACT="1",
                   CLAUDE_CODE_PROMPT_CACHE_TTL="1h", CLAUDE_CODE_MESSAGES_PROMPT_CACHE_TTL="5m")
        cwd = self.folder / "cwd"; cwd.mkdir(exist_ok=True)
        self.proc = subprocess.Popen(["claude", "-p", "--model", MODEL, "--effort", self.effort, "--input-format", "stream-json", "--output-format", "stream-json", "--verbose", "--setting-sources", "",
                                      "--disable-slash-commands", "--no-chrome", "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}', "--tools", "", "--permission-mode", "dontAsk",
                                      "--system-prompt", self.system, "--resume" if self.started else "--session-id", self.id],
                                     cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=open(self.folder / "cli.err", "ab"), bufsize=0)
        self.buffer = b""

    def _events(self, until):
        while True:
            while b"\n" in self.buffer:
                line, self.buffer = self.buffer.split(b"\n", 1)
                if line.startswith(b"{"): yield json.loads(line)
            left = until - time.time()
            if left <= 0: raise TimeoutError("no answer in time")
            if select.select([self.proc.stdout], [], [], min(left, 5))[0]:
                d = os.read(self.proc.stdout.fileno(), 1 << 16)
                if not d: raise RuntimeError("the CLI ended")
                self.buffer += d

    def ask(self, text, pictures=(), seconds=None):
        seconds = seconds or dict(max=1800, xhigh=900, high=480).get(self.effort, 300)      # it thinks as long as it needs: at 600 a plan for Ultra Necrozma was cut off and thrown away (12-24)
        content = [dict(type="text", text=text)]
        for label, data in pictures: content += [dict(type="text", text=f"[{label}]"), dict(type="image", source=dict(type="base64", media_type="image/jpeg", data=data))]
        if not self.proc: self.open()
        t0 = time.time(); said, use = [], {}
        try:
            self.proc.stdin.write((json.dumps(dict(type="user", message=dict(role="user", content=content))) + "\n").encode())
            for e in self._events(t0 + seconds):
                if e["type"] == "assistant":
                    said += [c["text"] for c in e["message"]["content"] if c["type"] == "text"]; use = e["message"].get("usage") or use
                if e["type"] == "result":
                    if e.get("is_error"): raise RuntimeError(str(e.get("result"))[:500])
                    use = e.get("usage") or use; break
        except BaseException:
            if self.proc: self.proc.kill(); self.proc.wait(); self.proc = None
            if not self.started: self.id = str(uuid.uuid4())      # the CLI may already have filed the unanswered one under the old id
            raise
        self.started = True; self.pictures += sum(len(d) for _, d in pictures)
        w = use.get("cache_creation") or {}; u = dict(input=use.get("input_tokens", 0), output=use.get("output_tokens", 0), read=use.get("cache_read_input_tokens", 0), w5=w.get("ephemeral_5m_input_tokens", 0), w1=w.get("ephemeral_1h_input_tokens", 0))
        usd = sum(u[k] * PRICE[k] for k in PRICE) / 1e6; self.context = sum(u.values()); self.said = u["output"]; self.usd += usd; self.save()
        return "".join(said).strip(), dict(u, seconds=round(time.time() - t0, 1), usd=round(usd, 4))


def parse(reply):
    """(thought, code, seconds, error)"""
    m = CODE.search(reply)
    if not m: return reply[:500], None, 0, "No Python code block was found, so nothing was run."
    code = m[1]; s = re.search(r"^# seconds:[ \t]*(\d+)", code, re.M)
    return reply[:m.start()].strip(), code, min(270, max(5, int(s[1]))) if s else 180, None


HANDOFF = "This conversation is getting long and a new one will take over. Write the note it will continue from. The new conversation gets only this note, the last lines of dialogue and the current state of the game. Write plain text in English, no code, under 6,000 characters: progress so far, what to do next, and what you have learned (coordinates of places, how the commands behave). Drop what no longer matters. The note saved now:\n\n"


def main():
    a = argparse.ArgumentParser(); a.add_argument("folder", type=Path); a.add_argument("--turns", type=int, default=10**9); a.add_argument("--minutes", type=float, default=1e9)
    a.add_argument("--backup", default="", help="save-state slots (1-10) to rotate through for crash recovery, as 1,2,3"); a.add_argument("--nuzlocke", action="store_true"); a.add_argument("--effort", default="high"); a.add_argument("--battle-effort", default="xhigh", help="for the turns of trainer battles"); a.add_argument("--goal", default="Play the story through to the end and become the Champion."); a = a.parse_args()
    F = a.folder; F.mkdir(parents=True, exist_ok=True); (F / "stop").unlink(missing_ok=True)
    system = (HERE / "manual.md").read_text(encoding="utf-8").replace("{GOAL}", a.goal).replace("{NUZLOCKE}", (HERE / "nuzlocke.md").read_text(encoding="utf-8") if a.nuzlocke else "")
    me = Player(F, system, a.effort); t0 = time.time(); log = F / "calls.jsonl"; n = max((json.loads(x).get("n", 0) for x in log.open()), default=0) if log.exists() else 0; end = n + a.turns; saved = lost = broke = 0; wish = None; inside = time.time()

    def write(**k):
        with log.open("a", encoding="utf-8") as f: f.write(json.dumps(k, ensure_ascii=False) + "\n")

    crashed = []

    def guard(done):
        """Thinking can take minutes. The game is looked at meanwhile, and brought back when it has died."""
        while not done.wait(12):
            alive = 0
            for _ in range(2):
                try: alive = alive or host(dict(op="perf"), 10, tries=1).get("perf")
                except (RuntimeError, OSError, ValueError): pass
                if alive or done.wait(2): break
            if alive or done.is_set(): continue
            print("the game died while the player was thinking", flush=True); crashed.append(time.time()); recover()

    def recover():
        out = subprocess.run([str(HERE / "recover.sh"), str(me.slot)], capture_output=True, text=True, errors="replace").stdout[-600:]; print(out, flush=True); write(n=n, t=time.time(), kind="recover", slot=me.slot, out=out)

    def ask(text, pics=()):
        done = threading.Event(); g = threading.Thread(target=guard, args=(done,)); g.start()
        try: return _ask(text, pics)
        finally: done.set(); g.join()

    def _ask(text, pics=()):
        for k in range(10**9):                       # a usage limit or an outage is waited out, however long
            try: return me.ask(text, pics)
            except (RuntimeError, TimeoutError, BrokenPipeError) as e:
                write(n=n, t=time.time(), failed=str(e)); print("ask failed:", e, flush=True)
                if (F / "stop").exists(): raise SystemExit(0)
                time.sleep(min(600, 5 * 3 ** min(k, 5)))

    def pc(q, seconds=60):
        """The PC host, whatever it takes. Code whose answer is lost for good is not run again: the player is told instead."""
        q = dict(q, run=F.name, nuzlocke=a.nuzlocke, id=uuid.uuid4().hex); kept = []
        for k in range(10**9):
            try:
                r = host(q, seconds, tries=3)
                if (r.get("state") or {}).get("scene") == "unreadable":      # the code's own result is safe; only the game has gone silent
                    if q["op"] == "run": kept.append(r.get("result"))
                    q = dict(q, op="run"); raise RuntimeError("the game gives no answer: " + r["state"]["why"])
                if kept and "result" not in r: r["result"] = dict(kept.pop() or {}, note="The game crashed after this and was restarted from a backup up to a few minutes old. Go on from the current state.")
                return r
            except RuntimeError as e:
                write(n=n, t=time.time(), pc_failed=str(e)[-600:]); print("PC failed:", str(e)[-300:], flush=True)
                if (F / "stop").exists(): raise SystemExit(0)
                if q["op"] == "run": q = dict(op="observe", run=F.name, id=uuid.uuid4().hex); seconds = 60
                recover(); time.sleep(min(300, 20 * k))

    r = pc(dict(op="observe")); told = F / "untold.json"      # the last result, when a stop came before the player heard it
    message = json.loads(told.read_text()) if told.exists() else {}; late = []
    if isinstance(message, list): message, late, *w = message; wish = w[0] if w else "max" if "strategy_time" in message else None      # how deep it was going to think is part of it: a restart had made the plan for Ultra Necrozma a shallow one (12-24)
    if late: r["images"] = late
    while n < end and time.time() - t0 < a.minutes * 60 and not (F / "stop").exists():
        if me.context > CONTEXT or me.pictures >= PICTURES or broke >= 2 or (F / "handover").exists() and me.started:      # a cache that keeps breaking costs more than starting over
            broke = 0; (F / "handover").unlink(missing_ok=True)      # touch <folder>/handover to ask for one
            note, use = ask(HANDOFF + r["note"]); n += 1; write(n=n, t=time.time(), kind="handoff", use=use, reply=note)
            if note: r["note"] = pc(dict(op="note_write", text=note))["note"]
            me.fresh()
        if not me.started:
            seen = pc(dict(op="observe")); tale = seen["story"]
            message = dict(**({"note": r["note"]} if r["note"] else {}), **({"story_so_far": tale} if tale else {}), **({"plan": seen["plan"]} if seen["plan"] else {}), **({"functions_you_defined_earlier": seen["functions"]} if seen["functions"] else {}), **message)
        message["state"] = r["state"]; pics = r["images"]; notice = F / "notice"      # what changed about the commands since the last turn, never how to play
        if notice.exists(): message["commands_changed"] = notice.read_text(encoding="utf-8").strip()
        deep = r["state"].get("scene") == "battle" and not r["state"].get("wild"); want = me.effort; me.think(max(wish or a.effort, a.battle_effort if deep else a.effort, key=DEPTH.index))      # a wish makes it deeper, never shallower than the moment calls for
        if want != me.effort: pc(dict(op="view", view=me.view()))
        before = me.context - me.said if me.started else 0
        reply, use = ask(json.dumps(message, ensure_ascii=False), pics); n += 1; told.unlink(missing_ok=True); "commands_changed" in message and notice.unlink(missing_ok=True)
        thought, code, seconds, bad = parse(reply); w = re.search(r"^# think:[ \t]*(high|xhigh|max)\b", code or "", re.M); wish = w and w[1]
        print(f"\n#{n} {me.effort} {use['seconds']}s ctx {me.context} ${use['usd']} | {thought}\n{code}", flush=True)
        broke = broke + 1 if before and before - use["read"] > 2000 else 0
        if broke: lost += 1; print(f"cache broke: {before - use['read']} tokens written again, {me.pictures / 1e6:.1f} MB of pictures, break {lost}", flush=True)
        write(n=n, t=time.time(), kind="play", effort=me.effort, use=use, cache_lost=max(0, before - use["read"]) if before else 0, input=message, pictures=[k for k, _ in pics], reply=reply)
        if crashed: crashed.clear(); message = dict({k: v for k, v in message.items() if k != "state"}, crash="The game crashed while you were thinking and was restarted from a backup a few minutes old at most. Your last code was not run. Look at the current state and go on."); r = pc(dict(op="observe")); continue
        if (message.get("state") or {}).get("nuzlocke", {}).get("team") == "over":      # it has heard that nobody is left, and has said its last words
            pc(dict(op="view", view=dict(me.view(), thought=thought or reply[:400], busy=False, now=""))); print("THE RUN IS OVER: nobody is left", flush=True); write(n=n, t=time.time(), kind="over"); me.save(); me.close(); return
        if bad: message = dict(reply_error=bad); r = pc(dict(op="observe")); continue
        r = pc(dict(op="run", code=code, seconds=seconds, thought=thought, view=me.view()), seconds); message = dict(result={k: v for k, v in r["result"].items() if v and k != "reports"} if "result" in r else dict(reason="lost", error="The connection to the game broke while this ran, so its result is unknown. Go on from the current state; the game may be back where it was a few minutes ago."))
        if r.get("ask"):
            q = r["ask"]; v = poll.ask(q["question"], q["options"], q["seconds"], lambda **k: pc(dict(op="view", view=k)))
            message["chat_vote"] = dict(question=q["question"], votes=v) if v and any(v.values()) else dict(question=q["question"], outcome="no_votes" if v else "nobody_watching"); write(n=n, t=time.time(), kind="vote", question=q, votes=v)
        if r.get("strategy"): calm = r["strategy"].pop("by_itself", False); message["strategy_time"] = dict(r["strategy"], how="The game waits. Think the whole team over against what lies ahead, decide, save the outcome with plan_write(), and carry it out."); wish = "xhigh" if calm else "max"      # somebody new alone is no battle: three minutes of the deepest thought over it left the stream standing (12-23). A loss, and every session the player calls, gets all there is
        told.write_text(json.dumps([message, r["images"], wish], ensure_ascii=False))
        print("   ->", json.dumps(message, ensure_ascii=False)[:1500], flush=True); write(n=n, t=time.time(), kind="result", result=r.get("result"))
        if a.backup and time.time() - saved > 180 and r["state"].get("scene") == "field":
            slots = a.backup.split(","); k = int(slots[int(time.time() // 180) % len(slots)]); ok = pc(dict(op="save_state", slot=k))["reply"]; write(n=n, t=time.time(), kind="backup", slot=k, accepted=ok); saved = time.time()
            if ok: me.slot = k; me.save()            # only a backup that was made is one to come back to
            if time.time() - inside > 1200:              # the game's own save too, now and then: the one thing that survives a change of emulator settings
                x = pc(dict(op="game_save")).get("reply"); write(n=n, t=time.time(), kind="game_save", reply=x); inside = time.time() if x == "saved" else inside
    # a tool swap takes seconds and need not be seen
    me.save(); pc(dict(op="view", view=dict(me.view(), rest=((F / "stop").read_text() if (F / "stop").exists() else "").strip() not in ("roll", "swap")))); me.close(); print("ended", n, flush=True)


if __name__ == "__main__": main()
