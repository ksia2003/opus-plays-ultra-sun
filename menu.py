"""Menu work as single commands. Each opens what it needs, checks every step by the text on screen, reports the game's own words, and returns to the field."""
import json, os, re, struct
from boot import time
import ui
from boot import inp, lower, press, rd, screens
import game as G
from PIL import ImageStat
from addr import A

N = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "names.json"), encoding="utf-8"))
BAG = A.BAG
POCKETS = {k: (*v, dict(medicine=158, items=183, tms=206, berries=230, key=254, z=302, rotom=134)[k]) for k, v in A.POCKETS.items()}      # offset, slots, x of the tab
TITLES = dict(medicine="Medicine", items="Items", tms="TMs", berries="Berries", key="Key Items", z="Z-Crystals", rotom="Rotom Powers")
TILES = dict(pokemon=(88, 57), pokedex=(230, 57), bag=(88, 113), save=(230, 113))


def bag():
    out = {}
    if not BAG: return out                       # not found yet in this game
    for k, (o, n, _) in POCKETS.items():
        e = [(x & 0x3FF, x >> 10 & 0x3FF) for x in struct.unpack(f"<{n}I", rd(BAG + o, 4 * n))]
        out[k] = [(N["items"][i], c) for i, c in e if i and c]
    return out


def texts(s, screen=None): return [i["text"].replace("\n", " ") for i in s if screen in (None, i["screen"])]


look = ui.Near(((0x30000000, 0x30800000),))


def wait(cond, tmax=5, see=None):
    t0 = time.time()
    while time.time() - t0 < tmax:
        s = (see or look)(); r = cond(s)
        if r: return r if r is not True else s
        time.sleep(.1)
    return None


def tiles_open():
    """Sun's X menu writes no text; its teal lower screen gives it away. Ultra Sun's is yellow, with a label on every button."""
    im = picture()
    if A.LABELS:
        r, g, b = im.getpixel((160, 60)); r2, g2, b2 = im.getpixel((310, 190))
        return r > 225 and g > 215 and b < 190 and r2 > 225 and g2 > 215 and b2 < 160
    r, g, b = im.getpixel((160, 60)); r2, g2, b2 = im.getpixel((310, 190))
    return r < 90 and g > 180 and b > 180 and r2 < 90 and g2 > 180


MENU = ((0x30000000, 0x30800000),)          # bag, party, summary
OTHER = ((0x30800000, 0x33000000),)         # dex, ride list, maps, field windows


ROTOM = []                                  # what the lower screen said when the field was last looked at


def rotom_face(im=None):
    """Rotom's face around the map is lit while we have control and dimmed while an event has it (12-23: 1628 pictures, 40-60 against 160-200, nothing between).
    True, False, or None when the lower screen shows something else."""
    im = im or picture(); mean = lambda box: ImageStat.Stat(im.crop(box)).mean[:3]; (r, g, b), (r2, g2, b2) = mean((0, 180, 8, 220)), mean((312, 180, 320, 220))
    r, g, b = (r + r2) / 2, (g + g2) / 2, (b + b2) / 2
    if r < 1.8 * max(g, b) + 5 or max(mean((152, 14, 168, 34))) > 110: return None
    return True if r > 130 else False if r < 100 else None


EYES = (82, 138, 199)                        # the lower half of Rotom's eyes, the same to within a point in 738 pictures; they flash yellow-green while the Roto Loto is on offer


def eyes_flash(im=None):
    im = im or picture()
    if not rotom_face(im): return False
    a, b = (ImageStat.Stat(im.crop(box)).mean[:3] for box in ((80, 60, 100, 80), (220, 60, 240, 80))); return max(abs((x + y) / 2 - e) for x, y, e in zip(a, b, EYES)) > 16


def _wheel(im):
    """The Roto Loto's white panel where the map was: both its lower corners (measured on the recording of 12-23)."""
    return all(min(ImageStat.Stat(im.crop(box)).mean[:3]) > 225 for box in ((56, 195, 68, 215), (250, 195, 262, 215)))


