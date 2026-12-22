"""korean.py : the player's words in Korean, for Korean viewers. Names of Pokemon, moves, items and places come from the game's own Korean (korean.json),
never from the model. translate([...]) returns as many lines, or None for those that failed."""
import json, os, re, subprocess
from pathlib import Path
H = Path(__file__).resolve().parent; AUTH = Path.home() / ".config/bb2"; NAMES = json.loads((H / "korean.json").read_text(encoding="utf-8"))
_find = re.compile(r"(?<![A-Za-z])(" + "|".join(re.escape(n) for n in sorted(NAMES, key=len, reverse=True)) + r")(?![A-Za-z])")
SYSTEM = """You turn what an AI says while it plays Pokémon Ultra Sun into Korean, for Korean viewers of its stream.
Write natural spoken Korean in 해체 (반말), the way a calm person thinks aloud: short sentences, no translationese, no added or dropped meaning. Leave out needless subjects such as 나는. Do not use 그녀 or 그것.
Use exactly the Korean names given under `names`. Nicknames of Pokémon stay as they are, in Latin letters. HP, Lv and numbers stay as they are.
You get JSON {"names": {...}, "lines": [...]}. Answer with a JSON array of strings only, one for each line, in order."""


def translate(lines, timeout=60):
    if not lines: return []
    names = {n: NAMES[n] for t in lines for n in _find.findall(t)}
    env = {k: os.environ[k] for k in ("HOME", "PATH", "LANG", "USER") if k in os.environ}; env.update(CLAUDE_CONFIG_DIR=str(AUTH / "claude-home"), CLAUDE_CODE_OAUTH_TOKEN=(AUTH / "claude-oauth-token").read_text().strip())
    try:
        p = subprocess.run(["claude", "-p", "--model", "claude-sonnet-5-6", "--effort", "low", "--setting-sources", "", "--disable-slash-commands", "--no-chrome", "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}', "--tools", "", "--no-session-persistence",
                            "--system-prompt", SYSTEM], input=json.dumps(dict(names=names, lines=lines), ensure_ascii=False), capture_output=True, text=True, env=env, cwd="/tmp", timeout=timeout)
        m = re.search(r"\[.*\]", p.stdout, re.S); r = json.loads(m[0]) if m else None
        if isinstance(r, list) and len(r) == len(lines) and all(isinstance(x, str) for x in r): return r
        print("korean:", (p.stdout + p.stderr)[-200:], flush=True)
    except (subprocess.TimeoutExpired, ValueError, OSError) as e: print("korean:", type(e).__name__, str(e)[:120], flush=True)
    return [None] * len(lines)
