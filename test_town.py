"""Buying, against a made-up counter where a press can count twice."""
import os; os.environ["GEN7_TITLE"] = "0x00040000001B5000"
import boot
boot.procs = lambda: None                    # no emulator here
import town, menu, game as G, ui
clock = [0.0]; town.time = type("T", (), dict(time=staticmethod(lambda: clock[0]), sleep=staticmethod(lambda x: clock.__setitem__(0, clock[0] + x))))
T = lambda t, x, y: dict(text=t, x=x, y=y, screen="top", w=90, h=16)
def visit(goods, buy, twice=(), machine=False, owned=()):
    """goods: [(name, price)]. twice: which arrow presses, counted from 1, move two rows."""
    st = dict(page="list", at=0, n=0, money=90000, got=[], q=1, yes=[])
    def win():
        clock[0] += .02; p = st["page"]; rows = [T(n, 148, 39 + 20 * i) for i, (n, _) in enumerate(goods)] + [T(f"${c:,}" if n not in owned else "——", 388, 39 + 20 * i) for i, (n, c) in enumerate(goods)]; name = goods[st["at"]][0]
        if p == "list": return rows + [T("What it does.", 10, 210), T(f"${st['money']:,}", 20, 180)]
        said = {"ask": f"No. 051, {name}? That will be $10,000. OK?" if machine else f"{name}, and you want {st['q']}. Is that OK?", "many": f"Oooh, the {name}, is it? And how many would you like?", "no": "You already have that one!", "done": "Here you are! Thank you!"}[p]
        return rows + [T(said, 55, 198), T(f"${st['money']:,}", 20, 180)] + ([T(str(st["q"]), 264, 150)] if p == "many" else [])
    def press(b, h=0):
        p, (name, cost) = st["page"], goods[st["at"]]
        if p == "list":
            if b in ("DOWN", "UP"): st["n"] += 1; st["at"] = max(0, min(len(goods) - 1, st["at"] + (1 if b == "DOWN" else -1) * (2 if st["n"] in twice else 1)))
            elif b == "A": st["page"] = "no" if name in owned else "ask" if machine else "many"; st["q"] = 1
        elif p == "many": st.update(q=st["q"] + (b == "UP") - (b == "DOWN"), page="ask" if b == "A" else "list" if b == "B" else p)
        elif p == "ask":
            if b == "A": st["yes"].append(name); st["got"].append((name, st["q"])); st["money"] -= cost * st["q"]; st["page"] = "done"
            elif b == "B": st["page"] = "list"
        elif b in "AB": st["page"] = "list"
    town.WIN = win; town.press = press; town._open = lambda *a: None; town._leave = lambda: True; town.G.Game = lambda: None; town.money = lambda: st["money"]; ui.scan = lambda *a, **k: win()
    return town.shop(8, buy=buy)["bought"], st
TM = [("Venoshock", 10000), ("Aerial Ace", 10000), ("Low Sweep", 10000), ("Steel Wing", 10000), ("Bulldoze", 10000)]; INC = [("Sea Incense", 2000), ("Lax Incense", 5000), ("Rose Incense", 2000)]
for twice in ((), (1,), (2,), (1, 2), (2, 3)):
    r, st = visit(TM, [("Low Sweep", 1)], twice, machine=True); assert st["got"] == [("Low Sweep", 1)] and r[0]["outcome"] == "bought", (twice, r, st)
    r, st = visit(INC, [("Lax Incense", 2), ("Rose Incense", 1)], twice); assert st["got"] == [("Lax Incense", 2), ("Rose Incense", 1)], (twice, r, st)
r, st = visit(TM, [("Low Sweep", 1)], range(1, 99), machine=True); assert all(g == ("Low Sweep", 1) for g in st["got"]), (r, st)      # a counter that never listens: at worst nothing is bought
r, st = visit(TM, [("Steel Wing", 1)], (), machine=True, owned=("Steel Wing",)); assert r[0]["outcome"] == "refused" and not st["got"], (r, st)
r, st = visit(TM, [("Venoshock", 2)], (), machine=True); assert r[0]["outcome"] == "limit" and not st["got"], (r, st)
print("shop ok")