def roto_loto():
    """Touch the flashing eyes, let the wheel run, read what comes, and stop when the map is back."""
    if not eyes_flash(): time.sleep(.4)
    if not eyes_flash(): return dict(outcome="eyes_do_not_flash")
    had = dict(bag().get("rotom", [])); said, t0, begun, still = [], time.time(), False, 0; ui.tap(90, 68); time.sleep(.8)
    while time.time() - t0 < 60:
        im = picture(); wheel = _wheel(im)
        if begun and not wheel and rotom_face(im):      # the map is back, whatever he still says beside it
            still += 1
            if still >= 2: break
            time.sleep(.35); continue
        w = G.windows()
        if len(w) > 1: return dict(outcome="question", said=said, text=w)      # not ours to answer
        s = [] if w else [i["text"].replace("\n", " ") for i in sorted(ui.scan(OTHER), key=lambda i: i["y"]) if i["screen"] == "bottom" and len(i["text"]) > 6]
        for x in ([" ".join(w[0]).replace("\n", " ")] if w else s):
            if x not in said: said.append(x)
        if w or s or wheel: begun, still = True, 0
        if w: press("A", .1); time.sleep(.7)
        elif s: ui.tap(160, 215); time.sleep(.9)
        elif wheel: ui.tap(160, 170); time.sleep(1.2)      # stops the wheel
        else:
            if not begun and time.time() - t0 > 6: break
            time.sleep(.35)
    now = dict(bag().get("rotom", [])); got = {k: n - had.get(k, 0) for k, n in now.items() if n > had.get(k, 0)}
    return dict(outcome="got_power" if got else "nothing_came", got=got, said=said, powers=now)


def in_field():
    if tiles_open(): return False
    if G.CAM.read() is None and (ui.scan(MENU) or G.CAM.get() is None): return False
    s = ui.scan(OTHER); ROTOM[:] = [i["text"].replace("\n", " ") for i in sorted(s, key=lambda i: i["y"]) if i["screen"] == "bottom" and len(i["text"]) > 1]
    return not any(i["screen"] == "top" for i in s)      # the Rotom Dex chats on the lower screen at any time


def close_all():
    """Back out with B until the field answers again."""
    t0 = time.time(); quiet = 0
    if not G.afoot() and G.battle(): return False      # nothing of ours is open there
    while time.time() - t0 < 15:
        if tiles_open(): press("B", .08); time.sleep(.5); continue
        if G.CAM.read() is not None and in_field(): return True
        if ui.scan(MENU) or quiet >= 3: press("B", .08); quiet = 0; time.sleep(.25)
        else: quiet += 1; time.sleep(.2)          # a fade between screens: wait, do not mash
    return in_field()


def wait_tiles():
    for _ in range(25):
        if tiles_open(): time.sleep(.15); return True
        time.sleep(.06)
    return False


def _tile(name):
    if not A.LABELS: ui.tap(*TILES[name]); return
    f = [i for i in ui.scan() if i["screen"] == "bottom" and i["text"].replace("\n", " ").strip() == A.LABELS[name]]
    if f: ui.tap(f[0]["x"], f[0]["y"] - (18 if name != "save" else 0))


def open_tile(name, ready):
    """Open the main menu and one of its tiles. Only out in the field: a trainer may have walked up meanwhile, and in a battle these touches would land on FIGHT and its
    moves (12-23, turn 1730: 45 s of touching beside an Archen, by luck without a hit)."""
    t0 = time.time()
    while not tiles_open() and not (G.afoot() and in_field()):
        if time.time() - t0 > 1.5: return None
        time.sleep(.2)
    for attempt in range(2):
        if attempt and not G.afoot(): return None
        if not tiles_open():
            press("X", .1); wait_tiles()
        _tile(name)
        s = wait(ready, 4)
        if s: return s
        close_all()
    return None


def _bag_up(s): return [i for i in s if i["screen"] == "top" and (i["text"] in ("SORT", "MONEY") or i["y"] < 25 and i["text"] in TITLES.values())]      # it opens on the pocket used last; an empty one offers no sorting


