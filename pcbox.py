"""The PC beside the nurse: what is in the boxes (read from memory) and moving Pokemon between them and the team (one visit)."""
import re, struct
from boot import time, inp, press, rd, _real
import game as G, menu, ui
from addr import A

BOX, CURRENT, PER, BOXES = A.BOX, A.CURRENT_BOX, 30, 32
SPOT = (2262.0, 2212.0)                             # floor in front of the PC; every Center has the same room
TEAM = [(239, 77), (289, 92), (239, 122), (289, 137), (239, 166), (289, 181)]
cell = lambda k: (24 + 33 * (k % 6), 76 + 30 * (k // 6))


def boxed():
    """Everybody in the boxes."""
    out, d = [], rd(BOX, 232 * PER * BOXES)
    for i in range(PER * BOXES):
        r = d[232 * i:232 * i + 232]; ek = struct.unpack_from("<I", r)[0]
        if not ek: continue
        m = G.pk7(r)
        if m: out.append(dict(m, box=i // PER + 1, cell=i % PER))
    return out


def _title(s=None): return next((i["text"] for i in (ui.scan() if s is None else s) if i["screen"] == "bottom" and i["y"] == 43 and i["x"] == 104), None)


def open_pc(g):
    if _title(): return None
    nurse = [f for _, f in G.actors() if abs(f[0] - 2100) < 40 and abs(f[2] - 2100) < 40]
    if not nurse: return dict(outcome="no_pc_here")
    for x, z in (SPOT, (2248, 2220), (2275, 2206)):
        g.go(x, z); inp(cp=(0, 0x9A)); _real.sleep(.035); inp(); time.sleep(.4); G.afoot() and press("A", .1)
        t0 = time.time()
        while time.time() - t0 < 4:
            if _title(): time.sleep(.8); return None
            if G.windows(): g.advance(8); break      # that was a person, not the PC
            time.sleep(.2)
    return dict(outcome="pc_not_reached")


def _flip(box):
    """Turn to a box by its arrows, the shorter way round. The page's own title tells which one is shown: the number in memory follows only when the PC is closed (12-24: with the first box full
    nobody could be stored any more)."""
    shown = lambda: next((int(m[1]) for m in [re.fullmatch(r"Box (\d+)", _title() or "")] if m), None); now = shown() or rd(CURRENT, 1)[0] + 1
    for _ in range(BOXES + 4):
        if now == box: return True
        ui.tap(*((193, 43) if (box - now) % BOXES <= BOXES // 2 else (15, 43))); t0 = _real.time()
        while _real.time() - t0 < 1.5:
            _real.sleep(.08); n = shown()
            if n and n != now: now = n; time.sleep(.3); break
    return False


def _lift(at):
    """Touch a Pokemon and choose Move."""
    ui.tap(*at); f = menu.wait(lambda s: ui.find("Move", s), 3, ui.scan)
    if not f: return False
    ui.tap(f[0]["x"], f[0]["y"]); time.sleep(.9); return True


def _said(): return [i["text"].replace("\n", " ") for i in ui.scan() if i["screen"] == "bottom" and i["y"] > 200 and len(i["text"]) > 6]


def close_pc():
    for _ in range(12):
        s = ui.scan(); y = [i for i in s if i["text"] == "Yes"]
        if not s and G.pos().any() and menu.in_field(): return True
        if y: ui.tap(y[0]["x"], y[0]["y"])           # "finish using the PC?"
        else: press("B", .1)
        time.sleep(.8)
    return menu.in_field()


def arrange(g, store=(), take=()):
    """store: names or slots of team members; take: names of boxed ones. Stores first, so that there is room."""
    err = open_pc(g)
    if err: return err
    team = G.party(); done = []; names = [m["name"] for m in team]; left = list(range(len(team)))
    for w in store:
        i = w - 1 if isinstance(w, int) else names.index(w) if w in names else -1
        if i not in left: done.append(dict(name=w, outcome="not_in_team")); continue
        if len(left) == 1: done.append(dict(name=names[i], outcome="last_one_stays")); continue
        full = {(m["box"], m["cell"]) for m in boxed()}; free = next(((b, c) for b in range(1, BOXES + 1) for c in range(PER) if (b, c) not in full), None)
        if not free or not _flip(free[0]) or not _lift(TEAM[left.index(i)]): press("B", .1); done.append(dict(name=names[i], outcome="not_moved", said=_said())); continue
        ui.tap(*cell(free[1])); time.sleep(1.2); ok = any(m["key"] == team[i]["key"] for m in boxed()); done.append(dict(name=names[i], outcome="stored" if ok else "not_moved", **({} if ok else dict(said=_said()))))
        if ok: left.remove(i)
        else: press("B", .1); time.sleep(.5)
    n = len(left)
    for w in take:
        m = next((m for m in boxed() if m["name"] == w), None)
        if not m: done.append(dict(name=w, outcome="not_in_a_box")); continue
        if n >= 6: done.append(dict(name=w, outcome="team_is_full")); continue
        if not _flip(m["box"]) or not _lift(cell(m["cell"])): press("B", .1); done.append(dict(name=w, outcome="not_moved", said=_said())); continue
        ui.tap(*TEAM[n]); time.sleep(1.2); ok = all(x["key"] != m["key"] for x in boxed()); done.append(dict(name=w, outcome="taken" if ok else "not_moved", **({} if ok else dict(said=_said())))); n += ok
        if not ok: press("B", .1); time.sleep(.5)
    out = close_pc(); time.sleep(.5)
    return dict(outcome="done" if out else "pc_still_open", moved=done, team=[m["name"] for m in G.party()], boxed=len(boxed()))
