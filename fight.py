"""Battle as single commands. Every command returns all messages that appeared, what changed, and the next decision to make."""
import re, struct
from boot import time
from PIL import ImageStat
import boot, ui, menu
from addr import A
import game as G
from boot import press, rd

UI = ((0x30000000, 0x31200000),)
_far = ui.Near(((0x31200000, 0x33000000),)); _double = [-1e9]      # _double: when two of ours were last seen out; one may fall, and the battle stays a double one


def look(sure=False):
    """What the battle shows. With two on our side (a partner's counts), or in a Battle Royal, the lower screen's words, the moves too, stand further up in memory than in a single battle (12-23)."""
    if sure: return ui.scan(((0x30000000, 0x33000000),), sure=True)      # before anything is pressed: every word there is, wherever it stands
    s = ui.scan(UI)
    if any(i["screen"] == "bottom" for i in s): return s
    rec = _records(); ours = {p["name"] for p in G.party()} | {r["name"] for i, r in rec.items() if 6 <= i < 12}      # a partner's too: beside Hau it is a double battle as well (12-23)
    if sum(i["screen"] == "top" and i["y"] > 150 and i["text"] in ours for i in s) > 1 or _royal(s, rec): _double[0] = time.time()
    return s + _far() if time.time() - _double[0] < 600 else s


def anywhere():
    """The same for the pages one opens oneself (the bag, the team, the balls): wherever their words stand. look() reads one stretch of memory only, and after a restart of the emulator a page can
    stand outside it for good (12-24: no potion could be used against Nanu, the "Use" button was not seen)."""
    return ui.scan()


LEARN = re.compile(r"Forget a move|Forget!|Give up on|Keep old moves|Should a move be|to forget another move|stop learning|Which move", re.I)
# the game's own words (its text files 12 and 123): questions answered on the lower screen without a Yes or No, and what it says when it will not have an item or a ball
SPREAD = {"Icy Wind", "Rock Slide", "Razor Leaf", "Hyper Voice", "Dazzling Gleam", "Heat Wave", "Blizzard", "Swift", "Struggle Bug", "Disarming Voice", "Air Cutter", "Snarl", "Acid", "Bubble", "Powder Snow", "Muddy Water", "Twister", "Electroweb", "Incinerate", "Growl", "Leer", "Tail Whip", "String Shot",
          "Sweet Scent", "Cotton Spore", "Poison Gas", "Razor Wind", "Eruption", "Water Spout", "Diamond Storm", "Core Enforcer", "Clanging Scales", "Land's Wrath", "Land’s Wrath"}      # they strike every foe and nobody else, whichever name is touched
ASK = re.compile(r"^(Switch Pokémon|Keep Battling|Use Next Pokémon|Add to your party|Send to a Box( as is)?|Place in your Bag|Please select a Pokémon to swap.*)$")
NO = re.compile(r"^(No! You can.t catch|It.s no good!|It.s impossible to aim|You can.t throw a Poké Ball|You can.t catch Necrozma|There is no room left in the PC|The item can.t be used on|Kukui.s words echoed)")
COMMAND = dict(pokemon=(40, 75), bag=(40, 160), fight=(290, 120), run=(160, 222))
N = menu.N


SIDES, STEP = A.SIDES, 0x330                 # live battle records: six for each of four sides; ours, a partner's, theirs, a second foe's


def _stages(b):
    """Stat changes, of which a record keeps seven: 6 is none, 0 to 12. Checked against what the game said for Attack (Intimidate, Meteor Mash) and Special Defense (Psychic), 12-24."""
    return {n: v - 6 for n, v in zip(("Attack", "Defense", "Sp. Atk", "Sp. Def", "Speed", "accuracy", "evasiveness"), b) if v != 6} if len(b) == 7 and max(b) <= 12 else {}


def _called(rec, royal):
    """Our side of the table, each under the name we gave it."""
    p = G.party(); return [dict(x, name=p[i]["name"]) if i < len(p) and p[i]["species"] == x["species"] else x for i, x in rec.items() if i < (6 if royal else 12)]


def _staged(shown, rec):
    """Each name plate with its stat changes, as the game's own info page has them. The line that tells of an aura can go by unread (12-24: a Blacephalon two stages up knocked Fugue out from full HP).
    Two of one name on a side: neither gets any. A foe in disguise goes by its plate, which no record that is out bears, so nothing is given away."""
    for x in shown:
        m = [q.get("stages") for q in rec if q.get("out") and q["name"] == x["name"]]
        if len(m) == 1 and m[0]: x["stat_stages"] = m[0]
    return shown


