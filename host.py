"""Game host: stays up next to the emulator, runs the player's Python there, and answers with what happened.

One request a line of JSON over localhost TCP. A request id is answered from memory when it is asked again, so a
dropped connection never repeats a move.
"""
import ast, base64, contextlib, ctypes, ctypes.wintypes, glob, io, json, math, os, re, socket, socketserver, struct, subprocess, sys, threading, traceback
from PIL import Image, ImageChops, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import boot
from boot import time, _real
from addr import A
import game as G, ui, menu, fight, town, guard, pcbox, nuzlocke, say, strategy

PORT = 45990
DATA = os.path.join(HERE, "..", "run"); os.makedirs(DATA, exist_ok=True)
N = menu.N
IMG = (600, 360)                     # the upper screen as the player gets it
K = IMG[0] / 400                     # picture pixels per game pixel
MOST = 9000                          # characters of command results sent back for one run


class Stop(BaseException):
    """Ends the player's code from inside a command. Not an Exception, so the player's own try cannot swallow it."""


class Run:
    deadline = None; thread = None; log = []; images = []; acted = False; wild = False; trainer = False; boss = False; options = []; intro = None; rules = None; sheet = None; known = None; due = []; filed = None; ask = None; dark = None; mount = None; facing = None


R = Run()

# ---------------------------------------------------------------- time limit
_rq = boot.rq


def gate():
    if boot.silent[0] >= 3 and R.deadline and threading.get_ident() == R.thread: boot.silent[0] = 0; R.deadline = None; raise Stop("game_silent")
    if R.deadline and threading.get_ident() == R.thread and time.time() > R.deadline: R.deadline = None; raise Stop("time_limit")


def rq(*a, **k): gate(); return _rq(*a, **k)


boot.rq, boot.gate = rq, gate        # every read, press and picture goes through here


def _interrupt():
    """For code that never touches the game again (a plain endless loop)."""
    if R.deadline: R.deadline = None; ctypes.pythonapi.PyThreadState_SetAsyncExc(ctypes.c_ulong(R.thread), ctypes.py_object(Stop))


# ---------------------------------------------------------------- pictures
def _jpeg(im):
    b = io.BytesIO(); im.save(b, "JPEG", quality=85)
    with open(os.path.join(DATA, f"pic-{int(time.time()) // 5 % 60:02}.jpg"), "wb") as f: f.write(b.getvalue())      # the last few minutes of what the player saw, for diagnosis
    return base64.b64encode(b.getvalue()).decode()


def _field_picture():
    im = boot.screens()[0].resize(IMG, Image.LANCZOS); m = G.CAM.read(); d = ImageDraw.Draw(im)
    if m is not None:
        for i, f in G.actors():
            q = G.project(m, f)
            if q and 0 < q[0] < 400 and 0 < q[1] < 240:
                x, y = q[0] * K, q[1] * K; w = 7 * len(str(i)) + 5
                d.rectangle((x - w / 2, y - 7, x + w / 2, y + 7), fill=(255, 230, 0)); d.text((x - w / 2 + 3, y - 6), str(i), fill=(0, 0, 0))
    return im


def _both_picture():
    a, b = boot.screens(); im = Image.new("RGB", (400, 480)); im.paste(a.resize((400, 240), Image.LANCZOS), (0, 0)); im.paste(b, (40, 240)); return im


# ---------------------------------------------------------------- commands for the player
g = None


def _names(p): return [dict(slot=i + 1, name=m["name"], species=N["species"][m["species"]], level=m["level"], hp=f'{m["hp"]}/{m["max_hp"]}', moves={N["moves"][a]: b for a, b in zip(m["moves"], m["pp"])}) for i, m in enumerate(p)]


def _fight():
    """The battle in front of us, or None. The records outlive the battle, so something must also be on screen."""
    b = fight.state()
    if b and b["message"]: _heard(b["message"])
    if b and b["foes"]: R.facing = b["foes"][0]["name"]
    if b and b["foes"] and not R.wild and not R.trainer: R.wild = _is_wild(b)      # two trainers at once do leave something there (12-23: the Golf Buddies' Oricorio used up Hano Grand Resort)
    return b if b and (b["foes"] or b["mine"] or b["message"] or b["menu"]) else None


def _is_wild(b):
    """The game keeps a wild Pokemon's own data where a trainer's battle leaves nothing."""
    m = G.mon(boot.rd(FOE, 0x1E4)); return bool(m) and any(f["name"] == N["species"][m["species"]] for f in b["foes"])


def _heard(line):
    """The first line of a battle is up for a second at this speed: whoever sees it files it."""
    if re.search(r"\bwild\b.*appeared|never seen this Pok|challenged by|aura flared to life", line): _note_wild([line]); R.intro = line


def _note_wild(log, over=False):
    if any(re.search(r"\bTotem\b|aura flared to life", t) for t in log or []): R.boss = True
    if over:
        if any(re.search(r"^You defeated |\bfor winning!", t) for t in log or []) and R.rules: R.rules.mistaken()      # only a trainer pays
        _late(log); R.wild = R.boss = R.trainer = False; _end(any("Gotcha!" in t or t.endswith(" was caught!") for t in log or [])); return              # the next battle is a trainer's until its first line says otherwise
    for t in log or []:
        if re.search(r"\bwild\b|never seen this Pok", t, re.I): R.wild, R.trainer = True, False      # Rotom's word about a new species stood in 22 battles of this run, all of them wild; it can hide the line that says so
        if re.search(r"challeng|would like to battle|sent out", t, re.I) and not re.search(r"\bwild\b", t, re.I):
            R.wild, R.trainer = False, True
            if R.rules: R.rules.mistaken()
    if any(re.search(r"^.+ was caught!", t) for t in log or []): _late(log)      # the battle is not "over" yet while the naming goes on (12-23: Sandygast)


def _late(log):
    """The end of a battle tells for certain that it was a wild one. When nobody saw it begin (a species never met before is announced by Rotom instead of
    "A wild ... appeared!", 12-23: Wimpod, Steenee), the place is written down now."""
    if not R.rules or R.rules.battle or not _place(): return
    t = "\n".join(log or []); c = re.search(r"^(.+?) was caught!", t, re.M) or "Gotcha!" in t and R.facing and re.match("(.+)", R.facing); m = c or re.search(r"The wild (.+?) fainted!", t) or "got away safely" in t.lower() and R.facing and re.match("(.+)", R.facing)
    if not m or m[1] not in N["species"]: return
    n = N["species"].index(m[1]); foe = G.mon(boot.rd(FOE, 0x1E4)); key = foe["key"] if foe and foe["species"] == n else f"?{m[1]}"
    if c: R.rules.caught(_place(), m[1], key); return
    _own(); z = {k for k, _ in menu.bag()["z"]}; R.rules.meet(_place(), m[1], key, 1, n, R.boss or R.rules.closed_at(_place(), z)); R.rules.over(False)


def _nowhere(r):
    """The place reads 0,0,0 while a battle or a cut has us; a read that fails says nothing."""
    try: return r.get("pos") == [0, 0, 0] or not G.pos().any()
    except Exception: return False


def _settled(r):
    """A walk that ended in a black screen: say whether we came out somewhere else or an event took over."""
    if r["outcome"] in ("arrived", "closest_reachable", "blocked", "time", "no_floor_here", "not_picked_up", "door_did_not_open", "no_reply") and g.foot is not None and _nowhere(r): r["outcome"] = "scene_started"      # we stand nowhere: a battle or a cut took us in the very last step
    if r["outcome"] not in ("scene_started", "new_area"): return r
    r.pop("left", None)
    t0 = time.time()
    while time.time() - t0 < 8:
        g.place = G.banner(True) or g.place
        if fight.mons() and _fight(): r["outcome"] = "battle_started"; break
        if G.windows(): r["outcome"] = "message_opened"; break
        p = G.pos()
        if p.any() and G.CAM.get() is not None:
            time.sleep(.4); q = G.pos()
            if math.dist(p, q) < 1 and math.dist(q, g.foot) > 600 and menu.in_field(): r["outcome"] = "new_area"; break
            if math.dist(q, g.foot) < 600 and time.time() - t0 > 3: break
        time.sleep(.2)
    else: r["outcome"] = "scene_started"
    r["pos"] = G.pos().round().tolist(); return r


def _afoot():
    """A battle that ended with a catch and its naming ends without a word. Whoever walks is out of it."""
    if (R.wild or R.boss or R.trainer or R.rules and R.rules.battle) and G.pos().any() and G.CAM.get() is not None and not _fight(): R.wild = R.boss = R.trainer = False; _end()


def ride(name):
    """Mount a Ride Pokemon by part of its name; the same call dismounts."""
    r = menu.ride(name)
    if r["outcome"] == "riding": who = r.pop("who", name).split()[0].lower(); R.mount = None if R.mount == who else who; g.run = not R.mount or R.mount == "lapras"; r.update({} if R.mount else dict(outcome="dismounted"))      # B means something else to the others: Tauros charges, Stoutland searches
    return r