def _open_item(name):
    b = bag(); pocket = next((k for k, v in b.items() if any(n == name for n, _ in v)), None)
    if not pocket: return None, dict(outcome="not_in_bag")
    if not open_tile("bag", _bag_up): return None, dict(outcome="bag_did_not_open", **({} if G.afoot() else {"why": "we are not standing in the field: a battle or an event is on"}), screen=texts(ui.scan())[:14])
    x = POCKETS[pocket][2]; there = lambda s: TITLES[pocket] in texts(s, "top") or any(b[pocket][0][0] == t for t in texts(s, "bottom"))
    for tab in (x, x, *(t for t in range(110, 303, 24) if abs(t - x) > 6)):      # a touch can be lost; past two of them the tab is not where we think, so every one is looked at
        ui.tap(tab, A.TAB_Y)
        if wait(there, 1.5): break
    else: return None, dict(outcome="pocket_did_not_open", pocket=pocket)
    order = [n for n, _ in b[pocket]]; time.sleep(.3)
    for _ in range(12):
        head = [i["text"] for i in look() if i["screen"] == "top" and 40 <= i["y"] <= 50 and i["w"] > 200]
        cur = next((n for n in order if head and (head[0] == n or head[0].startswith(n + " "))), None)
        if cur is None: time.sleep(.2); continue
        if cur == name:                               # the upper screen names what the cursor is on
            press("A", .1); return True, None
        gap = order.index(name) - order.index(cur)
        for _ in range(abs(gap)): press("DOWN" if gap > 0 else "UP", .035); time.sleep(.04)
        time.sleep(.3)
    return None, dict(outcome="not_reached")


def _action(label):
    """Touch one of the things to do with an item, and see that the page went on: the game sometimes misses the first touch."""
    on = lambda s: [i for i in s if i["screen"] == "bottom" and i["x"] > 280 and i["text"].startswith(label)]      # the button itself: the question on the next page holds the same words ("... want to use this item on?")
    r = wait(on, 3)
    if not r: return dict(outcome="action_not_offered", offered=[i["text"] for i in look() if i["screen"] == "bottom" and i["x"] > 280])
    for _ in range(4):
        ui.tap(r[0]["x"], r[0]["y"]); t0 = time.time()
        while time.time() - t0 < 1.5:
            time.sleep(.15); q = on(look())
            if not q: return None
            r = q
    return dict(outcome="menu_did_not_answer")


def picture():
    """The lower screen, 320x240."""
    return lower()


def arrow(im=None):
    """Where the red menu cursor is on the lower screen (left tip), or None."""
    import numpy as np
    a = np.asarray(im or picture()).astype(int); m = (a[..., 0] > 190) & (a[..., 1] < 110) & (a[..., 2] < 110)
    ys, xs = np.where(m)
    if len(xs) < 12: return None
    best = None
    for x0 in range(0, 320, 8):
        k = (xs >= x0) & (xs < x0 + 20)
        for y0 in range(0, 240, 6):
            c = int((k & (ys >= y0) & (ys < y0 + 18)).sum())
            if best is None or c > best[0]: best = (c, x0 + 10, y0 + 9)
    return best[1:] if best[0] >= 12 else None


def _pick_bag_target(slot, see=None):
    """The enlarged card in the bag's target prompt is the one under the cursor; its name stands 32 lower for each slot."""
    names = [m["name"] for m in G.party()]
    if slot > len(names): return False
    for _ in range(16):
        big = [i for i in (see or look)() if i["screen"] == "bottom" and i["x"] == 40 and i["text"] in names]
        if not big: time.sleep(.2); continue
        at = round((big[0]["y"] - 12) / 32) + 1
        if at == slot: press("A", .1); return True
        press("DOWN" if at < slot else "UP", .08); time.sleep(.35)
    return False