def _records():
    """{place in the table: record}. They outlive the battle."""
    d = rd(SIDES, STEP * 24 + 0x20) or b""; out = {}
    for i in range(24):
        if len(d) < STEP * i + 0x20: break
        h, z, _, sp, mx, cu = struct.unpack_from("<IIIHHH", d, STEP * i)      # z: whom it is disguised as (Illusion), else 0
        if (z == 0 or 0x30000000 <= z < 0x34000000) and 0x30000000 <= h < 0x34000000 and 0 < sp <= 807 and 0 < mx <= 999 and cu <= mx: out[i] = dict(name=N["species"][sp], species=sp, hp=cu, max_hp=mx, level=d[STEP * i + 0x18], out=bool(d[STEP * i + 0x1C] & 0x80), me=h, like=z, pp={m: n for m, n in (struct.unpack_from("<HB", d, STEP * i + 0x1FC + 14 * k) for k in range(4) if len(d) >= STEP * (i + 1)) if m}, stages=_stages(d[STEP * i + 0x1EA:STEP * i + 0x1F1]))
    return out


def mons(): return list(_records().values())
def foes(): return [r for i, r in _records().items() if i >= 12]


def bag_rows(low): return [i for i in low if (i["x"] == 235 and 40 <= i["y"] <= 220) or (i["x"] == 237 and i["y"] < 205)]      # Sun, Ultra Sun


PLATES = ((41, 12), (308, 12), (41, 208), (308, 208))      # the names in a Battle Royal: one in each corner, ours at the lower left


def _royal(s, rec):
    """Four sides, everybody against everybody: only then does a name stand in the upper left corner. The place a partner has in the table is a foe's then."""
    names = {r["name"] for r in rec.values()}; return any(i["screen"] == "top" and (i["x"], i["y"]) == PLATES[0] and i["text"] in names for i in s)


def state(s=None):
    """None when no battle is on. menu: command, moves, party, party_forced, switch_offer, bag, balls, learn, choice or None (animation)."""
    s = look() if s is None else s; rec = _records(); top = [i for i in s if i["screen"] == "top"]; royal = _royal(s, rec); theirs = [r for i, r in rec.items() if i >= (6 if royal else 12)]
    if not rec: return None
    low = [i for i in s if i["screen"] == "bottom"]; t = [i["text"].replace("\n", " ") for i in low]
    msg = " ".join(i["text"].replace("\n", " ") for i in sorted(top, key=lambda i: i["y"]) if i["x"] < 20 and i["y"] > 185 and len(i["text"]) > 5 and i["w"] > 200)
    ours, others = {r["name"] for i, r in rec.items() if 6 <= i < 12 and not royal} | {p["name"] for p in G.party()}, {r["name"] for r in theirs}      # with two on a side the plates need not stand where a single one does: a name tells
    foes = [i["text"] for i in sorted(top, key=lambda i: i["x"]) if (i["y"] < 60 and i["x"] > 200 or i["y"] < 100 and i["text"] in others) and len(i["text"]) > 2 and not i["text"].isdigit()]
    mine = [i["text"] for i in top if (i["y"] > 150 or i["y"] > 100 and i["text"] in ours) and i["w"] < 200 and len(i["text"]) > 2 and not i["text"].isdigit()]
    if royal: foes, mine = ([i["text"] for i in sorted(top, key=lambda i: (i["y"] > 100, i["x"])) if (i["x"], i["y"]) in PLATES and (i["x"], i["y"]) != PLATES[2] and i["text"] in others], [i["text"] for i in top if (i["x"], i["y"]) == PLATES[2] and i["text"] in ours])
    if any(LEARN.search(i["text"]) for i in s): kind = "learn"      # its page of moves looks like the one for fighting
    elif any("Move info" in x for x in t): kind = "moves"
    elif any(x.startswith(("Choose a Pok", "Which Pok")) for x in t) or "Switch" in t: kind = "party"
    elif any(ASK.match(x) for x in t): kind = "choice"
    elif "Poké Balls" in t: kind = "balls"
    elif bag_rows(low) and not royal and not _command_up(low): kind = "bag"      # a Battle Royal has none, and its page of targets puts two names where a bag has its rows
    elif "Yes" in t or any(i["text"] == "Yes" for i in top): kind = "choice"
    else: kind = "command" if _command_up(low) else None
    known = {N["moves"][k] for p in G.party() for k in p["moves"]}
    if kind != "moves" and (any(LEARN.search(i["text"]) for i in s) or sum(x in known for x in t) >= 4): kind = "learn"
    if kind is None and len(q := _targets(s, dict(foes=foes, mine=mine), theirs)) > 1 and any(i["theirs"] for i in q): kind = "target"
    return dict(menu=kind, message=msg, foes=_staged(_theirs(foes, theirs), theirs), mine=_staged(_ours(mine), _called(rec, royal)),
                moves=[i["text"] for i in sorted(low, key=lambda i: i["y"]) if 160 < i["x"] < 180 and i["y"] < 200] if kind == "moves" else [], text=t)


