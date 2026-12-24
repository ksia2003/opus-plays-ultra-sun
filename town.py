"""Pokemon Center and shop as single commands. Stand inside the building."""
import re, struct
from boot import time
import game as G, menu, pcbox, ui
from addr import A
from boot import press, rd

NURSE = (2100.0, 2100.0)
MONEY = A.MONEY
WIN = ui.Near(((0x31A00000, 0x33000000),))      # shop and message windows; above the Rotom Dex


def money(): return struct.unpack("<I", rd(MONEY, 4))[0]


def heal(g=None):
    """Talk to the nurse behind the counter and rest the party."""
    g = g or G.Game(); hurt = [m["name"] for m in G.party() if m["hp"] < m["max_hp"]]
    n = [i for i, f in G.actors() if abs(f[0] - NURSE[0]) < 40 and abs(f[2] - NURSE[1]) < 40]
    if not n: return dict(outcome="no_nurse_here")
    for k in range(2):                                  # from straight in front: coming from the right, the nearest floor is the PC's
        r = g.go(2100, 2260); log = []
        if r["outcome"] == "message_opened" and not pcbox._title(): r = dict(outcome="talking")      # she is asking already (12-24, twice: "nurse_not_reached" with her question on the screen)
        elif r["outcome"] not in ("message_opened", "scene_started", "new_area"): r = g.talk(n[0])
        if r["outcome"] == "talking" or not pcbox._title(): break
        pcbox.close_pc()
    if r["outcome"] != "talking": return dict(outcome="nurse_not_reached", walked=r.get("walked", r["outcome"]))
    for _ in range(4):
        r = g.advance(40); log += r["log"]
        if r["outcome"] == "choice" and any("rest your" in t for t in r["question"]): g.choose(0); time.sleep(.4); continue
        break
    p = G.party()
    return dict(outcome="healed" if all(m["hp"] == m["max_hp"] for m in p) else "not_healed", was_hurt=hurt, party=[(m["name"], m["hp"], m["max_hp"]) for m in p], ended=r["outcome"], said=log)


def _rows(s=None):
    s = WIN() if s is None else s
    price = {i["y"]: i["text"] for i in s if i["screen"] == "top" and i["x"] > 380 and i["y"] > 30 and i["text"][0] in "$—"}
    return [(i["text"], int(price[i["y"]][1:].replace(",", "")) if price[i["y"]][0] == "$" else "already have") for i in sorted(s, key=lambda i: i["y"]) if i["screen"] == "top" and i["x"] == 148 and i["y"] in price and i["text"] != "Quit"]


def _purse():
    """Money as the shop shows it; the saved figure only catches up after leaving."""
    t = [i["text"] for i in WIN() if i["screen"] == "top" and i["x"] < 40 and i["text"].startswith("$")]
    return int(t[0][1:].replace(",", "")) if t else money()


def _said(s): return " ".join(i["text"] for i in sorted(s, key=lambda i: i["y"]) if i["screen"] == "top" and i["x"] == 55)


def ready_now(s): return any(i["screen"] == "top" and i["x"] < 20 and i["y"] > 200 for i in s)


def _until(f, tmax=4):
    t0 = time.time()
    while time.time() - t0 < tmax:
        s = WIN(); r = f(s)
        if r: return r
        time.sleep(.1)


def _line(tmax=6):
    """The clerk's line once it has finished typing out."""
    t0, last, same = time.time(), None, 0
    while time.time() - t0 < tmax:
        s = WIN(); t = _said(s); same = same + 1 if t == last else 0
        if t and not ready_now(s) and t[-1] in ".?!" and same >= (4 if t[-1] == "?" and not _asks(t) and "how many" not in t.lower() else 1): return t      # "No. 047, Low Sweep?" has a second half
        last = t; time.sleep(.25)
    return last


COUNTER, CLERK = (2735.0, 1985.0), (2747.0, 1850.0)      # the Center's shop: Ultra Sun does not list its clerk among the people


def _at_counter(g):
    """Talk over the counter of a Pokemon Center's shop."""
    if not any(abs(f[0] - NURSE[0]) < 40 and abs(f[2] - NURSE[1]) < 40 for _, f in G.actors()): return dict(outcome="no_shop_here", walked=None)
    r = g.go(*COUNTER)
    if r["outcome"] in ("message_opened", "scene_started", "new_area"): return dict(outcome=r["outcome"], walked=r["outcome"])
    for _ in range(3):
        p = G.pos(); w = g.follow([p, (CLERK[0], p[1], CLERK[1])], .8)
        if w in G.EVENT: return dict(outcome=w, walked=w)
        if not G.afoot(): return dict(outcome="scene_started")
        press("A", .1); t0 = time.time()
        while time.time() - t0 < 2:
            if G.windows(): return dict(outcome="talking")
            time.sleep(.15)
    return dict(outcome="no_reply", walked=r["outcome"])


