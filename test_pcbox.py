"""Moving between the team and the boxes, against a made-up PC whose number in memory stands still while it is open."""
import os; os.environ["GEN7_TITLE"] = "0x00040000001B5000"
import boot
boot.procs = lambda: None
import pcbox as P, menu, ui, game as G
clock = [0.0]; fake = type("T", (), dict(time=staticmethod(lambda: clock[0]), sleep=staticmethod(lambda x: clock.__setitem__(0, clock[0] + x)))); P.time = P._real = menu.time = fake
def pc(full, store=(), take=(), lag=0, shown=1):
    team = [dict(key=k, name=n) for k, n in enumerate(("Aria", "Volta", "Prism", "Shade", "Truffle", "Serenade"))]; box = {(1, c): dict(key=100 + c, name=f"B{c}") for c in range(full)}; box[(3, 4)] = dict(key=900, name="Celesta")
    st = dict(shown=shown, next=None, held=None, menu=None, taps=0)
    def title():
        if st["next"] and clock[0] >= st["next"][1]: st["shown"], st["next"] = st["next"][0], None
        return st["shown"]
    def scan(*a, **k):
        clock[0] += .02; return [dict(text=f"Box {title()}", x=104, y=43, screen="bottom")] + ([dict(text="Move", x=50, y=100, screen="bottom")] if st["menu"] else [])
    def tap(x, y):
        st["taps"] += 1; title()
        if (x, y) in ((193, 43), (15, 43)):
            if not st["next"]: st["next"] = ((st["shown"] - 1 + (1 if x == 193 else -1)) % P.BOXES + 1, clock[0] + lag)
        elif st["menu"] and (x, y) == (50, 100): st["held"], st["menu"] = st["menu"], None
        elif st["held"]:
            to = ("team", P.TEAM.index((x, y))) if (x, y) in P.TEAM else ("box", next(c for c in range(P.PER) if P.cell(c) == (x, y))); m, frm = st["held"]
            if to[0] == "box" and (st["shown"], to[1]) not in box: box[(st["shown"], to[1])] = m; team.remove(m) if frm == "team" else box.pop(frm)
            elif to[0] == "team" and frm != "team": team.append(m); box.pop(frm)
            st["held"] = None
        elif (x, y) in P.TEAM: st["menu"] = (team[P.TEAM.index((x, y))], "team")
        else:
            k = (st["shown"], next(c for c in range(P.PER) if P.cell(c) == (x, y))); st["menu"] = (box[k], k) if k in box else None
    ui.scan, ui.tap = scan, tap; menu.ui.scan = scan; P.press = lambda b, h=0: st.update(menu=None, held=None); P.open_pc = lambda g: None; P.close_pc = lambda: True; P.rd = lambda a, n: bytes([shown - 1]); G.party = lambda: list(team)
    P.boxed = lambda: [dict(m, box=b, cell=c) for (b, c), m in sorted(box.items())]; r = P.arrange(None, store, take); return [d["outcome"] for d in r["moved"]], r["team"], st
for lag in (0, .4, 1.2):
    o, t, st = pc(30, ["Prism"], ["Celesta"], lag); assert o == ["stored", "taken"] and t[-1] == "Celesta" and "Prism" not in t, (lag, o, t, st)      # the first box is full
    o, t, st = pc(5, ["Prism"], ["Celesta"], lag, shown=31); assert o == ["stored", "taken"], (lag, o, st)      # the shorter way round, over the end
o, t, st = pc(5, [], ["Celesta"]); assert o == ["team_is_full"], o
print("boxes ok")