def _ours(plates):
    """Ours on the field by the names their plates show. Under an Illusion a plate shows another's name; the records tell who really stands there. With both of
    them out two plates read the same: then each gets one, with its own HP, though which stands on which side cannot be told."""
    p, r = party_hp(), _records(); out = []
    for shown in plates:
        real = next((i for i, x in enumerate(p) if x["name"] == shown), None); may = []
        if real is not None:
            may = [dict(name=x["name"], looks_like=shown, hp=x["hp"], max_hp=x["max_hp"]) for i, x in enumerate(p) if i != real and (q := r.get(i, {})).get("like") and q.get("out") and q["hp"] > 0 and q["like"] == r.get(real, {}).get("me")]
            me = dict(name=shown, hp=p[real]["hp"], max_hp=p[real]["max_hp"]); may = [me] + may if r.get(real, {}).get("out") else may or [me]
        k = sum(o.get("looks_like", o["name"]) == shown for o in out); out.append(may[min(k, len(may) - 1)] if may else dict(name=shown))
    return out


def party_hp():
    """The team with its HP as the battle has it: by place in the team, checked by species. A level gained in the middle of a battle raises the full HP
    there at once, while the party's own record hears of it, and of every blow since, only when the battle is over."""
    r = _records(); out = []; fits = lambda x, p: x["species"] == p["species"] and x["max_hp"] >= p["max_hp"]
    for i, p in enumerate(G.party()):
        x = r.get(i)
        if not x or not fits(x, p):
            same = [y for k, y in r.items() if k < 6 and fits(y, p)]; x = same[0] if len({(y["hp"], y["max_hp"]) for y in same}) == 1 else None
        out.append(dict(p, hp=x["hp"], max_hp=x["max_hp"], level=max(p["level"], x.get("level", 0)) if x.get("level", 0) <= 100 else p["level"], pp=[x.get("pp", {}).get(m, n) for m, n in zip(p["moves"], p["pp"])]) if x else p)      # the PP too: a move had run dry unnoticed (12-24)
    return out


def _share(name, theirs):
    """What is left of a foe, as finely as its bar shows. Twins with different HP cannot be told apart by name."""
    v = {max(1, round(x["hp"] / x["max_hp"] * 48)) / 48 for x in theirs if x["name"] == name and x["hp"]} or {0.0 for x in theirs if x["name"] == name}; return v.pop() if len(v) == 1 else "unknown"


def _bar(im, side):
    """How full the bar of one of two foes is drawn, 0 left and 1 right: a coloured stretch, then grey to the end. None when no such bar is there."""
    c = [max(p) - min(p) > 90 for p in (im.getpixel((x, 55)) for x in range((367, 687)[side], (573, 893)[side]))]; n = sum(c)
    return n / len(c) if all(c[:n]) else None


def _theirs(plates, theirs):
    """The foes on the field from left to right. Two of one name but with different HP are told apart by the bars over their heads."""
    out = [dict(name=f, hp_ratio=_share(f, theirs)) for f in plates]
    if len(out) == 2 and [f["hp_ratio"] for f in out] == ["unknown"] * 2 and plates[0] == plates[1]:
        two = [x for x in theirs if x["name"] == plates[0] and x["hp"]]; two = two if len(two) == 2 else [x for x in two if x["out"]]
        im = boot.screens()[0]; bars = [_bar(im, 0), _bar(im, 1)]
        if len(two) == 2 and None not in bars:
            two = sorted((x["hp"] / x["max_hp"] for x in two), reverse=bars[0] > bars[1])
            if all(abs(a - b) < .08 for a, b in zip(two, bars)):      # while a blow is being shown the bar lags behind
                for f, a in zip(out, two): f["hp_ratio"] = round(a * 48) / 48
    return out