def _held(hold):
    """Buttons to keep down while moving, given as "B" or ["B"]; None when there is no such button."""
    h = [hold] if isinstance(hold, str) else list(hold or ()); return tuple(h) if all(b in boot.B and b not in ("A", "X", "START", "SELECT") for b in h) else None


def go(x, z, y=None, hold=None):
    h = _held(hold)
    if h is None: return dict(outcome="no_such_button", buttons=["B", "L", "R", "Y"])
    _afoot(); g.hold = h
    try: return _in_the_way(_settled(g.go(x, z, y)))
    finally: g.hold = ()


def _in_the_way(r):
    """A walk that stuck says who stands right there: on a bridge or in a door it is mostly a person, and no way round will come of trying again."""
    if r["outcome"] == "blocked" and r.get("pos"):
        p = r["pos"]; near = [i for i, f in G.actors(G.np.array(p, float)) if math.hypot(f[0] - p[0], f[2] - p[2]) < 170]
        if near: r["people_right_here"] = near
    return r
def walk_to(px, py): _afoot(); return _settled(g.walk_to(px / K, py / K))
def talk(id): _afoot(); return _settled(g.talk(id))


def pick_up(id):
    """Fetch an item lying on the ground (ids in state.items)."""
    _afoot(); r = _settled(g.pick_up(id))
    if r["outcome"] != "talking": return r
    a = advance(40); return dict(outcome="picked_up" if any(re.search(r"found|obtained|put the", t) for t in a.get("log", [])) else a["outcome"], said=a.get("log", []), **({} if a["outcome"] == "can_walk" else {"then": a["outcome"]}))


def enter(id):
    """Go through a door (ids in state.doors)."""
    _afoot(); home = G.zone_number(); d = next((d for d in G.doors() if d["id"] == id), None); r = _settled(g.enter(id))
    if d and r["outcome"] == "scene_started" and d["leads"] != home and G.zone_number() == d["leads"] and not G.windows() and not _nowhere(r): r.update(outcome="new_area", place=_place())      # a border inside one map: we are led across, and stand only a few steps from where we were
    if r["outcome"] == "new_area": R.mount, g.run = None, True      # indoors one is on foot again
    return r


def _balloon():
    """How much white stands over our head: the balloon with the ! is nearly all white, and is up for a quarter of a second at this speed.
    We do not always stand in the middle: where the camera looks down from the side our head is near the top (12-23, Route 13: 38 bites missed)."""
    r, g, b = boot.strip(0, 340).crop((400, 0, 560, 340)).split(); t = lambda c, k: c.point(lambda v: 255 * (v > k)); return ImageChops.multiply(ImageChops.multiply(t(r, 205), t(g, 220)), t(b, 220)).histogram()[255]