def use_item(name, slot=None, times=1):
    """Use a bag item in the field, on party member slot (1-6) if it asks for one. times: that many of it one after another on the same one, without closing the bag."""
    times = max(1, min(int(times), 99))
    count = lambda: dict(sum(bag().values(), [])).get(name, 0); had = count(); _, err = _open_item(name)
    err = err or _action("Use this item")
    if err: close_all(); return err
    said, before, t0, chosen, again, left = [], G.party(), time.time(), False, 0, had
    time.sleep(.6)
    while time.time() - t0 < 25:
        if name.startswith("Roto ") and not said and count() < had:      # gone without asking for anybody: a Rotom Power leaves the bag and says so in the field (12-23: 30 s and "no_effect" for one that worked)
            t1 = time.time()
            while time.time() - t1 < 8:
                w = G.windows()
                if w: said += [t for t in [" ".join(w[-1]).replace("\n", " ")] if t not in said]; press("A", .1); time.sleep(.5)
                elif said and in_field(): break
                else: time.sleep(.2)
            break
        s = ui.scan(MENU) if chosen else look(); low = texts(s, "bottom")      # what is said after the choice can stand outside the stretch the quick look has settled on
        yes = [i for i in s if i["text"] == "Yes"]
        if yes and chosen and name.endswith(" Z"): ui.tap(yes[0]["x"], yes[0]["y"]); time.sleep(.9); continue      # "already holding ...: swap them?"
        if any("Which Pok" in t for t in low):
            if chosen:                              # the prompt stays up while the choice sinks in, and comes back when more are left
                took = count() < left or bool(said) and said[-1].startswith("It won") if left < had else said or G.party() != before      # from the second one on the words are old: the bag tells
                if took or time.time() - chosen > 9:
                    if [m["level"] for m in G.party()] != [m["level"] for m in before]:      # a level gained: an evolution may be about to start, and closing the bag with B would stop it
                        g = wait(lambda s: [t for t in texts(s) if "evolv" in t], 4, ui.scan)
                        if g: return dict(outcome="event_started", text=g, said=said)
                    if had - count() < times and count() and said and not said[-1].startswith("It won") and count() < left: left, chosen, again, t0 = count(), False, 0, time.time(); time.sleep(.2); continue      # the page is back and asks for the next one
                    break
                if time.time() - chosen > 2 * (again + 1) and again < 3: again += 1; press("A", .1)      # the press came too early for the game
                time.sleep(.2); continue
            if slot is None: close_all(); return dict(outcome="needs_slot")
            if not _pick_bag_target(slot): close_all(); return dict(outcome="target_not_selected")
            chosen = time.time(); time.sleep(.6)
            if name.endswith(" Stone"):              # an evolution takes the screen over without a word in the bag first (12-24: "no_effect" for a Vulpix that was turning into Ninetales)
                g = wait(lambda s: [t for t in texts(s) if "evolv" in t] or [t for t in texts(s, "bottom") if "effect" in t], 12, ui.scan)
                if g and "evolv" in g[0]: return dict(outcome="event_started", text=g, said=said)
            continue
        if chosen or said:                          # a level from an item can start an evolution or a move choice: B would cancel it, A would pick
            grown = [i["text"].replace("\n", " ") for i in ui.scan() if re.search(r"evolv|wants to learn|Forget a move|Give up on", i["text"])]
            if grown: return dict(outcome="event_started", text=grown, said=said)
        msg = [i["text"].replace("\n", " ") for i in s if i["screen"] == "bottom" and i["x"] < 40 and i["y"] < 40 and "What do you" not in i["text"] and len(i["text"]) > 6]
        if msg:
            if msg[0] not in said: said.append(msg[0])
            grown = (chosen or len(said) > 1) and [i["text"].replace("\n", " ") for i in ui.scan(sure=True) if re.search(r"evolv|wants to learn|Forget a move|Give up on", i["text"])]      # certain before A is pressed
            if grown: return dict(outcome="event_started", text=grown, said=said)
            press("A", .1); time.sleep(.6); continue
        if (chosen or said or time.time() - t0 > 6) and in_field(): break
        if said and time.time() - t0 > 15: break
        time.sleep(.2)
    after = G.party(); close_all()
    ch = [dict(slot=i + 1, name=a["name"], hp=[b["hp"], a["hp"]], level=[b["level"], a["level"]], **({"holds": N["items"][a["item"]] if a["item"] else None} if b.get("item") != a.get("item") else {})) for i, (b, a) in enumerate(zip(before, after)) if any(b.get(k) != a.get(k) for k in ("hp", "level", "pp", "moves", "item"))]
    return dict(outcome="used" if ch or count() < had or any("no" not in m and "won" not in m for m in said) else "no_effect", said=said, changed=ch, left=count(), **({"used": had - count()} if times > 1 else {}))