def _command_up(low):
    """FIGHT red on the right, POKEMON green and BAG amber on the left, at full brightness."""
    if any(i["w"] > 60 for i in low): return False
    im = menu.picture(); red, green, amber = (ImageStat.Stat(im.crop(b)).mean for b in ((262, 60, 318, 185), (4, 50, 70, 105), (4, 135, 70, 190)))
    return red[0] > 150 and red[0] > red[1] + 80 and green[1] > 110 and green[1] > green[0] + 30 and (amber[0] > 120 and amber[0] > amber[2] + 70 or amber[1] > 170 and amber[1] > amber[0] + 100)      # in a Battle Royal there is no bag: POKEMON fills the whole left side


def _to_command(tmax=20):
    t0 = time.time(); last, still, bare = None, 0, 0
    while time.time() - t0 < tmax:
        b = state()
        if b is None: return None
        if b["menu"] == "command": return b
        still = still + 1 if b["message"] and b["message"] == last else 0; last = b["message"]
        if still > 5 and b["menu"] is None and not b["message"].startswith("What will"):
            if (c := state(look(True))) and c["menu"] is None and c["message"] == last: press("A", .06)
            still = 0; continue      # a line that waits for a button
        bare = bare + 1 if b["menu"] is None and not b["message"] else 0
        if b["menu"] in ("moves", "party", "bag", "balls", "target") or bare > 12: press("B", .1); time.sleep(.6); bare = 0      # bare: an empty pocket shows no text at all
        else: time.sleep(.2)
    return b


def _back():
    """Control is really back: we stand somewhere, a field camera looks at us, and it is still so a moment later. The camera often
    lives at a new address after a battle, so it is looked for afresh, not only where it was."""
    for k in range(2):
        if not G.pos().any() or G.CAM.get() is None or k == 0 and not menu.in_field() or menu.picture().getpixel((160, 20))[2] > 235: return False
        time.sleep(.35)
    return True


class Ear:
    """Follows the lines of the battle's message box by reading only that box, many times a second. A full look at the screen takes longer than a short line
    stays up at this speed. The boxes are learned from full looks; each points at its own text, which tells whether it is still one."""
    boxes = {}                                # address: the text it held when last read

    def __init__(self): self.new = []            # what changed since the last turn was watched counts as new: the first line can be up before the watching starts

    def _read(self, a):
        d = rd(a, 0x140 + 400)
        if not d or len(d) < 0x142 or struct.unpack_from("<I", d)[0] != a + 0x140: self.boxes.pop(a, None); return
        t = ui.text_at(d, 0x140, 396).replace("\n", " ").strip()
        if t == self.boxes.get(a) or len(t) < 4 or ui.PLACE.match(t): return
        self.boxes[a] = t
        if self.new and t.startswith(self.new[-1]): self.new[-1] = t      # still being written
        else: self.new.append(t)

    def listen(self):
        for a in list(self.boxes): self._read(a)

    def learn(self, s):
        """The lines in boxes not known yet, top to bottom; those of known boxes are heard anyway."""
        new = []
        for i in sorted(s, key=lambda i: i["y"]):
            if i["screen"] == "top" and i["x"] < 20 and i["y"] > 185 and len(i["text"]) > 5 and i["w"] > 200 and i["addr"] not in self.boxes:
                new.append(i["text"].replace("\n", " ").strip())
                if i["addr"]: self.boxes[i["addr"]] = new[-1]
        return new

    def take(self): t, self.new = self.new, []; return t


FELL = {}                                     # ours that were seen at 0 HP in the battle: after a lost one the game heals the team before anyone looks


def _watch_fallen(zero):
    """At 0 for three looks running, so that a record caught half written condemns nobody."""
    now = {str(p["key"]): p for p in party_hp() if p["hp"] == 0}
    for k in list(zero):
        if k not in now: del zero[k]
    for k, p in now.items():
        zero[k] = zero.get(k, 0) + 1
        if zero[k] >= 3: FELL[k] = p