def _open(clerk, option, g):
    r = g.talk(clerk) if clerk is not None else _at_counter(g)
    if r["outcome"] not in ("talking", "message_opened"): return dict(outcome="clerk_not_reached", walked=r.get("walked") or r["outcome"])      # message_opened: spoken to already, and the question may be waiting (12-24)
    for _ in range(3):
        r = g.advance(40)
        if r["outcome"] == "choice" and option in r["options"]: g.choose(r["options"].index(option)); return None
        if r["outcome"] == "choice": return dict(outcome="other_question", question=r["question"], options=r["options"])
    return dict(outcome="not_a_shop", said=r["log"])


def _leave():
    for _ in range(12):
        if menu.in_field(): return True
        press("B", .08); time.sleep(.5)
    return False


def _quantity():
    q = [i["text"] for i in WIN() if i["screen"] == "top" and i["x"] == 264 and i["text"].isdigit()]
    return int(q[0]) if q else None


def _set_quantity(n):
    """Up and down move by one, right and left by ten; the number on screen decides when to stop."""
    for _ in range(40):
        q = _quantity()
        if q is None or q == n: return q
        gap = n - q; key = ("RIGHT" if gap > 0 else "LEFT") if abs(gap) >= 10 else ("UP" if gap > 0 else "DOWN")
        for _ in range(abs(gap) // 10 if abs(gap) >= 10 else abs(gap)): press(key, .06); time.sleep(.1)
        time.sleep(.2)
        if _quantity() == q: return q                       # the shop will not go further (money or 999 limit)
    return _quantity()


def _asks(t):
    """Yes or No is open: "... Is that OK?" or, for a machine, "... That will be $10,000. OK?"."""
    return bool(re.search(r"OK\?\s*$", t or ""))


def shop(clerk=None, buy=None):
    """Without buy: the full price list. buy = [("Potion", 5), ...] purchases them in one visit. The clerk of a Pokemon Center needs no id."""
    if isinstance(clerk, (list, tuple)): clerk, buy = None, clerk
    g = G.Game(); err = _open(clerk, "Buy", g)
    if err: return err
    if not _until(_rows): s = [i["text"] for i in ui.scan()]; _leave(); return dict(outcome="list_did_not_open", screen=s)
    time.sleep(.4); order = [r for r in _rows()]; names = lambda: [n for n, _ in order]
    if len(order) >= 7:                                     # read on below the fold, then come back up
        for k in range(60):
            press("DOWN", .05); time.sleep(.09)
            if k % 3 == 2:
                new = [r for r in _rows() if r[0] not in names()]
                if not new and k > len(order): break
                order += new
        for _ in range(k + 1): press("UP", .05); time.sleep(.07)
        time.sleep(.3)
    if not buy: _leave(); return dict(outcome="listed", money=money(), goods=order)
    _leave_and = lambda **k: (_leave(), dict(k, money=money()))[1]
    ready = lambda: _until(lambda s: any(i["screen"] == "top" and i["x"] < 20 and i["y"] > 200 for i in s), 3)      # the description line shows only while the list is live
    at, done = 0, []
    for name, n in buy:
        if name not in names(): done.append(dict(item=name, outcome="not_sold_here")); continue
        k = names().index(name); mine = name[:max(4, len(name) - 1)]
        for _ in range(4):                               # nothing is bought before the clerk has said its name: a press can count twice at this speed (12-23: Steel Wing for Low Sweep)
            for _ in range(4):
                if ready(): break
                press("B", .08)
            for _ in range(abs(k - at)): press("DOWN" if k > at else "UP", .06); time.sleep(.11)
            time.sleep(.2); before = _purse(); press("A", .1); said = _line() or ""; at = k
            if mine in said or not said or not (_asks(said) or "how many" in said.lower()): break
            at = max((i for i, m in enumerate(names()) if m in said), key=lambda i: len(names()[i]), default=k); press("B", .1); time.sleep(.6)      # the arrow stands on another one
        direct = bool(_asks(said))                       # no question how many: a machine, or room for exactly one
        if mine not in said and (direct or "how many" in said.lower()): done.append(dict(item=name, outcome="wrong_row", said=said)); continue
        if direct and n > 1: press("B", .1); time.sleep(.6); done.append(dict(item=name, outcome="limit", most=1)); continue
        if not direct and "how many" not in said.lower(): press("B", .1); time.sleep(.5); done.append(dict(item=name, outcome="refused", said=said)); continue
        have = 1 if direct else _set_quantity(n)
        if have != n: press("B", .1); time.sleep(.6); done.append(dict(item=name, outcome="limit", most=have)); continue
        if direct: ok = said
        else: press("A", .1); ok = _until(lambda s: _said(s) if _asks(_said(s)) else None)
        time.sleep(.3); press("A", .1); time.sleep(.5); extra = []
        for _ in range(10):
            s = WIN(); t = _said(s)
            if ready_now(s): break
            if t and t != ok and t not in extra: extra.append(t)
            press("A", .08); time.sleep(.45)
        done.append(dict(item=name, count=n, paid=before - _purse(), outcome="bought" if _purse() < before else "unclear", said=extra))
    return _leave_and(outcome="done", bought=done)