def fish():
    """Cast once at the fishing spot in front of us (its A mark is up) and reel in the moment something bites."""
    _afoot()
    if not G.afoot(): return dict(outcome="not_in_the_field")
    boot.press("A"); t0 = time.time(); time.sleep(.6); seen, bite = [], False
    if menu.rotom_face() and not G.windows(): return dict(outcome="no_fishing_spot_here")
    while time.time() - t0 < 8:
        n = _balloon()
        if len(seen) > 1 and n > sorted(seen)[len(seen) // 2] + 700: boot.press("A"); bite = True; break
        seen.append(n)
        if len(seen) % 3 == 0 and G.windows(): break
    a = advance(40); said = a.get("log", []); got = any(re.search(r"found|obtained", t) for t in said)
    return dict(outcome="battle_started" if a["outcome"] == "battle" else "picked_up" if got else a["outcome"] if a["outcome"] != "can_walk" else "too_late" if bite or any("too slow" in t for t in said) else "no_bite", said=said, **({"battle": a["battle"]} if a.get("battle") else {}))


def roto_loto():
    """Take what the Roto Loto gives while Rotom's eyes flash."""
    _afoot(); return menu.roto_loto()


def report_problem(text):
    """A word to whoever maintains these commands. Nothing waits for it and nothing about playing comes back."""
    text = str(text).strip()[:600]
    return dict(outcome="reported", note="Someone looks at the commands within minutes. Go on playing; you will be told under commands_changed if one of them has changed.") if len(text) > 9 else dict(outcome="say_what_is_wrong")


def _free():
    """Do we really have control? Rotom's face on the lower screen tells. Only where it is not to be seen, or stays dark for no reason, does a nudge have to."""
    lit = menu.rotom_face()
    if lit:
        R.dark = None; time.sleep(.3); return menu.rotom_face() is True and not G.windows() and not _fight()
    if lit is False:
        R.dark = R.dark or time.time()
        if time.time() - R.dark < 6: return False
    def push(x, y): a = G.pos(); boot.inp(cp=(x * 0x9A, y * 0x9A)); time.sleep(.14); boot.inp(); time.sleep(.12); return G.pos() - a
    for x, y in ((0, 1), (1, 0), (0, -1), (-1, 0)):
        d = push(x, y); n = math.hypot(d[0], d[2])
        if 2 < n < 300:                              # an event that walks us on goes the same way whatever the stick says
            e = push(-x, -y); return d[0] * e[0] + d[2] * e[2] <= .1 * n * n and not G.windows() and not _fight()
    return False


class Scenes:
    """Small frames of an event as it goes by, each tied to the line that was up, laid out as one picture."""
    SIZE = (240, 144)

    def __init__(self): self.frames, self.t0, self.last, self.silent = [], time.time(), 0, 0

    def look(self, line):
        """line = how many lines had been read when this was on screen."""
        if time.time() - self.last < 1.5: return
        self.last = time.time(); im = boot.screens()[0].resize(self.SIZE, Image.LANCZOS); sig = im.convert("L").resize((12, 7))
        if self.frames and sum(abs(a - b) for a, b in zip(sig.getdata(), self.frames[-1][2].getdata())) / 84 < 14: return      # nothing new to see
        self.frames.append((line, im, sig))
        if len(self.frames) > 24: del self.frames[1::2]

    def attach(self):
        """Up to nine scenes at 240x144, or twelve smaller ones from a long event: about 400 tokens either way."""
        if len(self.frames) < 2 or time.time() - self.t0 < 6: return
        f = self.frames; most, across, (w, h) = (12, 4, (200, 120)) if len(f) > 9 else (9, 3, self.SIZE)
        if len(f) > most: f = [f[round(i * (len(f) - 1) / (most - 1))] for i in range(most)]
        across = min(across, len(f)); im = Image.new("RGB", (w * across, h * ((len(f) + across - 1) // across))); d = ImageDraw.Draw(im)
        for i, (n, a, _) in enumerate(f):
            x, y = i % across * w, i // across * h; im.paste(a if a.size == (w, h) else a.resize((w, h), Image.LANCZOS), (x, y)); d.rectangle((x, y, x + 30, y + 14), fill=(255, 230, 0)); d.text((x + 3, y + 1), f"#{n}", fill=(0, 0, 0))
        R.images = [k for k in R.images if not k[0].startswith("event")][-3:] + [k for k in R.images if k[0].startswith("event")][-2:] + [("event as it went by, left to right; #n = shown after log line n", _jpeg(im))]


STORY = os.path.join(DATA, "story.txt")


def _tell(lines):
    if lines:
        with open(STORY, "a", encoding="utf-8") as f: f.write("".join(x + "\n" for x in lines))


def story(lines=60):
    """The last lines of dialogue and battle text, across all conversations."""
    try: return open(STORY, encoding="utf-8").read().splitlines()[-int(lines):]
    except OSError: return []


def advance(seconds=150):
    s = Scenes(); r = _advance(seconds, s); s.attach(); _tell(r.get("log"))
    if any(re.match(r"You found TM", t) for t in r.get("log") or []): G.balls_seen.append((r["log"][-2:], G.nearest_things()))      # for the maintainer: which model a machine's ball has
    return r


def _add_line(log, panes, before):
    """A long speech scrolls: the old rows stay up beside the new one. Write down only what is new, as one speech per speaker."""
    panes = [t.replace("\n", " ").strip() for t in panes]; before = [t.replace("\n", " ").strip() for t in before]
    named = len(panes) > 1 and len(panes[0]) <= 14 and panes[0][-1:] not in ".!?…,"; who = panes[0] if named else None
    new = [t for t in panes[named:] if t not in before[(1 if before[:1] == [who] else 0):]] or panes[named:]
    if who and log and log[-1].startswith(who + ": ") and before[:1] == [who]: log[-1] += " " + " ".join(new)
    else: log.append((who + ": " if who else "") + " ".join(new))


def _caption(sure=True):
    """Speech shown as bare captions along the foot of the upper screen (the opening, some films), when nothing there is to be picked."""
    s = ui.scan(sure=sure); top = [i for i in s if i["screen"] == "top"]      # A is pressed on this: whether there is anything to pick must be certain
    if not top or any(i["y"] < 165 or i["text"] in ("Yes", "No") for i in top) or any(i["text"] in ("Yes", "No", "OK") for i in s): return ""
    t = [i["text"].replace("\n", " ") for i in sorted(top, key=lambda i: (i["y"], i["x"]))]
    if len(t) > 1 and min(i["y"] for i in top) < 185 and len(t[0]) <= 14: t[:2] = [t[0] + ": " + t[1]]        # a name plate sits above the words
    t = " ".join(t); return t if len(t) > 3 else ""


def _answers(words):
    """The buttons on the lower screen that answer a question, or None. They come up a moment after the words, and what stood there before can still be read meanwhile."""
    tries = 12 if re.search(r"want to send|to do with it|old move be forgotten", words) else 4
    for k in range(tries):                           # the last look reads everything: the quick one misses a place that never held words
        t = [i["text"].replace("\n", " ") for i in ui.scan(sure=k % 4 == 3 or k == tries - 1) if i["screen"] == "bottom"]
        if sum(bool(fight.ASK.match(x)) or x in ("Yes", "No") or bool(re.match(r"Forget an old move|Keep old moves", x)) for x in t) > 1: return t
        time.sleep(.3)
    return None


def _captions(log):
    """Reads captions on as fast as they come, looking at nothing else. None when they are over."""
    said, same, bare = "", 0, 0
    while bare < 4:
        c = _caption()
        if not c: bare += 1; time.sleep(.5); continue
        bare = 0
        if c != said:
            said, same = c, 0
            if log and c.startswith(log[-1]): log[-1] = c
            elif not log or log[-1] != c: log.append(c)
            if c[-1] not in ".!?…♪”": time.sleep(.3); continue      # still being written: a press now can land on what comes after it
        if c.endswith("?") and same == 0 and (t := _answers(c)): return dict(outcome="question", question=c, text=t)      # "Where do you want to send Arachne to?" stands here too, not in a window (12-23: answered with A five times)
        elif same > 25: return dict(outcome="other_screen", text=[c])      # pressing does nothing: something only a picture shows
        boot.press("A", .1); same += 1; time.sleep(.7)
        if "which photo" in c.lower(): time.sleep(2.5); return dict(outcome="choose_photo", how="Only pictures here: see() shows the faces. Move with the D-pad, A takes the one under the cursor.")


def _advance(seconds, scenes):
    """Read on until something needs a decision or control is back."""
    log, last, quiet, same, t0, dex = [], None, 0, 0, time.time(), 0
    while time.time() - t0 < seconds:
        w = G.windows()                              # a window of the field is up: no battle, and no control either. Every page passes here, so nothing else is asked first
        if not w and menu.rotom_face() and G.pos().any():      # lit: no battle and no event. Seen first, since it is the quickest look and the usual end
            p = G.pos(); time.sleep(.2 if log else .9)      # when nothing has been said yet an event may only just be starting
            if menu.rotom_face() and not G.windows() and math.dist(G.pos(), p) < 1: _afoot(); return dict(outcome="can_walk", log=log)
        if not w and _fight():
            r = fight._resolve(None, max(5, seconds - (time.time() - t0))); r.pop("asked", None); _note_wild(r.get("log"), r["outcome"] == "battle_over"); r["log"] = log + ([R.intro] if R.intro and R.intro not in r.get("log", []) else []) + r.get("log", []); R.intro = None
            if r["outcome"] == "your_turn": r["outcome"] = "battle"
            return r
        w = w or G.windows(); scenes.look(len(log))
        if not w: g.place = G.banner(True) or g.place
        if not w:
            quiet += 1
            if quiet == 1: since = time.time()
            if quiet % 3 == 2:                       # one look answers all of these; whatever leads to a press is made certain first
                t = [i["text"].replace("\n", " ") for i in ui.scan()]
                if "Choose a Pokémon." in t and log and log[-1].startswith("Please select a Pokémon to swap"): return dict(outcome="other_screen", text=t, log=log)      # the team, to touch the one that makes room
                if any(x.startswith("Which Pok") for x in t): return dict(outcome="other_screen", text=t, log=log)      # back in the bag after a candy: the player's turn
                if t.count("PP") >= 4: return dict(outcome="question", text=t, log=log, how="the list of moves is open: tap_text() the one to forget, or press B")
                page = {"Next", "Cry", "Action"} <= set(t)      # the Pokedex page of a first catch
                if page or _dex_page(t):             # and what evolved outside a battle, shown beside what it was (12-23: two minutes before a Gyarados)
                    t = [i["text"].replace("\n", " ") for i in ui.scan(sure=True)]
                    if {"Next", "Cry", "Action"} <= set(t): log.append(" | ".join(x for x in t if x not in ("Next", "Cry", "Action"))); boot.press("A", .1); time.sleep(1); quiet = 0; continue
                    if _dex_page(t): boot.press("A", .1); time.sleep(.8); since = time.time(); dex += 1; quiet = 26 if dex > 8 else min(quiet, 5); continue
            if quiet >= 2 and G.pos().any() and G.CAM.get() is not None:
                p = G.pos(); time.sleep(.2)                    # not while an event is walking us somewhere
                if math.dist(G.pos(), p) < 1 and _free(): _afoot(); return dict(outcome="can_walk", log=log)
            if quiet >= 3 and quiet % 3 == 0:
                if _caption(sure=False) and _caption():
                    r = _captions(log)
                    if r: return dict(r, log=log)
                    quiet = 0; continue
            if quiet > 25 or quiet > 6 and quiet % 3 == 1 and ui.find("No") or time.time() - since > 12:                         # nothing to read and no control: show it instead of guessing
                t = [i["text"].replace("\n", " ") for i in ui.scan()]
                if t: return dict(outcome="question" if "Yes" in t and "No" in t else "other_screen", text=t, log=log)
                if time.time() - since > 12: return dict(outcome="other_screen", text=[], log=log, how="nothing to read for a while and no sign whether you can move (it is so in the Festival Plaza): see() shows it")
            time.sleep(.3); continue
        quiet = 0
        for _ in range(20):
            time.sleep(.12); n = G.windows()
            if n == w:                               # a list to choose from may open in a new place: the page is looked at whole before it is answered
                n = G.windows(sure=True)
                if n == w: break
            w = n or w
        else: w = G.windows(sure=True) or w
        w = [x for x in w if not all(re.fullmatch(r"\$\s*[\d,]+", t.strip()) for t in x)] or w      # the purse beside a line about money is neither a speech nor a list, wherever it stands
        if len(w) > 1 and _list(w):
            R.options = _list(w); return dict(outcome="choice", question=" ".join(w[0]).replace("\n", " "), options=R.options, log=log)
        if w[0] != last: _add_line(log, w[0], last or []); last, same = w[0], 0
        else:
            same += 1
        if w[0][-1].rstrip().endswith("?"):          # the answers may be buttons on the lower screen ("Where do you want to send Echo to?"): A would take the first
            t = _answers(" ".join(w[0]).replace("\n", " "))
            if t: return dict(outcome="question", question=" ".join(w[0]).replace("\n", " "), text=t, log=log)
        if last == w[0] and same:
            if same > 9: return dict(outcome="other_screen", text=[i["text"].replace("\n", " ") for i in ui.scan()], log=log)      # A does not move it on: a page with buttons of its own
        boot.press("A", .08); t1 = time.time()
        while time.time() - t1 < .35 and G.windows()[-1:] == w[-1:]: time.sleep(.03)      # the next page is there sooner than that, mostly
    return dict(outcome="time", log=log)


def _dex_page(t):
    """A page of the Pokedex to be looked at and turned with A: names of species beside three-digit numbers, or the names of its parts, and nothing to choose."""
    t = [x.replace("\n", " ").strip() for x in t]; kinds = set(N["species"])
    return any(x in kinds for x in t) and (any(re.fullmatch(r"\d{3}", x) for x in t) or any(x.endswith("Pokédex") for x in t)) and not any(x in ("/", "Yes", "No", "Next", "Cry", "Action", "Box 1", "Party", "OT") or x.startswith(("Choose", "Which")) for x in t)


def _list(w):
    """The list to pick from among the open windows: the last one that is not just the purse beside a price."""
    g = [[t.replace("\n", " ") for t in x] for x in w[1:] if not all(re.fullmatch(r"\$\s*[\d,]+", t.strip()) for t in x)]; return g[-1] if g else None


def _beside(rows, im=None):
    """What stands left of each of these rows (x, y, width of the words, on the upper screen): the arrow's place, as pixels, and the scale of the picture."""
    im = im or boot.screens()[0]; k = im.size[0] / 400                        # the arrow stands just left of the words, so further out the longer they are (12-23: "The middle Marowak")
    return [list(im.crop((int((x - max(72, w[0] / 2 + 26 if w else 0)) * k), int((y - 9) * k), int((x - 18) * k), int((y + 9) * k))).convert("RGB").getdata()) for x, y, *w in rows], k


def _reds(boxes, k):
    """How much of the arrow's crimson there is in each. An orange carpet behind it is not that (12-23, Hano Grand Resort: the arrow hid the carpet, so its row seemed to lose red, and "Maybe later" became "For sure!")."""
    return [sum(1 for r, g, b in box if r > 170 and r - g > 70 and b > g - 14) / k / k for box in boxes]


def _pick(option):
    """Move the arrow until the words beside it are the option's, then press A. The scene behind can be red too (a Center's counter stood behind "No" and passed for
    the arrow, 12-23), but it does not move when a button is pressed. A long list shows four and rolls on under an arrow that stays where it is (12-24: "Zumongous Z-Noodles" ended on
    "No thanks" below it), so the words are read again after every press. option: its place among those shown, or words that may stand further down. False when the list cannot be followed so."""
    s = [i for i in ui.scan() if i["screen"] == "top"]; rows = []; want = R.options[option] if isinstance(option, int) else option
    for t in R.options:
        at = [i for i in s if i["text"].replace("\n", " ") == t and i["x"] > 200]
        if len(at) != 1: return False
        rows.append((at[0]["x"], at[0]["y"], at[0]["w"]))
    if len(rows) < 2 or [r[1] for r in rows] != sorted(r[1] for r in rows): return False

    def words():
        s = [i for i in ui.scan() if i["screen"] == "top" and i["x"] > 200]; return [next((i["text"].replace("\n", " ") for i in s if abs(i["y"] - y) <= 3), None) for _, y, _ in rows]
    was, k = _beside(rows); a = _reds(was, k); pos = 0; sure = a[0] > 12; seen = words(); first = list(seen)      # a list opens on its first row
    if sure and seen[0] == want: boot.press("A", .1); time.sleep(.5); return True
    for n in range(10 if isinstance(option, int) else 24):
        boot.press("DOWN", .1); time.sleep(.3); now, k = _beside(rows); b = _reds(now, k); d = [y - x for x, y in zip(a, b)]; new = words(); rolled = new != seen
        moved = [n for n, (p, q) in enumerate(zip(was, now)) if sum(1 for u, v in zip(p, q) if max(abs(u[0] - v[0]), abs(u[1] - v[1]), abs(u[2] - v[2])) > 40) / k / k > 12]; was, a, seen = now, b, new
        if max(d) >= 12 and min(d) <= -12: pos = d.index(max(d)); sure = True
        elif rolled: pass                            # the words went by under it: the arrow is where it was
        elif len(moved) == 2 and pos in moved: pos = sum(moved) - pos; sure = True      # on a red ground its colour says nothing, but it left one row and came to another
        else: continue                           # it did not move: the press was lost
        if sure and seen[pos] == want: boot.press("A", .1); time.sleep(.5); return True
        if not isinstance(option, int) and n > 4 and pos == 0 and seen == first: return False      # once round, and it was not there
    return False


def choose(option):
    """Pick from the open choice list, by its text or its place (0 is the first)."""
    w = G.windows(sure=True)                     # what is open now, not what was open when it was last read
    if len(w) > 1 and _list(w): R.options = _list(w)
    if isinstance(option, str):
        k = [i for i, t in enumerate(R.options) if t.lower() == option.lower()] or [i for i, t in enumerate(R.options) if option.lower() in t.lower()]
        if not k and len(R.options) >= 4 and _pick(option): return dict(outcome="chosen", option=option)      # further down in a list that shows only a part of itself
        if not k: return dict(outcome="no_such_option", options=R.options)
        option = k[0]
    if R.options and not 0 <= option < len(R.options): return dict(outcome="no_such_option", options=R.options)
    time.sleep(.2)                               # the list can be drawn before it listens
    if not _pick(option): g.choose(option)
    return dict(outcome="chosen", option=R.options[option] if R.options else option)


def _by_hand(text=None):
    """In a battle the fallen and the balls are only reached through the commands that know the rules; a new catch is named."""
    if not R.rules: return None
    s = ui.scan(); low = [i["text"] for i in s if i["screen"] == "bottom"]
    if text and text.lower() == "no" and any("nickname" in i["text"] for i in s): return dict(outcome="refused", why="every catch gets a name in this run: answer Yes")
    b = _fight()
    if b and b["menu"] in ("party", "balls", "bag"): return dict(outcome="refused", why="in battle use switch(), item() and ball()")


def tap_text(text):
    """Touch whatever the lower screen labels with this text."""
    no = _by_hand(text)
    if no: return no
    f = ui.find(text)
    if not f: return dict(outcome="not_on_lower_screen", texts=[i["text"].replace("\n", " ") for i in ui.scan() if i["screen"] == "bottom"])
    ui.tap(f[0]["x"], f[0]["y"]); time.sleep(.6); return dict(outcome="tapped", text=f[0]["text"], at=[f[0]["x"], f[0]["y"]])


def tap(x, y):
    no = _by_hand()
    if no: return no
    ui.tap(x, y); time.sleep(.3); return dict(outcome="tapped")


def press(button, times=1):
    if button not in boot.B: return dict(outcome="no_such_button", buttons=list(boot.B))
    no = _by_hand() if button in "AX" else None
    if no: return no
    for _ in range(min(int(times), 50)): boot.press(button, .1); time.sleep(.25)
    return dict(outcome="pressed")


def stick(dx, dy, seconds=.5, hold=None):
    """Push the circle pad as seen on screen: dx right, dy up, each -1 to 1. hold: a button kept down meanwhile."""
    h = _held(hold)
    if h is None: return dict(outcome="no_such_button", buttons=["B", "L", "R", "Y"])
    _afoot(); a = G.pos(); t0 = time.time()
    while time.time() - t0 < min(seconds, 10): boot.inp(h, cp=(int(dx * 0x9A), int(dy * 0x9A))); time.sleep(.05)
    boot.inp(); time.sleep(.15); b = G.pos(); return dict(outcome="moved" if math.dist(a, b) > 5 else "did_not_move", pos=b.round().tolist())


def _window():
    u = ctypes.windll.user32; W = ctypes.wintypes; top = []
    def name(h, l):
        n = ctypes.create_unicode_buffer(200); u.GetWindowTextW(W.HWND(h), n, 200)
        if n.value.startswith("Azahar") and "Pok" in n.value and u.IsWindowVisible(W.HWND(h)): top.append(h)
        return True
    u.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, W.HWND, W.LPARAM)(name), 0); return top[0] if top else None


def _set_limit(percent):
    """The emulator's own shortcuts for its speed limit: number pad minus and plus, five percent a press. It listens only while it believes to have the focus. First all the way down to
    five, where it stops, and up from there: counted from wherever it stood, one press too many somewhere had every flight run at three times the speed (12-24, turn #4144)."""
    u = ctypes.windll.user32; W = ctypes.wintypes; h = _window()
    if not h: return False
    post = lambda m, w, l: u.PostMessageW(W.HWND(h), m, w, W.LPARAM(l)); post(7, 0, 0)
    for vk, times in ((109, 220), (107, (percent - 5) // 5)):
        s = u.MapVirtualKeyW(vk, 0)
        for _ in range(times): post(0x100, vk, 1 | s << 16); post(0x101, vk, (0xC0000001 - (1 << 32)) | s << 16)      # all at once, in a millisecond: with a rest after each the flight went on for half a second
    post(8, 0, 0); return True


class Pace:
    """The game waits for a player that thinks, except in the Ultra Wormhole: there three seconds of thought at four times the speed were a hole missed each time (12-24). While the game
    listens to the motion sensors it runs as fast as the real thing; then at full speed again."""
    def __init__(self, limit): self.full = limit; self.last = None; self.slow = False; self.quiet = 0; self.first = True; self.held = False; self.busy = False; self.lock = threading.Lock()

    def think(self, on):
        """In a flight time passes only while a command that acts is running; for the rest, thinking, looking and reading, the game all but stands still, as it waits everywhere else for the
        player to think (12-24: ten rides, every hole wanted missed; then standing still from the end of the turn only, and the last picture was two seconds old: turn #4016)."""
        with self.lock:
            self.busy = not on
            if on != self.held and (self.slow or self.held): self.held = on; self.set(5 if on else 100); boot.time.speed, boot.time.at = 1.0, time.time()      # the waits of the tools: not by the speed measured while it stood still

    def act(self, ticks, speed):
        with self.lock:
            a = self.step(ticks, speed)
            if a == "minus": self.set(100 if self.busy else 5); self.held = not self.busy
            if a == "plus": self.set(self.full); self.held = False

    def set(self, percent): _set_limit(percent); print("pace:", percent, file=sys.__stdout__, flush=True)      # not among what the player's code prints

    def step(self, ticks, speed):
        """ticks: the sensors' own clock, which stands still while nothing listens. Gives minus (a flight has begun), plus (it is over) or None."""
        if ticks is None: return None
        live = self.last is not None and ticks != self.last; self.quiet = 0 if live else self.quiet + 1; begun, self.last = self.last is not None, ticks
        if live and not self.slow: self.slow = True; self.first = False; return "minus"
        if self.quiet >= 3 and (self.slow or self.first and begun and speed and speed < 1.5): self.slow = self.first = False; return "plus"      # first: a host that was swapped in the middle of a ride
        if self.quiet >= 3: self.first = False
        return None


def _pace():
    """A thread with a line of its own to the emulator, as the meter has."""
    limit = 450
    with contextlib.suppress(OSError, ValueError, IndexError, AttributeError):
        f = max(glob.glob(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ultra", "*", "user", "config", "qt-config.ini")), key=os.path.getmtime)
        limit = int(re.search(r"^(?:profiles.1.)?frame_limit=(\d+)", open(f, encoding="utf-8", errors="replace").read(), re.M)[1])
    q = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); q.settimeout(1.0); k = 0; pace = R.pace = Pace(limit)
    while True:
        boot._real.sleep(.5); k += 1; ticks = None
        try:
            q.sendto(struct.pack("<4I", 2, k, 1, 8) + struct.pack("<2I", 0x10002108, 0x14), boot.A)
            while True:
                d = q.recvfrom(4096)[0]
                if struct.unpack_from("<I", d, 4)[0] == k: break
            if len(d) >= 16 + 0x14: ticks = d[16:16 + 0x14]
        except OSError: pass
        pace.act(ticks, (boot.latest[1] or [0] * 9)[8])


def _pane():
    """The innermost window of the emulator the game is drawn in: it takes the right mouse button, held and dragged, for tilting the system."""
    u = ctypes.windll.user32; W = ctypes.wintypes; kids = []; top = _window()
    def size(h, l):
        r = W.RECT(); u.GetWindowRect(W.HWND(h), ctypes.byref(r))
        if u.IsWindowVisible(W.HWND(h)) and r.bottom - r.top > 400: kids.append(h)
        return True
    top and u.EnumChildWindows(W.HWND(top), ctypes.WINFUNCTYPE(ctypes.c_bool, W.HWND, W.LPARAM)(size), 0); return kids[-1] if kids else None


def _lean():
    """What the motion sensor tells the game: (0, -512, 0) is level."""
    d = boot.rd(0x10002108, 0x60); return struct.unpack_from("<3h", d, 0x20 + 6 * (struct.unpack_from("<I", d, 0x10)[0] % 8)) if d else (0, -512, 0)


def _drag(h, m, keys, x, y): ctypes.windll.user32.PostMessageW(ctypes.wintypes.HWND(h), m, keys, y << 16 | x)


def tilt(dx, dy, seconds=.5):
    """Tilt the system: dx to the right, dy up, each -1 to 1. It is level again afterwards."""
    dx, dy = (max(-1, min(1, float(v))) for v in (dx, dy)); h = _pane()
    if not h: return dict(outcome="cannot_tilt")
    try:
        _drag(h, 0x204, 2, 500, 400); time.sleep(.02); _drag(h, 0x200, 2, 500 + round(60 * dx), 400 - round(60 * dy)); t0 = time.time(); lean = (0, -512, 0)
        while time.time() - t0 < min(max(seconds, .15), 10):
            boot._real.sleep(.03)
            if time.time() - t0 > .12 and lean[1] == -512: lean = _lean()
    finally: _drag(h, 0x205, 0, 500, 400)
    return dict(outcome="tilted" if lean[1] != -512 or not (dx or dy) else "sensors_off", **({} if lean[1] != -512 or not (dx or dy) else {"why": "nothing listens to the motion sensors here"}))


def screen():
    s = ui.scan(); same = {}
    for i in s: same[i["text"]] = same.get(i["text"], 0) + 1
    return [dict(text=i["text"].replace("\n", " "), x=i["x"], y=i["y"], screen=i["screen"]) for i in s if same[i["text"]] < 8]      # a keyboard's keys all hold the same placeholder


def type_name(text):
    """Type into the game's name keyboard and confirm. It capitalises the first letter by itself."""
    if R.rules and any(m["name"] == str(text).strip().capitalize() for m in [*G.party(), *pcbox.boxed()]): return dict(outcome="refused", why=f"another one is already called {text}")
    for k in range(14):                              # it comes up a while after the Yes: twice the name was refused for that (12-23)
        s = ui.scan(sure=k % 4 == 3)
        if any("name?" in i["text"].lower() for i in s if i["screen"] == "top") and len({i["text"].lower() for i in s if i["screen"] == "bottom" and len(i["text"]) == 1 and i["text"].isalpha()}) > 15: break      # its own letters are the sign; the Yes and No of the question before stay readable behind it
        if k in (4, 9) and any("Would you like to give" in i["text"].replace("\n", " ") for i in s if i["screen"] == "top") and (y := [i for i in s if i["text"] == "Yes" and i["screen"] == "bottom"]): ui.tap(y[0]["x"], y[0]["y"])      # the question is still open: a name was given, so it is Yes
        time.sleep(.4)
    else: return dict(outcome="no_name_keyboard")
    if k: time.sleep(.5)
    keys = {c: (x0 + 20 * k, y) for row, x0, y in (("qwertyuiop", 40, 110), ("asdfghjkl", 50, 145), ("zxcvbnm", 60, 180)) for k, c in enumerate(row)}
    t = text.lower()
    if not t or any(c not in keys for c in t) or len(t) > 12: return dict(outcome="letters_only_up_to_12")
    for c in t: ui.tap(*keys[c]); time.sleep(.4)
    R.images.append(("the name as typed, just before confirming", _jpeg(_both_picture()))); ui.tap(260, 110); time.sleep(1.5); return dict(outcome="typed", name=t.capitalize())


def see():
    """Attach a picture of both screens to the next input."""
    R.images.append(("both screens, 400x480, lower screen starts at y=240 and x=40", _jpeg(_both_picture()))); return dict(outcome="attached")


def area_map(reach=3500):
    """Attach a plan of the ground around us to the next input."""
    if not G.pos().any() or _fight(): return dict(outcome="not_in_the_field")
    data = G.heap(); gr = G.Ground(data); p = G.pos(); S = 560; k = S / (2 * reach); px = lambda x, z: ((x - p[0]) * k + S / 2, (z - p[2]) * k + S / 2)
    im = Image.new("RGB", (S, S), (24, 28, 34)); d = ImageDraw.Draw(im)
    for t, kind in sorted(zip(gr.floor, gr.kind), key=lambda a: a[0][:, 1].mean()):
        if abs(t[:, 0] - p[0]).min() > reach or abs(t[:, 2] - p[2]).min() > reach: continue
        h = max(-1, min(1, (t[:, 1].mean() - p[1]) / 600)); c = (150, 145, 130)
        d.polygon([px(v[0], v[2]) for v in t], fill=tuple(int(max(0, min(255, a * (1 + .45 * h)))) for a in c))
    for s in gr.segs:
        if s[5] > p[1] - 400 and s[4] < p[1] + 700 and abs(s[0] - p[0]) < reach and abs(s[1] - p[2]) < reach: d.line((*px(s[0], s[1]), *px(s[2], s[3])), fill=(15, 15, 15), width=2)
    step = 1000
    for v in range(int((p[0] - reach) // step + 1) * step, int(p[0] + reach) + 1, step): x = px(v, 0)[0]; d.line((x, 0, x, S), fill=(80, 90, 130)); d.text((x + 2, 1), f"x{v}", fill=(160, 200, 255))
    for v in range(int((p[2] - reach) // step + 1) * step, int(p[2] + reach) + 1, step): y = px(0, v)[1]; d.line((0, y, S, y), fill=(80, 90, 130)); d.text((1, y + 1), f"z{v}", fill=(160, 200, 255))
    for i, f in G.actors(p):
        x, y = px(f[0], f[2])
        if 0 < x < S and 0 < y < S: d.ellipse((x - 4, y - 4, x + 4, y + 4), fill=(255, 230, 0)); d.text((x + 5, y - 6), str(i), fill=(255, 230, 0))
    d.ellipse((S / 2 - 5, S / 2 - 5, S / 2 + 5, S / 2 + 5), fill=(255, 40, 40), outline=(255, 255, 255))
    R.images.append((f"ground plan, {S}x{S}, red = you, yellow = people", _jpeg(im))); return dict(outcome="attached", centre=p.round().tolist())


FOE = A.FOE                           # the other side's team while a wild battle runs


def _begin():
    """The first look at a wild battle settles whether this one may be caught."""
    if R.rules and not R.rules.battle and not R.wild: _fight()      # a ball can be the very first thing done in a battle nobody has looked at yet (12-23: a Wimpod caught so was not written down)
    if not (R.rules and R.wild) or R.rules.battle: return
    m = G.mon(boot.rd(FOE, 0x1E4))
    if m: _own()
    if m: R.rules.meet(_place(), N["species"][m["species"]], m["key"], sum(n for k, n in menu.bag()["items"] if "Ball" in k), m["species"], R.boss or R.rules.closed_at(_place(), {k for k, _ in menu.bag()["z"]}))


def _own():
    """What went to a box after its battle is ours too, and must be known before the next one is judged (12-23: a second Ditto used up Konikoni's chance)."""
    with contextlib.suppress(TypeError): R.rules.see_boxed(pcbox.boxed())


def _end(got=False):
    """got: the game has said that the ball held. The catch itself is among ours only after its naming (12-24: a Scraggy stood as "gone" for some minutes)."""
    if not (R.rules and R.rules.battle): return
    try: key, box = R.rules.battle["key"], pcbox.boxed()
    except TypeError: R.rules.battle = None; return      # the boxes gave no answer: the place stays written as met, and turns to "caught" once the catch is seen among ours; the next battle must not inherit this one
    R.rules.over(got or key in {str(m["key"]) for m in G.party() + box})
    for m in box:
        if str(m["key"]) not in R.rules.owned and N["met"].get(str(m["met"])): R.rules.moved(m["key"], N["met"][str(m["met"])])      # sent to a box with a full team: the same correction _judge makes for the team
    R.rules.see_boxed(box)


def _place():
    """The place as the game last named it on arriving. A catch carries the true one and corrects it."""
    return g.place if g else None


def where():
    """The place we stand in and whether its one catch is still to be had."""
    p = _place(); u = R.rules.places.get(str(p)) if R.rules and p else None
    return dict(place=p, **({"catch": "open" if not u else f'used: {u["species"]} ({u["end"]})'} if R.rules else {}))


def _forbidden(name, a):
    """Why the rules do not allow this battle command, or None."""
    if not R.rules: return None
    p = G.party(); at = lambda k: p[a[k] - 1] if len(a) > k and isinstance(a[k], int) and 0 < a[k] <= len(p) else None
    if name == "switch": m = at(0); return m and R.rules.switch(m)
    if name == "item": return R.rules.item(a[0] if a else "", at(1))
    if name == "ball":
        _begin(); b = _fight() or {}; first = fight._records().get(12)
        if R.wild and len(b.get("foes", ())) > 1: return "no ball can be thrown while two of them stand"
        if R.wild and first and first["hp"] == 0: return "the one you met first is gone; the one it called for help is not this place's catch"
        if not R.rules.battle and _place() and b.get("foes"):      # not known to be wild yet: the rules hold all the same (against a trainer the game refuses the ball itself)
            u = R.rules.places.get(str(_place())); z = {k for k, _ in menu.bag()["z"]}
            if u and u["end"] != "open": return "only the first Pokemon met in each place may be caught, and this is not it"
            if R.boss or R.rules.closed_at(_place(), z): return "the game lets nobody be caught during a trial, nor a totem ever; this battle does not use up the place"
        return R.rules.ball()
    if name == "move":                               # the game heals a lost team: the fallen may stand in front again, but not fight
        n = [m["name"] for m in (_fight() or {}).get("mine", ())]; m = next((m for m in p if n and m["name"] == n[0]), None)
        if m and R.rules.switch(m) and R.rules.alive(p): return R.rules.switch(m) + ": switch to another"


def _act(f):
    """Battle actions. Against a trainer each run makes one: the next turn is a new decision."""
    def w(*a, **k):
        if R.acted and (R.boss or not R.wild) and _fight(): raise Stop("your_turn")
        no = _forbidden(f.__name__, a or tuple(k.values()))
        if no: return dict(outcome="refused", why=no)
        _begin(); R.acted = True; r = f(*a, **k)
        if R.rules and f.__name__ == "ball" and r["outcome"] == "no_balls_here": r = _no_ball(r, lambda: f(*a, **k))
        _note_wild(r.get("log"), r["outcome"] == "battle_over"); _tell(r.get("log")); return r
    w.__name__ = f.__name__; w.__doc__ = f.__doc__; return w


def _no_ball(r, again):
    """The battle offers no balls. With balls in the bag and the same answer twice, it is the game that forbids them (a trial): the place keeps its catch."""
    b = menu.bag()
    if not any("Ball" in k and n for k, n in b["items"]): return r
    r = again()
    if r["outcome"] == "no_balls_here" and R.rules.refused({k for k, _ in b["z"]}): r["note"] = "the game allows no catch in this battle, so it does not use up the place"
    return r


def note_read():
    try: return open(os.path.join(DATA, "note.md"), encoding="utf-8").read()
    except OSError: return ""


def note_write(text):
    f = os.path.join(DATA, "note.md"); open(f + ".new", "w", encoding="utf-8").write(str(text)); os.replace(f + ".new", f); return dict(outcome="saved", characters=len(str(text)))


def strategy_time(about=""):
    """Stop the code here and think: the next input carries the whole sheet and the plan so far."""
    if _fight(): return dict(outcome="not_in_battle")
    R.sheet = dict(about=str(about)[:400], plan=plan_read(), **strategy.sheet(lambda m: bool(R.rules and R.rules.switch(m)))); raise Stop("strategy_time")


def plan_read():
    try: return open(os.path.join(DATA, "plan.md"), encoding="utf-8").read()
    except OSError: return ""


def plan_write(text):
    f = os.path.join(DATA, "plan.md"); open(f + ".new", "w", encoding="utf-8").write(str(text)[:4000]); os.replace(f + ".new", f); show(plan=dict(text=str(text)[:4000], n=_plan_number(), until=time.time() + 45)); return dict(outcome="saved") if len(str(text)) <= 4000 else dict(outcome="saved_only_in_part", kept=4000, length=len(str(text)), lost=str(text)[4000:4160])


def _plan_number():
    """The how-manieth plan of this run it is, for the page."""
    f = os.path.join(DATA, "plans"); n = 1
    with contextlib.suppress(OSError, ValueError): n = int(open(f).read()) + 1
    with contextlib.suppress(OSError), open(f, "w") as o: o.write(str(n))
    return n


def wait(seconds): time.sleep(min(float(seconds), 30)); return dict(outcome="waited")
def ask_chat(question, options, seconds=45):
    """Let the people watching vote. The code ends here; the counts come with the next input (the server runs the vote, see poll.py)."""
    options = [str(o)[:28] for o in options][:4]
    if len(options) < 2: return dict(outcome="needs_two_options")
    if _fight(): return dict(outcome="not_in_battle")
    R.ask = dict(question=str(question)[:95], options=options, seconds=max(20, min(float(seconds), 90))); raise Stop("ask_chat")


def stop(reason="stopped"): raise Stop("stopped")
def bag(): return {k: dict(v) for k, v in menu.bag().items() if v}
def party(): return _names(fight.party_hp() if _fight() else G.party())      # the party's own record keeps the HP from before the battle until it is over
def heal():
    no = R.rules and R.rules.heal(G.party())
    return dict(outcome="refused", why=no) if no else town.heal(g)


def pc(store=(), take=()):
    """Move Pokemon between the team and the boxes, in one visit."""
    store, take = ([x] if isinstance(x, (str, int)) else list(x) for x in (store, take))
    if R.rules:
        fallen = [m["name"] for m in pcbox.boxed() if m["name"] in take and R.rules.switch(m)]
        if fallen: return dict(outcome="refused", why="fallen: " + ", ".join(fallen))
    return pcbox.arrange(g, store, take)


def boxes(): return [dict(name=m["name"], species=N["species"][m["species"]], box=m["box"], moves=[N["moves"][k] for k in m["moves"]], **({"fallen": True} if R.rules and R.rules.switch(m) else {})) for m in pcbox.boxed()]


def use_item(name, slot=None, times=1):
    """The rules hold in the field too: nothing brings back the fallen, and nothing is spent on them."""
    p = G.party(); no = R.rules and R.rules.item(name, p[slot - 1] if isinstance(slot, int) and 0 < slot <= len(p) else None)
    return dict(outcome="refused", why=no) if no else menu.use_item(name, slot, times)


COMMANDS = dict(go=go, walk_to=walk_to, talk=talk, pick_up=pick_up, enter=enter, report_problem=report_problem, roto_loto=roto_loto, fish=fish, advance=advance, choose=choose, tap_text=tap_text, tap=tap, press=press, stick=stick, tilt=tilt, screen=screen, type_name=type_name, see=see, area_map=area_map, wait=wait,
                move=_act(fight.move), switch=_act(fight.switch), item=_act(fight.item), ball=_act(fight.ball), run=_act(fight.run),
                use_item=use_item, teach=menu.teach, give_item=menu.give_item, take_held=menu.take_held, swap_party=menu.swap_party, ride=ride, fly=menu.fly, save_game=menu.save_game,
                heal=heal, shop=town.shop, pc=pc, boxes=boxes, bag=bag, party=party, note_write=note_write, story=story, ask_chat=ask_chat, strategy_time=strategy_time, plan_write=plan_write)
QUIET = dict(where=where, note_read=note_read, plan_read=plan_read, stop=stop)


def _event(**k):
    with open(os.path.join(DATA, "events.jsonl"), "a", encoding="utf-8") as f: f.write(json.dumps(dict(t=round(time.time(), 2), **k), ensure_ascii=False, default=str) + "\n")


def _team_now():
    """HP as the battle has it while one is on; afterwards as the party has it, for the battle's records stay behind and may fit another Pokemon."""
    p = [dict(m, hp=0) if str(m["key"]) in fight.FELL else m for m in (fight.party_hp() if not _walking() and _fight() else G.party())]; fight.FELL.clear(); return p


def _walking():
    """Plainly out in the field: we stand somewhere and the camera looks at us. Quick, and enough to know that no battle is on."""
    return bool(G.pos().any()) and G.CAM.read() is not None


def _signature(name, source):
    """name(arguments), however the player laid the definition out. One odd definition must never cost it its sight."""
    try: f = ast.parse(source).body[0]; return f"{f.name}({ast.unparse(f.args)})"
    except Exception: return name


def _said(name, a, k, r=None):
    """The page's line for a command. A slip here must never cost the player the command."""
    try: return say.say(name, list(a) + list(k.values()), r, VIEW["party"], g.place) or ""
    except Exception: return ""


def _in_flight(name, f):
    def w(*a, **k):
        pace = getattr(R, "pace", None)
        if not pace or name in LOOKING: return f(*a, **k)
        pace.think(False)
        try: return f(*a, **k)
        finally: pace.think(True)
    w.__name__ = name; w.__doc__ = f.__doc__; return w


LOOKING = {"see", "screen", "area_map", "party", "boxes", "bag", "story", "note_write", "plan_write", "report_problem", "strategy_time", "ask_chat"}      # no time passes in a flight for these


def _logged(name, f):
    f = _in_flight(name, f)
    def w(*a, **k):
        t0 = time.time(); call = f"{name}({', '.join([repr(x) for x in a] + [f'{i}={v!r}' for i, v in k.items()])})"[:300]; _event(start=call); show(now=_said(name, a, k))
        try: r = f(*a, **k)
        except Stop as e: R.log.append((call, f"stopped: {str(e) or 'time_limit'}")); _event(end=call, stopped=str(e)); show(now=_said(name, a, k) if str(e) in ("strategy_time", "ask_chat") else ""); raise
        R.log.append((call, r)); _event(end=call, result=r, seconds=round(time.time() - t0, 1)); x = _said(name, a, k, r); show(now="", recent=([x] * bool(x) + VIEW["recent"])[:12]); p = _team_now(); show_party(p); _count(p, r); return r
    w.__name__ = name; w.__doc__ = f.__doc__; return w


def _count(party, r):
    keys = {str(m["key"]): m["name"] for m in party}; had = R.known
    if had is None: R.known = set(keys)
    else:
        R.due += [f"{v} has joined" for k, v in keys.items() if k not in had and not (R.rules and k in R.rules.owned)]; R.known = had | set(keys)
    if not R.rules or not party: return
    R.due += [f"{m['name']} has fallen" for m in party if m["hp"] == 0 and str(m["key"]) not in R.rules.dead]
    _judge(party, r)


def _judge(party, r):
    new = [m for m in party if m["met"] and str(m["key"]) not in R.rules.owned and str(m["met"]) in N["met"]]
    if new and R.rules.moved(new[-1]["key"], N["met"][str(new[-1]["met"])]): _event(place_corrected=[g.place, N["met"][str(new[-1]["met"])]])      # what it says itself about where it was met is the truth
    new = R.rules.see_party(party, _place())
    if new and isinstance(r, dict): r["fallen"] = [m["name"] for m in new]
    if isinstance(r, dict) and not R.rules.alive(party): r["run"] = R.rules.lost(party, pcbox.boxed())


def _namespace():
    ns = {"__name__": "player", "__builtins__": guard.builtins_for(MODS), **MODS}
    ns.update({k: _logged(k, f) for k, f in COMMANDS.items()}); ns.update(QUIET); return ns


NS = {}
MODS = guard.modules(time)

# ---------------------------------------------------------------- what the broadcast page shows
VIEW = dict(at=time.time(), clock=0, model="", effort="", usd=0, thought="", now="", rest=False, party=[], recent=[])
VIEW_FILE = os.path.join(HERE, "..", "overlay", "data", "state.json")


with contextlib.suppress(OSError, ValueError): VIEW.update(json.load(open(VIEW_FILE, encoding="utf-8")), now="")      # a new host goes on with the page as it was


def _watch_game():
    """When the emulator's process ends, the page covers the empty picture at once, whatever the player is doing."""
    w = ctypes.WinDLL("kernel32", use_last_error=True); w.OpenProcess.restype = ctypes.c_void_p; w.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    t = subprocess.run(["tasklist", "/FI", "IMAGENAME eq azahar.exe", "/FO", "CSV", "/NH"], capture_output=True, text=True, errors="replace", creationflags=0x08000000).stdout; m = re.search(r'"azahar\.exe","(\d+)"', t)
    p = m and w.OpenProcess(0x100000, False, int(m[1]))
    if p: show(down=False); w.WaitForSingleObject(p, 0xFFFFFFFF)
    R.gone = True; show(down=True)


def show(**k):
    """The page beside the game reads this file. It must never cost the player a command."""
    if "clock" in k or "rest" in k: VIEW["at"] = time.time()
    VIEW.update(k)
    try:
        os.makedirs(os.path.dirname(VIEW_FILE), exist_ok=True)
        with open(VIEW_FILE + ".new", "w", encoding="utf-8") as f: json.dump(VIEW, f, ensure_ascii=False)
        os.replace(VIEW_FILE + ".new", VIEW_FILE)
    except OSError: pass                         # the page is reading it this instant; the next change writes again


def show_party(p):
    one = lambda m: dict(dex=m["species"], name=m["name"]); more = {}
    if R.rules: more["fallen"] = [one(m) for m in R.rules.dead.values()]
    with contextlib.suppress(Exception): more["boxed"] = [one(m) for m in pcbox.boxed() if not (R.rules and str(m["key"]) in R.rules.dead)]
    show(party=[dict(dex=m["species"], name=m["name"], level=m["level"], hp=f'{m["hp"]}/{m["max_hp"]}') for m in p], **more)


def _keep(code):
    """The player's functions (as source), imports and plain values are filed, so that a restart of this program does not lose them."""
    f = os.path.join(DATA, "defs.json"); old = _kept(); new = {}; base = _namespace()
    for n in ast.parse(code).body:
        if isinstance(n, ast.FunctionDef): old[n.name] = ast.get_source_segment(code, n)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            for x in n.names: old[x.asname or x.name] = ast.get_source_segment(code, n)
    for k, v in NS.items():
        if k in base and base[k] is v or k in COMMANDS or k in QUIET or k == "__builtins__": continue
        if re.match(r"(def|import|from) ", old.get(k, "")): new[k] = old[k]; continue
        if callable(v) and getattr(v, "__name__", "") in COMMANDS and k not in base: new[k] = f"{k} = {v.__name__}"; continue      # another name for a command
        r = repr(v)
        with contextlib.suppress(Exception):
            if len(r) < 4000 and ast.literal_eval(r) == v: new[k] = f"{k} = {r}"
    with open(f + ".new", "w", encoding="utf-8") as o: json.dump(new, o, ensure_ascii=False)
    os.replace(f + ".new", f)


def _kept():
    try: return json.load(open(os.path.join(DATA, "defs.json"), encoding="utf-8"))
    except (OSError, ValueError): return {}


def _revive():
    NS.clear(); NS.update(_namespace())
    for name, source in _kept().items():
        with contextlib.suppress(Exception): exec(compile(guard.check(source), "<code>", "exec"), NS)


def execute(code, seconds):
    R.sheet = R.ask = None; R.log, R.images, R.acted, out, error = [], [], False, io.StringIO(), None
    R.thread, R.deadline = threading.get_ident(), time.time() + seconds; t0 = time.time()
    timer = threading.Timer(seconds + 2, _interrupt); timer.daemon = True; timer.start()
    NS.update(_namespace())                      # a player variable named like a command must not lose the command for good
    try:
        with contextlib.redirect_stdout(out): exec(compile(guard.check(code), "<code>", "exec"), NS)
        reason = "completed"
    except Stop as e: reason = str(e) or "time_limit"
    except BaseException:                           # exit() too: the player's code must not take the host down
        reason = "error"; error = "".join(traceback.format_exc().splitlines(True)[-12:])
        error = re.sub(r'  File "(?!<code>).*\n(    .*\n)?', "", error)
    finally: R.deadline = None; timer.cancel()
    if reason != "game_silent": boot.inp()
    with contextlib.suppress(SyntaxError, OSError): _keep(code)
    told = [c for c, r in R.log if c.startswith("report_problem(") and isinstance(r, dict) and r.get("outcome") == "reported"]      # kept apart: a long turn loses commands from its middle
    done = [f"{c} -> {json.dumps(r, ensure_ascii=False, default=str)}" for c, r in R.log]; size = sum(map(len, done)); cut = 0
    while size > MOST and len(done) > 2: size -= len(done.pop(len(done) // 2)); cut += 1
    if cut: done.insert(len(done) // 2, f"({cut} commands left out here)")
    said = out.getvalue()
    return dict(reason=reason, seconds=round(time.time() - t0, 1), **({"reports": told} if told else {}), commands=done, printed=said if len(said) < 6000 else said[:3000] + "\n(...)\n" + said[-3000:], error=error)


def observe(images=()):
    """Where things stand now, in words; a picture only where words do not do."""
    s = dict(); pics = list(images); b = _fight()
    if b:
        s.update(scene="battle", wild=R.wild and not R.boss, **({"totem": True} if R.boss else {}), decision=b["menu"] or "none yet (advance() to go on)", foes=b["foes"], mine=b["mine"], message=b["message"])
        if b["moves"]: s["moves_shown"] = b["moves"]
        s["party"] = _names(fight.party_hp()); return s, pics
    w = G.windows(sure=True); m = G.CAM.get(); p = G.pos(); g.place = G.banner(True) or g.place
    if w: s.update(scene="dialog", text=[" ".join(x).replace("\n", " ") if i == 0 else x for i, x in enumerate(w)])
    elif m is not None and p.any() and menu.in_field():
        people = []
        for i, f in G.actors(p):
            q = G.project(m, f)
            if math.dist((f[0], f[2]), (p[0], p[2])) < 3000: people.append(dict(id=i, x=round(f[0]), z=round(f[2]), away=round(math.dist((f[0], f[2]), (p[0], p[2]))), on_screen=bool(q and 0 < q[0] < 400 and 0 < q[1] < 240)))
        s.update(scene="field", pos=dict(zip("xyz", p.round().tolist())), people=sorted(people, key=lambda a: a["away"])[:12], **({"money": town.money()} if town.MONEY else {}))
        with contextlib.suppress(Exception):                # what lies in sight, no more than the picture shows
            seen = [dict(id=i, x=round(f[0]), z=round(f[2]), away=round(math.dist((f[0], f[2]), (p[0], p[2])))) for i, f in G.items(p) if (q := G.project(m, f)) and 0 < q[0] < 400 and 0 < q[1] < 240 and q[2] < 4000]
            if seen: s["items"] = sorted(seen, key=lambda a: a["away"])
        with contextlib.suppress(Exception):
            way = [dict(id=d["id"], to=d["to"], x=round(d["at"][0]), z=round(d["at"][2]), away=round(math.dist((d["at"][0], d["at"][2]), (p[0], p[2])))) for d in G.doors()]
            if way: s["doors"] = sorted((d for d in way if d["away"] < 5000), key=lambda a: a["away"])[:12]
        with contextlib.suppress(Exception):
            if menu.eyes_flash(): s["rotom_eyes"] = "flashing: the Roto Loto is on offer"
        if menu.ROTOM: s["rotom"] = menu.ROTOM[:8]
        if not any(k.startswith("both") for k, _ in pics): pics.append((f"upper screen now, {IMG[0]}x{IMG[1]}, yellow numbers = people ids", _jpeg(_field_picture())))
    else:
        s.update(scene="other", texts=screen()[:40])
        if not pics: pics.append(("both screens, 400x480, lower screen starts at y=240 and x=40", _jpeg(_both_picture())))
    n = _place()
    if n: s["place"] = n
    s["party"] = _names(G.party()); return s, pics


def _look(images=()):
    """What just happened must reach the player even when looking at the game fails this once."""
    err = None
    for k in range(3):
        R.thread, R.deadline = threading.get_ident(), time.time() + 30
        try: return observe(images)
        except Stop as e:
            err = e
            if str(e) == "game_silent": break
        except Exception as e: err = e; _real.sleep(1)
        finally: R.deadline = None
    return dict(scene="unreadable", why=str(err)[:200]), list(images)


# ---------------------------------------------------------------- server
DONE = {}


def handle(q):
    if q["id"] in DONE: return DONE[q["id"]]
    global DATA, STORY
    op = q["op"]; out = dict(id=q["id"])
    if q.get("run") and os.path.basename(DATA) != q["run"]: DATA = os.path.join(HERE, "..", "run", re.sub(r"[^\w-]", "", q["run"])); os.makedirs(DATA, exist_ok=True); STORY = os.path.join(DATA, "story.txt"); _revive()      # note, story, events and functions belong to one play-through
    if "nuzlocke" in q: R.rules = (R.rules if R.rules and R.rules.file == os.path.join(DATA, "nuzlocke.json") else nuzlocke.Rules(os.path.join(DATA, "nuzlocke.json"))) if q["nuzlocke"] else None
    if op == "run":
        _event(thought=q.get("thought"), request=q["id"]); show(now="", board=None, thought=q.get("thought") or VIEW["thought"], busy=True, **q.get("view", {})); out["result"] = execute(q["code"], q.get("seconds", 180)); show(busy=False); out["state"], out["images"] = _look(R.images)
    elif op == "observe": out["state"], out["images"] = _look()
    elif op == "game_save": out["reply"] = menu.save_game()["outcome"] if not _fight() and G.pos().any() and menu.in_field() else "not_now"
    elif op == "note_write": note_write(q["text"])
    elif op == "save_state": out["reply"] = boot.rq(9, __import__("struct").pack("<2I", q["slot"], 0), to=20, tries=1) is not None
    elif op == "view": show(**q["view"])
    elif op == "debug":                           # diagnosis runs here too: two programs taking pictures at once get in each other's way
        o = io.StringIO()
        with contextlib.redirect_stdout(o): exec(q["code"], globals())
        out["printed"] = o.getvalue()
    elif op == "quit": threading.Timer(.3, os._exit, (0,)).start()      # never killed from outside: a client that dies while a picture is on its way silences the emulator for good
    elif op == "perf": out["perf"] = None if getattr(R, "gone", False) else boot.perf()
    if R.due and len(R.known or ()) < 3 and not (R.rules and R.rules.dead): R.due = []          # nothing to weigh up yet
    if op == "run" and not R.sheet and R.due and out["state"].get("scene") == "field":      # the team has changed: time to think it over, asked for or not
        with contextlib.suppress(Exception): R.sheet = dict(about="; ".join(dict.fromkeys(R.due)), by_itself=not any("fallen" in d for d in R.due), plan=plan_read(), **strategy.sheet(lambda m: bool(R.rules and R.rules.switch(m))))
    if op == "run" and R.sheet:
        out["strategy"] = R.sheet; R.due = []
        show(board=dict(about=R.sheet["about"], team=[dict(dex=m["species"], name=m["name"], level=m.get("level") or strategy.level(m), fallen=bool(R.rules and R.rules.switch(m))) for m in G.party() + pcbox.boxed()][:24]))
    f = os.path.join(DATA, "place.txt")
    if g.place:
        if g.place != R.filed: open(f, "w", encoding="utf-8").write(g.place); R.filed = g.place
    elif os.path.exists(f): g.place = R.filed = open(f, encoding="utf-8").read()
    if op == "run" and R.ask: out["ask"] = R.ask
    if op == "observe": out["plan"] = plan_read()
    if op == "observe": out["story"] = story(30); out["functions"] = [_signature(k, s) for k, s in _kept().items() if s.startswith("def ")]
    if R.rules and "state" in out and out["state"].get("scene") != "unreadable":
        with contextlib.suppress(Exception): out["state"]["nuzlocke"] = dict(fallen=[m["name"] for m in R.rules.dead.values()], places_used={k: f'{v["species"]} ({v["end"]})' for k, v in R.rules.places.items()}, team=R.rules.lost(G.party(), pcbox.boxed()) or "standing")
    out["note"] = note_read(); DONE[q["id"]] = out
    for k in list(DONE)[:-20]: del DONE[k]
    return out


class Server(socketserver.TCPServer): allow_reuse_address = False


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        line = self.rfile.readline()
        if not line: return
        try: r = handle(json.loads(line))
        except Exception: r = dict(host_error=traceback.format_exc()[-3000:])
        with contextlib.suppress(OSError): self.wfile.write(json.dumps(r, ensure_ascii=False, default=str).encode() + b"\n")


if __name__ == "__main__":
    server = Server(("127.0.0.1", PORT), Handler)      # a second host fails here, before it can touch the game
    os.makedirs(G.WALKS, exist_ok=True); g = G.Game(); threading.Thread(target=_watch_game, daemon=True).start(); threading.Thread(target=_pace, daemon=True).start(); threading.Thread(target=boot.meter, args=(os.path.join(os.path.dirname(VIEW_FILE), "fps.json"),), daemon=True).start(); print("ready", flush=True); server.serve_forever()