def _targets(s, b, theirs=None):
    """The names to pick from when more than one can be hit: the foes from left to right, then our own side."""
    name = lambda x: x["name"] if isinstance(x, dict) else x; rec = _records(); ours = {name(x) for x in b["mine"]} | {p["name"] for p in G.party()} | {r["name"] for i, r in rec.items() if 6 <= i < 12 and not _royal(s, rec)}
    them = {name(x) for x in b["foes"]} | {x["name"] for x in ([r for i, r in rec.items() if i >= (6 if _royal(s, rec) else 12)] if theirs is None else theirs) if x["hp"]}
    q = [dict(i, theirs=i["text"] in them and (i["text"] not in ours or i["y"] < 110)) for i in s if i["screen"] == "bottom" and i["text"] in ours | them]      # one name on both sides: the foes stand in the upper row
    return sorted(q, key=lambda i: (not i["theirs"], i["x"], i["y"]))


def _resolve(asked, wait=120, target=None):
    """Watch until the next decision; collects every line that was shown."""
    ear, log = Ear(), []; ui.between[0] = ear.listen
    try:
        r = _watch(asked, wait, target, ear, log); ear.listen()
        for m in ear.take(): _note(log, m)       # what came up while the decision was being looked at
        return r
    finally: ui.between[0] = None


def _note(log, m):
    if log and m.startswith(log[-1]): log[-1] = m
    elif not m.startswith("What will"[:max(4, len(m))]) and not m.endswith("is awaiting your directions..."): log.append(m)


def _watch(asked, wait, target, ear, log):
    last, t0, gone, still, zero = "", time.time(), 0, 0, {}; same, since = None, time.time(); own = 0; left = None; moved = time.time()      # still: how long nothing has been said, in thirds of a second
    while time.time() - t0 < wait:
        s = look(); no = [x for x in (i["text"].replace("\n", " ") for i in s) if NO.match(x)]
        if no:                                       # the ball or the item stays in the bag: read the reason, and go back to where the turn is chosen
            time.sleep(.6); press("A", .1); time.sleep(.6); b = _to_command(6)
            if b and b["menu"] == "command": return dict(outcome="not_allowed", asked=asked, said=no, log=log)
            return dict(outcome="question", asked=asked, said=no, log=log, text=b["text"] if b else no)
        b = state(s); heard = ear.take()
        now = (b and b["menu"], sorted((i["screen"], i["text"]) for i in s)); since = since if now == same and not heard else time.time(); same = now
        if b and time.time() - since > 25: return dict(outcome="other_screen", asked=asked, log=log, menu=b["menu"], text=[i["text"].replace("\n", " ") for i in s], how="nothing has moved for a while: a page these commands do not know. see() shows it; press(), tap() and tap_text() work it")
        for m in heard + ear.learn(s): _note(log, m)
        if b and not b["foes"] and not b["mine"] and not b["message"] and b["menu"] is None: b = None      # the records outlive the battle
        if b is None:
            left = left or time.time(); gone = 5 if time.time() - left > 1.6 else 1
            if gone > 4 and G.windows(): gone = 1000                  # people are talking again: the battle is over, the talk is advance()'s
            if gone == 1000 or gone > 4 and _back(): _double[0] = -1e9; return dict(outcome="battle_over", asked=asked, log=log, party=[dict(name=m["name"], level=m["level"], hp=m["hp"], max_hp=m["max_hp"]) for m in G.party()])
            if gone > 4:
                all_ = ui.scan(); t = [i["text"].replace("\n", " ") for i in all_ if len(i["text"]) > 5]
                if t and t[-1] not in log: log += [x for x in t if x not in log]
                w = [i for i in all_ if i["text"] in ("Yes", "No") or LEARN.search(i["text"]) or ASK.match(i["text"].replace("\n", " "))]
                if w: return dict(outcome="question", asked=asked, log=log, text=t)
                if any(i["text"] in ("Yes", "No") or LEARN.search(i["text"]) or ASK.match(i["text"].replace("\n", " ")) for i in ui.scan(sure=True)): continue      # seen only by the whole look: its page is known from now on
                press("A", .08)
            time.sleep(.3); continue
        left = None; m = b["message"]
        if b["foes"] or b["mine"]: _watch_fallen(zero)
        if m and m != last or heard: last, moved = m or last, time.time()
        still = int((time.time() - moved) * 3)
        if time.time() - t0 > 1.5:
            if b["menu"] == "moves" and still > 3: press("B", .1); time.sleep(.5); continue      # the move list is open: it is our turn, one step further in
            if b["menu"] == "command":
                for _ in range(12):                 # the name plates slide in a moment after the menu
                    if b["foes"] and b["mine"]: break
                    time.sleep(.15); b = state() or b
                return dict(outcome="your_turn", asked=asked, log=log, battle={k: b[k] for k in ("foes", "mine")})
            if b["menu"] == "party": return dict(outcome="choose_next_pokemon", asked=asked, log=log, party=[dict(slot=i + 1, name=p["name"], hp=p["hp"], max_hp=p["max_hp"]) for i, p in enumerate(party_hp())])
            if b["menu"] == "choice" and not any(x in ("Yes", "No") for x in b["text"]) and still < 3: time.sleep(.08); continue      # the sentence above the buttons is still being written
            if b["menu"] in ("choice", "learn"): return dict(outcome="question", asked=asked, log=log, text=b["text"])
            if b["menu"] == "target" and still > 4 or b["menu"] is None and b["text"] and m.startswith("What will") and still > 12:
                if target is not None or [i["theirs"] for i in _targets(s, b)].count(True) == 1: s = look(True); b = state(s) or b      # who is number 2 depends on everybody having been seen
                x = _targets(s, b)
                if target is None and asked in SPREAD and own < 2 and x and x[0]["theirs"]: target = 1; own += 1
                if target is None and [i["theirs"] for i in x].count(True) == 1 and own < 2: target = 1 + own * (len(x) - 1) if len(x) == 2 else 1; own += 1      # one foe left: that is whom it is for. When the page does not take it, the move is one we use on ourselves (Hone Claws, Roost)
                if target is not None and (x := _targets(s, b)):
                    w = [i for i in x if i["text"] == target] if isinstance(target, str) else x[target - 1:target]
                    if w: ui.tap(w[0]["x"], w[0]["y"]); target, moved = None, time.time(); time.sleep(.5); continue
                return dict(outcome="choose_target", how="call move() again with target=1, 2, ... in the order of `targets`", targets=[i["text"] for i in _targets(s, b)], asked=asked, log=log, text=b["text"], battle={k: b[k] for k in ("foes", "mine")})
        # the loser's last words may be a question to nobody. "You defeated ..." can go by unseen, so a stage without name plates and nothing to pick will do, after a longer look
        speech = m.endswith("?") and not LEARN.search(m) and (any(x.startswith("You defeated") for x in log) or still > 25 and not b["foes"] and not b["mine"] and "nickname" not in m)
        if "about to send in" in " ".join(log[-3:] + [m]) and still < 24 and not speech: time.sleep(.08); continue      # goes on by itself, to a question whose first button is under A (12-24, Hapu: the team page opened unasked)
        if still > 3 and b["menu"] is None and not m.startswith("What will") and (speech or m.endswith(("!", ".", "…")) or still > 12 and m and not m.endswith("?")): (c := state(look(True))) and c["menu"] is None and c["message"] == m and press("A", .06); moved = time.time()      # looked at whole first: a question may stand where none has stood before. A dancer's last words end with a ♪ (12-23): whatever stands that long is finished
        if still > 60 and b["menu"] is None and m.endswith("?"): return dict(outcome="question", asked=asked, log=log, text=b["text"] or [m])      # a question is never answered here, not even by its first line
        time.sleep(.04); ear.listen(); time.sleep(.04)
    return dict(outcome="time", asked=asked, log=log, battle=state())