def teach(tm, slot, forget=None):
    """Teach a TM. forget = name of the move to give up when four are known; without it the game's list comes back untouched."""
    _, err = _open_item(tm); err = err or _action("Use this item")
    if err: close_all(); return err
    before = G.party(); said, t0, picked = [], time.time(), False; time.sleep(.6)
    known = lambda s: [i for i in s if i["screen"] == "bottom" and i["text"] in [N["moves"][m] for m in before[slot - 1]["moves"]]]
    while time.time() - t0 < 40:
        s = ui.scan(sure=True); low = texts(s, "bottom")
        if not picked and any("Which Pok" in t for t in low):
            if not _pick_bag_target(slot): close_all(); return dict(outcome="target_not_selected")
            picked = True; time.sleep(1); continue
        k = known(s)
        if len(k) >= 4:
            if not forget: close_all(); return dict(outcome="needs_forget", moves=[i["text"] for i in k[:4]], said=said)
            f = [i for i in k if i["text"] == forget]
            if not f: close_all(); return dict(outcome="no_such_move", moves=[i["text"] for i in k[:4]])
            ui.tap(f[0]["x"], f[0]["y"]); time.sleep(.6); press("A", .1); time.sleep(1); continue
        y = [i for i in s if i["text"] in ("Yes", "Forget a move", "Forget!")]
        msg = [i["text"].replace("\n", " ") for i in s if i["screen"] == "bottom" and i["x"] < 40 and i["y"] < 40 and len(i["text"]) > 6]
        said += [m for m in msg if m not in said]
        if y: ui.tap(y[0]["x"], y[0]["y"]); time.sleep(.8); continue
        if picked and not msg and G.party()[slot - 1]["moves"] != before[slot - 1]["moves"]: break
        if picked and not msg and time.time() - t0 > 12: break
        press("A", .1) if msg else None; time.sleep(.5)
    close_all(); after = G.party()[slot - 1]
    return dict(outcome="learned" if after["moves"] != before[slot - 1]["moves"] else "not_learned", said=said, moves=[N["moves"][m] for m in after["moves"]])


def give_item(name, slot):
    _, err = _open_item(name); err = err or _action("Give to Pok")
    if err: close_all(); return err
    if not wait(lambda s: any("Which Pok" in t for t in texts(s, "bottom")), 3): close_all(); return dict(outcome="no_target_prompt")
    said = []
    if not _pick_bag_target(slot): close_all(); return dict(outcome="target_not_selected")
    time.sleep(1.0)
    for _ in range(6):
        s = look(); msg = [i["text"].replace("\n", " ") for i in s if i["screen"] == "bottom" and i["x"] < 40 and i["y"] < 40 and len(i["text"]) > 6 and "Which Pok" not in i["text"]]
        yes = ui.find("Yes", s)
        if msg and msg[0] not in said: said.append(msg[0])
        if yes: ui.tap(yes[0]["x"], yes[0]["y"]); time.sleep(.9); continue
        if not msg: break
        press("A", .1); time.sleep(.7)
    close_all(); time.sleep(.3); h = G.party()[slot - 1]["item"]; now = N["items"][h] if h else None
    return dict(outcome="given" if now == name else "not_given", holds=now, said=said)


