"""Every command the players have used so far gets a readable line, or none on purpose."""
import ast, glob, json, re, sys
from say import say, QUIET
seen = {}; team = [dict(name="Aria"), dict(name="Volta"), dict(name="Tempo")]
for f in sorted(glob.glob("runs/t[37]/calls.jsonl")):
    for l in open(f):
        d = json.loads(l)
        for c in ((d.get("result") or {}).get("commands") or []) if d.get("kind") == "result" else []:
            m = re.match(r"(\w+)\((.*?)\) -> (.*)$", c, re.S)
            if not m: continue
            try: a = ast.literal_eval(f"({m[2]},)") if m[2] and "=" not in m[2] else ()
            except (SyntaxError, ValueError): a = ()
            try: r = json.loads(m[3])
            except ValueError: r = None
            say(m[1], a, None, team); x = say(m[1], a, r, team, "Route 1")
            if m[1] not in QUIET and m[1] not in ("stick", "advance"): assert x and x["t"], c
            if x: assert isinstance(x["d"], str) and "None" not in x["t"] + x["d"], (c, x); seen.setdefault((x["t"], bool(x["d"])), x["d"])
if len(sys.argv) > 1:
    for (t, _), d in seen.items(): print(f"{t:34} {d}")
print(len(seen), "different lines, all fine")