def move(name, target=None, z=False):
    """Use a move by its name. z=True: with Z-Power, for the one who holds the crystal of the move's type; the result then says whether it was a Z-Move."""
    b = _to_command()
    if not b: return dict(outcome="no_battle")
    if b["menu"] != "command": return dict(outcome="not_your_turn", battle=b)
    ui.tap(*COMMAND["fight"]); t0 = asked = time.time()
    while time.time() - t0 < 8:
        s = look() if time.time() - t0 < 1.5 else anywhere(); b = state(s)
        if b and b["menu"] == "moves" and b["moves"]: break      # the page can stand there before its words do
        if b and b["menu"] == "command" and time.time() - asked > 1: ui.tap(*COMMAND["fight"]); asked = time.time()      # the menu can be drawn before it listens
    else: return dict(outcome="moves_did_not_open", battle=b)
    for _ in range(6):
        f = [i for i in s if i["screen"] == "bottom" and i["text"] == name]
        if f: break
        time.sleep(.25); s = anywhere(); b = state(s) or b
    if not f: press("B", .1); return dict(outcome="no_such_move", moves=b["moves"])
    if z: time.sleep(.3); ui.tap(55, 130); time.sleep(1.2)      # the Z-POWER button; the moves keep their places
    time.sleep(.2); ui.tap(f[0]["x"] + 60, f[0]["y"]); time.sleep(.8); b = state()
    for _ in range(2 if z else 0):                   # the page turns over for the Z-Moves, and a touch meanwhile is lost (12-24, against Lusamine)
        if not b or b["menu"] != "moves": break
        time.sleep(.6); b = state()
        if b and b["menu"] == "moves": ui.tap(f[0]["x"] + 60, f[0]["y"]); time.sleep(.8); b = state()
    if b and b["menu"] == "moves": return dict(outcome="move_refused", asked=name, text=b["text"])
    r = _resolve(name, target=target)
    if z and r["outcome"] == "choose_target": r["z_power"] = "on; it stays on when you now give the target"      # not "z_move: False": nothing has been used yet (12-23, before the Totem Mimikyu)
    elif z and "log" in r: r["z_move"] = any("surrounded itself with its Z-Power" in x and not x.startswith(("The ", "Totem ")) for x in r["log"])
    return r


