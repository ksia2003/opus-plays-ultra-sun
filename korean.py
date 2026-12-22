"""korean.py : the player's words in Korean, for Korean viewers. Names of Pokemon, moves, items and places come from the game's own Korean (korean.json),
never from the model. Interpreter()([...]) returns as many lines, or None for those that failed."""
import json, os, re, select, subprocess, time
from pathlib import Path
H = Path(__file__).resolve().parent; AUTH = Path.home() / ".config/bb2"; NAMES = json.loads((H / "korean.json").read_text(encoding="utf-8"))
_find = re.compile(r"(?<![A-Za-z])(" + "|".join(re.escape(n) for n in sorted(NAMES, key=len, reverse=True)) + r")(?![A-Za-z])")
SYSTEM = """You turn what an AI says while it plays Pokémon Ultra Sun into Korean, for Korean viewers of its stream.
Write natural spoken Korean in 해체 (반말), the way a calm person thinks aloud: short sentences, no translationese, no added or dropped meaning. Leave out needless subjects such as 나는. Do not use 그녀 or 그것.
Use exactly the Korean names given under `names`. Nicknames of Pokémon stay as they are, in Latin letters. HP, Lv and numbers stay as they are.
You get JSON {"names": {...}, "lines": [...]}. Answer with a JSON array of strings only, one for each line, in order."""


class Interpreter:
    """One CLI process kept open, since starting it is what takes the time. A new one now and then, so that its past does not pile up."""
    def __init__(self, model="claude-haiku-5-5", turns=40): self.model, self.turns, self.p, self.n = model, turns, None, 0

    def open(self):
        env = {k: os.environ[k] for k in ("HOME", "PATH", "LANG", "USER") if k in os.environ}; env.update(CLAUDE_CONFIG_DIR=str(AUTH / "claude-home"), CLAUDE_CODE_OAUTH_TOKEN=(AUTH / "claude-oauth-token").read_text().strip())
        self.p = subprocess.Popen(["claude", "-p", "--model", self.model, "--input-format", "stream-json", "--output-format", "stream-json", "--verbose", "--setting-sources", "", "--disable-slash-commands", "--no-chrome", "--strict-mcp-config",
                                   "--mcp-config", '{"mcpServers":{}}', "--tools", "", "--no-session-persistence", "--system-prompt", SYSTEM], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env, cwd="/tmp", bufsize=0)
        self.n, self.buffer = 0, b""

    def close(self):
        if self.p: self.p.kill(); self.p.wait(); self.p = None

    def ask(self, text, timeout):
        if self.p is None or self.p.poll() is not None or self.n >= self.turns: self.close(); self.open()
        self.n += 1; self.p.stdin.write((json.dumps(dict(type="user", message=dict(role="user", content=[dict(type="text", text=text)]))) + "\n").encode()); end = time.time() + timeout
        while time.time() < end:
            while b"\n" in self.buffer:
                l, self.buffer = self.buffer.split(b"\n", 1); e = json.loads(l) if l.startswith(b"{") else {}
                if e.get("type") == "result":
                    if e.get("is_error"): raise RuntimeError(str(e.get("result"))[:120])
                    return e.get("result") or ""
            if select.select([self.p.stdout], [], [], .5)[0]:
                d = os.read(self.p.stdout.fileno(), 1 << 16)
                if not d: raise RuntimeError("the CLI ended")
                self.buffer += d
        raise TimeoutError

    def __call__(self, lines, timeout=25):
        if not lines: return []
        names = {n: NAMES[n] for t in lines for n in _find.findall(t)}
        for _ in range(2):
            try:
                out = self.ask(json.dumps(dict(names=names, lines=lines), ensure_ascii=False), timeout); m = re.search(r"\[.*\]", out, re.S); r = json.loads(m[0]) if m else None
                if len(lines) == 1 and isinstance(r, list) and len(r) > 1 and all(isinstance(x, str) for x in r): r = [" ".join(r)]      # it likes to answer sentence by sentence
                if isinstance(r, list) and len(r) == len(lines) and all(isinstance(x, str) for x in r): return r
                print("korean:", out[-160:].replace("\n", " "), flush=True)
            except (TimeoutError, RuntimeError, ValueError, OSError) as e: print("korean:", type(e).__name__, str(e)[:120], flush=True); self.close()
        return [None] * len(lines)