def _slot_at(n): return (80, 40 + 62 * ((n - 1) // 2)) if n % 2 else (245, 58 + 62 * ((n - 1) // 2))


def take_held(slot):
    """What a team member holds goes back into the bag."""
    p = G.party()
    if not isinstance(slot, int) or not 1 <= slot <= len(p): return dict(outcome="no_such_slot", party=[m["name"] for m in p])
    if not p[slot - 1]["item"]: return dict(outcome="holds_nothing", name=p[slot - 1]["name"])
    held = N["items"][p[slot - 1]["item"]]
    if not open_tile("pokemon", lambda s: ui.find("Held Item", s)): return dict(outcome="party_did_not_open")
    time.sleep(.8); entry = lambda word: lambda s: next(((i["x"], i["y"]) for i in s if i["screen"] == "bottom" and i["x"] > 290 and i["y"] < 222 and i["text"] == word), None)      # the "Held Item" along the foot is another button
    spot = _slot_at(slot)
    for word in ("Held Item", "Take"):               # touch the card, then what its own little menu offers; a touch can be lost
        for _ in range(3):
            ui.tap(*spot); q = wait(entry(word), 1.5)
            if q: break
        else: close_all(); return dict(outcome="menu_did_not_answer", missing=word)
        spot = q
    for _ in range(3):
        ui.tap(*spot); time.sleep(.6)
        if not G.party()[slot - 1]["item"] or not entry("Take")(look()): break
    said = [" ".join(i["text"].replace("\n", " ") for i in look() if i["screen"] == "bottom" and i["x"] < 40 and i["y"] < 60 and len(i["text"]) > 6)]
    press("A", .1); time.sleep(.5); close_all(); time.sleep(.3); left = G.party()[slot - 1]["item"]
    return dict(outcome="taken" if not left else "not_taken", item=held, said=[t for t in said if t])


def swap_party(a, b):
    """The party screen takes a card dragged onto another; the new order is in memory once the screen is closed."""
    p = [m["name"] for m in G.party()]
    if not (1 <= a <= len(p) and 1 <= b <= len(p)) or a == b: return dict(outcome="no_such_slots", party=p)
    if not open_tile("pokemon", lambda s: ui.find("Held Item", s)): return dict(outcome="party_did_not_open")
    time.sleep(1); ui.tap(153, 226); time.sleep(.8); (x, y), (u, v) = _slot_at(a), _slot_at(b)
    inp(touch=(x, y)); time.sleep(.5)
    for k in range(1, 9): inp(touch=(x + (u - x) * k // 8, y + (v - y) * k // 8)); time.sleep(.06)
    time.sleep(.3); inp(); time.sleep(1.2); close_all(); time.sleep(.3); q = [m["name"] for m in G.party()]
    return dict(outcome="swapped" if p != q else "unchanged", party=q)


def ride(name):
    """Mount a Ride Pokemon by part of its name; the same call dismounts."""
    press("Y", .1); r = wait(lambda s: ui.find("Charge", s) or ui.find("Glide", s) or ui.find("Search", s), 3, ui.scan)
    if not r: press("B", .1); return dict(outcome="ride_menu_did_not_open")
    s = ui.scan(); f = [i for i in s if i["screen"] == "bottom" and name.lower() in i["text"].lower() and i["x"] < 200]
    if not f: close_all(); return dict(outcome="no_such_ride", rides=[i["text"] for i in s if i["screen"] == "bottom" and i["x"] == 125])
    ui.tap(f[0]["x"], f[0]["y"]); t0 = time.time()
    while time.time() - t0 < 3:
        time.sleep(.15); s = ui.scan()
        if not s and rotom_face(): return dict(outcome="riding", screen=[], who=f[0]["text"])
        no = [t for t in texts(s, "bottom") if re.search(r"can.t call|no space", t)]
        if no and time.time() - t0 > .7: close_all(); return dict(outcome="cannot_ride_here", why=no[0])      # not at once: until the touch has been taken the line is still about the one chosen before
    if any(i["text"] == f[0]["text"] for i in s): close_all(); return dict(outcome="cannot_ride_here", why="the game does not take the choice: it is greyed out here")      # (12-23, Ula'ula Beach: the list stayed open behind "opened", and the walks after it stood still for two minutes)
    return dict(outcome="opened" if s else "riding", screen=texts(s), who=f[0]["text"])


SAVED_AT = BAG and BAG + (A.SAVED_AT or 0)                       # where we stood when the game last saved


def _saved_here(): a, b = struct.unpack("<3f", rd(SAVED_AT, 12)), G.pos(); return b.any() and max(abs(x - y) for x, y in zip(a, b)) < 2


def save_game():
    """Saved only when the game says so. After Yes the screen is bare for a while: that is the saving itself, not the field."""
    said, yes, t0 = [], 0, time.time()
    if not open_tile("save", lambda s: ui.find("Yes", ui.scan())): close_all(); return dict(outcome="save_screen_did_not_open")
    while time.time() - t0 < 25:
        s = ui.scan(); t = [x for x in texts(s) if len(x) > 8]; said += [x for x in t if x not in said]
        if any(w in x.lower() for x in t for w in ("saved the game", "was saved")): press("A", .1); time.sleep(.8); close_all(); return dict(outcome="saved")
        if yes and not t and any("Now saving" in x for x in said) and in_field() and _saved_here(): return dict(outcome="saved")      # its last line went by unseen
        y = ui.find("Yes", s)
        if y and time.time() - yes > 2: ui.tap(y[0]["x"], y[0]["y"]); yes = time.time()      # also answers "overwrite?"
        time.sleep(.15)
    close_all(); return dict(outcome="not_saved", said=said)


def _fly_icons(im):
    """Centres of the white wing marks on the fly map."""
    import numpy as np
    a = np.asarray(im).astype(int); m = (a.min(2) > 215); m[:24] = False; m[204:] = False; m[:, :28] = False; m[:, 275:] = False; out = []
    ys, xs = np.where(m); left = set(zip(xs.tolist(), ys.tolist()))
    while left:
        st = [left.pop()]; c = []
        while st:
            x, y = st.pop(); c.append((x, y))
            for dx in (-2, -1, 0, 1, 2):
                for dy in (-2, -1, 0, 1, 2):
                    q = (x + dx, y + dy)
                    if q in left: left.remove(q); st.append(q)
        if len(c) >= 6: out.append((sum(p[0] for p in c) / len(c), sum(p[1] for p in c) / len(c), len(c)))
    merged = []                                   # one mark is two wings: never tap the same mark twice, the second tap departs
    for x, y, n in sorted(out, key=lambda t: -t[2]):
        if all((x - a) ** 2 + (y - b) ** 2 > 81 for a, b in merged): merged.append((x, y))
    return merged


def fly(name=None):
    """Fly by place name. Without a name, lists every place the map offers right now."""
    r = ride("Charizard")
    if r["outcome"] not in ("opened", "riding"): return r
    if not wait(lambda s: [i for i in s if i["text"].startswith(("Fly to", "Where would"))], 8, ui.scan): close_all(); return dict(outcome="fly_map_did_not_open", screen=r.get("screen"))
    found, isles = {}, set()
    asked = lambda: next((i["text"][7:].rstrip("?") for i in ui.scan() if i["text"].startswith("Fly to")), None)

    def depart(place):
        old = G.pos(); press("A", .1); t0 = time.time()
        while time.time() - t0 < 30:
            time.sleep(.5)
            if time.time() - t0 > 4 and in_field(): return dict(outcome="arrived", place=place, moved=[old.round().tolist(), G.pos().round().tolist()])
        return dict(outcome="unclear", place=place, screen=texts(ui.scan()))
    for _ in range(5):
        isle = next((i["text"] for i in ui.scan() if i["screen"] == "bottom" and i["y"] < 20), None)
        if isle in isles: break
        isles.add(isle); here = found.setdefault(isle, []); marks = _fly_icons(picture()); last = asked()
        if last: here.append(last)
        if name and last and name.lower() == last.lower(): return depart(last)
        for x, y in marks:
            c = arrow()
            if c and abs(c[0] - 5 - x) < 9 and abs(c[1] + 5 - y) < 9: continue      # already under the cursor
            ui.tap(x, y); time.sleep(.25); place = asked()
            if not place or place in here: continue
            here.append(place)
            if name and name.lower() in place.lower(): return depart(place)
        ui.tap(306, 119); time.sleep(1.0)
    close_all(); return dict(outcome="no_such_place" if name else "listed", places=found)