def switch(slot):
    b = state()
    if not b: return dict(outcome="no_battle")
    if b["menu"] != "party":
        b = _to_command()
        if not b or b["menu"] != "command": return dict(outcome="not_your_turn", battle=b)
        ui.tap(*COMMAND["pokemon"]); time.sleep(1.2)
    name = party_hp()[slot - 1]["name"] if slot <= len(party_hp()) else None
    for _ in range(12):                              # the team page can take longer to come up (12-23)
        f = [i for i in anywhere() if i["screen"] == "bottom" and i["text"] == name]
        if f or not name: break
        time.sleep(.25)
    if not f: return dict(outcome="no_such_pokemon", party=[p["name"] for p in party_hp()])
    ui.tap(f[0]["x"], f[0]["y"]); time.sleep(1.0)
    f = [i for i in anywhere() if i["screen"] == "bottom" and i["text"] in ("Switch", "Switch In", "Send Out")]
    if not f: t = [i["text"] for i in anywhere() if i["screen"] == "bottom"]; press("B", .1); return dict(outcome="cannot_switch", text=t)
    for _ in range(3):                               # the first touch can come before the page listens (12-23): touched again while the button is still there
        ui.tap(f[0]["x"], f[0]["y"]); time.sleep(.6)
        if not any(i["screen"] == "bottom" and i["text"] == f[0]["text"] for i in anywhere()): break
    return _resolve("switch to " + name)


def ball(name="Poké Ball"):
    b = _to_command()
    if not b or b["menu"] != "command": return dict(outcome="not_your_turn", battle=b)
    press("Y", .1); time.sleep(.9)
    for _ in range(30):
        s = anywhere(); cur = next((i["text"] for i in s if i["screen"] == "bottom" and i["x"] == 160 and i["y"] == A.BALL_Y), None)
        if cur is None: press("B", .1); return dict(outcome="no_balls_here", text=[i["text"] for i in s if i["screen"] == "bottom"])
        if cur in (name, name + "s"): press("A", .1); return _resolve("throw " + name)
        press("RIGHT", .06); time.sleep(.25)
    press("B", .1); return dict(outcome="not_in_bag")


_tab = {}                                    # where each sort of item was found last


def _sort(name):
    """Which of the battle bag's pockets an item lies in, as far as its name tells for certain."""
    if re.match(r"(X |Dire Hit|Guard Spec)", name): return "battle"
    if name.endswith("Ball"): return "ball"
    if name.startswith("Roto "): return "rotom"
    if re.match(r"(Antidote|Awakening|Full Heal|(Paralyze|Burn|Ice) Heal|Heal Powder|Lava Cookie|Old Gateau|Casteliacone|Lumiose Galette|Shalour Sable|Big Malasada)$", name): return "cure"
    if re.match(r"((Super |Hyper |Max )?Potion|(Max )?(Ether|Elixir)|Fresh Water|Soda Pop|Lemonade|Moomoo Milk|Energy (Root|Powder)|Revival Herb)$", name): return "heal"


