"""What each command looks like on the broadcast: who or what it is about, and how it turned out. say(name, args, result, team, place) gives
dict(k=icon, t=title, d=detail), or None for the small motions nobody needs to read."""
import re
FOOD = dict(PP=0)
WALK = dict(battle_started="A wild Pokémon appears!", scene_started="Something happens here", blocked="The way is blocked", no_floor_here="No way there", no_floor_at_pixel="No way there")
QUIET = {"wait", "screen", "press", "tap", "tap_text", "story"}
PLAIN = dict(area_map=("nav", "Studying the map"), see=("think", "Taking a closer look"), party=("menu", "Checking the team"), bag=("menu", "Checking the bag"), boxes=("pc", "Looking through the boxes"), pc=("pc", "Rearranging the boxes"),
             save_game=("note", "Saving the game"), heal=("heal", "Healing at the Pokémon Center"), shop=("item", "Shopping"), run=("run", "Running away"), note_write=("note", "Writing a note to remember"), plan_write=("note", "Writing the team plan"),
             strategy_time=("think", "Strategy time"), ask_chat=("talk", "Asking the chat"))
TOLD = re.compile(r"fainted|caught|broke free|broke out|Aargh|Argh|Shoot|almost|critical|super effective|not very effective|doesn.t affect|no effect|missed|grew to|learned|evolved|defeated|flinch|paraly|poison|burn|asleep|confus", re.I)


def _short(t, n=88): t = re.sub(r"\s+", " ", str(t)).strip(); return t if len(t) <= n else t[:n - 1].rsplit(" ", 1)[0] + "…"


def _best(log):
    """The line of a battle turn worth reading: someone falls, something is caught, else how the blow landed, else the last."""
    for p in (r"fainted|caught|evolved|You defeated", r"broke free|Aargh|Argh|Shoot|almost|missed|no effect|doesn.t affect", r"critical|super effective|not very effective"):
        hit = [x for x in log if re.search(p, x, re.I)]
        if hit: return _short(hit[-1])
    return _short(log[-1]) if log else ""


def say(name, args, result=None, team=(), place=None):
    r = result if isinstance(result, dict) else {}; o = r.get("outcome"); log = r.get("log") or []; a = list(args)
    who = lambda n: team[n - 1]["name"] if isinstance(n, int) and 0 < n <= len(team) else ""
    if name in QUIET: return None
    if name in ("go", "walk_to", "stick"):
        if name == "stick" and o != "battle_started" and result is not None: return None
        return dict(k="nav", t="Walking", d=(place or "A new place") if o == "new_area" else WALK.get(o, ""))
    if name == "tilt": return dict(k="nav", t="Steering", d="")
    if name == "talk":
        t = r.get("text") or []; n = t[0] if len(t) > 1 and len(t[0]) <= 14 and t[0][-1:] not in ".!?…," else ""
        return dict(k="talk", t=f"Talking to {n}" if n else "Talking to someone", d="Nobody answers" if o in ("no_reply", "nobody_there") else "")
    if name == "advance" and result is not None and not log: return None          # nothing was said
    if name == "advance": return dict(k="talk", t="Reading", d=_best(log) if any(TOLD.search(x) for x in log) else _short(log[-1]) if log else "")
    if name == "choose": return dict(k="talk", t="Answering", d=f"“{_short(r['option'], 60)}”" if r.get("option") else "")
    if name == "move": return dict(k="battle", t=str(a[0]) if a else "Attack", d=_best([x for x in log if not re.search(r" used ", x)] or log))
    if name == "switch": return dict(k="switch", t=f"{who(a[0]) or 'Another'}, go!" if a else "Switching", d=_best(log) if log else "")
    if name == "ball": return dict(k="ball", t=f"Throwing a {a[0] if a else 'Poké Ball'}", d=_short(r.get("why", "")) if o == "refused" else _best(log))
    if name == "take_held": return dict(k="item", t="Taking back an item", d=str(r.get("item", "")) if o == "taken" else "")
    if name in ("item", "use_item", "give_item", "teach"):
        w = who(a[1]) if len(a) > 1 else ""; c = (r.get("changed") or [{}])[0]; d = ""
        if c.get("hp") and c["hp"][0] != c["hp"][1]: d = f"HP {c['hp'][0]} → {c['hp'][1]}"
        elif c.get("level") and c["level"][0] != c["level"][1]: d = f"Level {c['level'][0]} → {c['level'][1]}"
        elif o in ("no_effect", "not_usable_here"): d = "It has no effect" if o == "no_effect" else "It can't be used here"
        elif log or r.get("said"): d = _short((log or r["said"])[-1])
        return dict(k="item", t=f"{a[0]} for {w}" if a and w else str(a[0]) if a else "Using an item", d=d)
    if name == "pick_up": return dict(k="item", t="Picking up an item", d=_best([x for x in r.get("said") or [] if re.search(r"found|obtained", x)]))
    if name == "enter": return dict(k="nav", t="Going through a door", d=(place or "A new place") if o == "new_area" else "It stays shut" if o == "door_did_not_open" else "")
    if name == "report_problem": return dict(k="talk", t="Calling the maintainer", d=_short(a[0]) if a else "")
    if name == "roto_loto": return dict(k="item", t="Trying the Roto Loto", d=", ".join(r.get("got") or {}))
    if name == "fish": return dict(k="item", t="Fishing", d="A bite!" if o == "battle_started" else _best(r.get("said") or []) if o == "picked_up" else _short((r.get("said") or [""])[-1]))
    if name == "swap_party": q = r.get("party") or []; return dict(k="switch", t="Changing the order", d=f"{q[0]} leads" if q else "")
    if name == "type_name": return dict(k="note", t="Choosing a name", d=f"“{a[0]}”" if a else "")
    if name == "ride": return dict(k="run", t=f"Poké Ride: {a[0]}" if a else "Poké Ride", d=_short(r.get("why") or ""))
    if name == "fly": return dict(k="nav", t=f"Flying to {a[0]}" if a else "Looking where to fly", d="")
    if name in PLAIN:
        k, t = PLAIN[name]; d = ""
        if name == "heal" and o: d = "Everyone is healthy again" if o == "healed" else ""
        if name == "shop" and r.get("bought"): d = _short(", ".join(f"{b['count']}× {b['item']}" for b in r["bought"] if b.get("outcome") == "bought"))
        if name == "ask_chat" and a: d = _short(a[0])
        return dict(k=k, t=t, d=d)
    return None