def item(name, slot=None):
    """Use a bag item during battle, on party member slot when it asks for one."""
    if name.endswith("Ball"): return dict(outcome="use_ball_command_instead")
    if slot is not None and not (isinstance(slot, int) and 1 <= slot <= len(G.party())): return dict(outcome="no_such_slot", party=[m["name"] for m in G.party()])
    b = _to_command()
    if not b or b["menu"] != "command": return dict(outcome="not_your_turn", battle=b)
    ui.tap(*COMMAND["bag"]); time.sleep(1.2)
    pages, sort = [], _sort(name); tabs = [170, 212, 253, 295, 128, 191, 233, 274, 308]      # four pockets; with Rotom Powers there is one more, so the places between are tried too
    tabs.sort(key=lambda t: (t != _tab.get(sort), t not in {"battle": (295, 308), "cure": (253, 233), "rotom": (128, 308)}.get(sort, ())))
    for tab, all_of_it in [(t, False) for t in tabs] * bool(sort) + [(t, True) for t in tabs]:
        ui.tap(tab, A.TAB_Y); time.sleep(.5); seen = None; f = []
        for _ in range(25):
            s = anywhere(); rows = bag_rows([i for i in s if i["screen"] == "bottom"]); f = [i for i in rows if i["text"] == name]
            if f: _tab[sort] = tab; break
            if not all_of_it and any(_sort(i["text"]) not in (None, sort) for i in rows): break      # another pocket: not to be leafed through to its end (12-24: 109 s for an X Attack, behind forty kinds of medicine)
            k = [i["text"] for i in rows]
            if k == seen or not k or seen is None and k in pages: break
            if seen is None: pages.append(k)
            seen = k
            for _ in range(7): press("DOWN", .04); time.sleep(.05)
            time.sleep(.2)
        if f: break
    else:
        press("B", .1); time.sleep(.5); return dict(outcome="not_usable_here")
    low = lambda: [i for i in anywhere() if i["screen"] == "bottom"]

    def until(want, tap):
        """Touch, and see that the next page really came; touch again when it did not."""
        for _ in range(4):
            tap(); t0 = time.time()
            while time.time() - t0 < 1.2:
                r = want(low())
                if r: return r
                time.sleep(.1)
    seen = lambda: [i["text"].replace("\n", " ") for i in low()][:14]
    u = until(lambda q: [i for i in q if i["text"].startswith("Use")] or [i for i in q if i["text"].startswith("Which Pok")], lambda: ui.tap(f[0]["x"], f[0]["y"]))
    if u and u[0]["text"].startswith("Use"):
        time.sleep(.3); use = u; u = None; touched = time.time(); ui.tap(use[0]["x"], use[0]["y"]); bare, times = None, 1
        while time.time() - touched < 4 and not u:                  # counted from the last touch: the one that works may be a late one
            q = low(); u = [i for i in q if i["text"].startswith("Which Pok")]
            if u: break
            if any(NO.match(i["text"].replace("\n", " ")) for i in q): return _resolve(name)      # it says why not
            if bag_rows(q) or any(i["text"].startswith("Use") for i in q):
                bare = None
                if time.time() - touched > 1.2 and times < 5: ui.tap(use[0]["x"], use[0]["y"]); touched = time.time(); times += 1
            else:
                bare = bare or time.time()
                if time.time() - bare > .3 and (state() or {}).get("message") or time.time() - bare > 2.5: return _resolve(name)      # the bag closed without asking for whom and the turn goes on: it is in use
            time.sleep(.1)
    if not u: w = seen(); _to_command(); return dict(outcome="target_not_selected", why="the item page did not lead on", screen=w)
    if slot is None: _to_command(); return dict(outcome="needs_slot")
    who = G.party()[slot - 1]["name"]; names = [m["name"] for m in G.party()]; time.sleep(.4); last, stuck = None, 0      # the list stands in battle order, so the right one is known by its name
    for _ in range(24):
        q = low(); big = next((i for i in q if i["x"] == 40 and i["text"] in names), None)
        if big is None: time.sleep(.2); continue
        if big["text"] == who: press("A", .1); break
        stuck = stuck + 1 if last == big["text"] else 0; last = big["text"]
        press("DOWN" if stuck < 3 else "UP", .1); time.sleep(.4)
    else: w = seen(); _to_command(); return dict(outcome="target_not_selected", why=f"{who} could not be reached", screen=w)
    time.sleep(.8); t = [i["text"].replace("\n", " ") for i in low() if i["x"] < 40 and i["y"] < 40 and len(i["text"]) > 6]
    if any("effect" in x for x in t): _to_command(); return dict(outcome="no_effect", said=t)
    return _resolve(f"{name} on {who}")


def run():
    b = _to_command()
    if not b or b["menu"] != "command": return dict(outcome="not_your_turn", battle=b)
    ui.tap(*COMMAND["run"]); return _resolve("run")
