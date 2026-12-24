"""The battle reader against made-up screens: the pages no run has met yet, with the words the game's own text files use."""
import boot
boot.procs = lambda: None                    # no emulator here
import fight, game as G, ui
clock = [0.0]                                # made-up time: long waits pass at once, and the same way every run
boot.perf = lambda: None; fight.time = type("T", (), dict(time=staticmethod(lambda: clock[0]), sleep=staticmethod(lambda x: clock.__setitem__(0, clock[0] + x))))
P = lambda t, x, y, screen="top", w=90: dict(text=t, x=x, y=y, screen=screen, w=w, h=20, name="", root=0, addr=0)
low = lambda t, x=160, y=100, w=120: P(t, x, y, "bottom", w)
party = [dict(key=1, name="Aria", species=728, hp=35, max_hp=35, level=11, moves=[55], pp=[25]), dict(key=2, name="Volta", species=736, hp=27, max_hp=27, level=8, moves=[11], pp=[30])]
rec = {0: dict(name="Popplio", species=728, hp=35, max_hp=35), 1: dict(name="Grubbin", species=736, hp=27, max_hp=27), 12: dict(name="Gumshoos", species=735, hp=40, max_hp=40), 18: dict(name="Yungoos", species=734, hp=20, max_hp=20)}
RECORDS = fight._records; fight._records = lambda: rec; G.party = lambda: party; G.windows = lambda *a, **k: []; fight._command_up = lambda l: False; fight._back = lambda: False
SCREEN, PRESSED, TAPPED = [[]], [], []
ui.scan = lambda *a, **k: (clock.__setitem__(0, clock[0] + .03), SCREEN[0])[1]
fight.press = lambda b, h=0: PRESSED.append(b)
ui.tap = lambda x, y: TAPPED.append((x, y))
plates = [P("Gumshoos", 330, 20), P("Yungoos", 120, 40), P("Aria", 60, 170)]
said = lambda t: P(t, 10, 210, w=380)

SCREEN[0] = plates + [low("Yungoos", 80, 60), low("Gumshoos", 240, 60), low("Aria", 80, 150), low("Volta", 240, 150)]      # a page of targets
b = fight.state(); assert b["menu"] == "target", b; assert [f["name"] for f in b["foes"]] == ["Yungoos", "Gumshoos"], b["foes"]; assert [m["name"] for m in b["mine"]] == ["Aria"]
r = fight._resolve("Water Gun", 20); assert r["outcome"] == "choose_target" and r["targets"] == ["Yungoos", "Gumshoos", "Aria", "Volta"], r
fight._resolve("Water Gun", 3.0, target=2); assert TAPPED[0] == (240, 60), TAPPED; TAPPED.clear()
fight._resolve("Water Gun", 3.0, target="Yungoos"); assert TAPPED[0] == (80, 60), TAPPED; TAPPED.clear()
fight._resolve("Icy Wind", 3.0); assert TAPPED and TAPPED[0] == (80, 60), TAPPED; TAPPED.clear()      # strikes both: nothing to ask
r = fight._resolve("Sparkling Aria", 6.0); assert r["outcome"] == "choose_target" and not TAPPED, r      # strikes our own partner too: the player confirms
full = SCREEN[0]; SCREEN[0] = [P("Gumshoos", 330, 20), P("Aria", 60, 170), low("Gumshoos", 240, 60), low("Aria", 80, 150)]; gone = rec.pop(18); fight._resolve("Water Gun", 3.0); assert TAPPED[0] == (240, 60), TAPPED      # one foe left: no question about it
TAPPED.clear(); rec[18] = gone; SCREEN[0] = full
assert "B" not in PRESSED; fight._to_command(.1); assert "B" in PRESSED; PRESSED.clear()                                    # a second move() finds its way out of the page

rec[0]["hp"] = 0                                                                                                        # the first death, in a wild battle
SCREEN[0] = plates[:1] + [said("Aria fainted!"), low("Use Next Pokémon"), low("Run", y=160)]
r = fight._resolve("Water Gun", 20); assert r["outcome"] == "question" and "Use Next Pokémon" in r["text"] and not PRESSED, (r, PRESSED); assert "1" in fight.FELL and "2" not in fight.FELL
SCREEN[0] = plates[:1] + [low("Which Pokémon will you battle with?", 20, 10), low("Aria", 80, 60), low("Volta", 240, 60)]
r = fight._resolve(None, 20); assert r["outcome"] == "choose_next_pokemon" and r["party"][0]["hp"] == 0, r
rec[0]["hp"] = 35

rec[0].update(hp=21, max_hp=42); SCREEN[0] = plates                                                                     # a level gained in the middle of a battle: the blows after it still show
assert [(m["name"], m["hp"], m["max_hp"]) for m in fight.party_hp()] == [("Aria", 21, 42), ("Volta", 27, 27)] and fight.state()["mine"][0]["hp"] == 21, fight.party_hp()
rec[0]["hp"] = 0; fight.FELL.clear(); [fight._watch_fallen(z) for z in [{}] for _ in range(3)]; assert list(fight.FELL) == ["1"]      # and so does a death
rec[0].update(hp=35, max_hp=35); fight.FELL.clear()

for t in (["Add to your party", "Send to a Box"], ["Switch Pokémon", "Keep Battling"], ["Yes", "No"]):
    SCREEN[0] = [low(x, y=80 + 50 * k) for k, x in enumerate(t)]; r = fight._resolve("throw Poké Ball", 20); assert r["outcome"] == "question" and r["text"] == t and not PRESSED, (r, PRESSED)
REFUSAL = [low("No! You can’t catch any Pokémon until you\nfinish the trial!", 20, 20)]
SCREEN[0] = REFUSAL; r = fight._resolve("throw Poké Ball", 20); assert r["outcome"] == "question" and "trial" in r["said"][0], r      # the page will not go: say so
def press(b, h=0): PRESSED.append(b); SCREEN[0] = plates
fight.press = press; fight._command_up = lambda l: SCREEN[0] is plates; SCREEN[0] = REFUSAL
r = fight._resolve("throw Poké Ball", 20); assert r["outcome"] == "not_allowed" and "trial" in r["said"][0], r

fight._command_up = lambda l: False; rec[12]["name"] = rec[18]["name"] = "Popplio"; party[1]["name"] = "Popplio"        # twins, one of ours not even named
SCREEN[0] = [P("Popplio", 330, 20), P("Popplio", 120, 40), low("Popplio", 80, 60), low("Popplio", 240, 60), low("Aria", 80, 150), low("Popplio", 240, 150)]
b = fight.state(); assert b["menu"] == "target" and len(b["foes"]) == 2, b; q = fight._targets(SCREEN[0], b); assert [(i["x"], i["y"]) for i in q] == [(80, 60), (240, 60), (80, 150), (240, 150)], q
rec[6] = dict(rec[12]); party[1]["name"] = "Volta"; SCREEN[0] = [low("Popplio", 240, 60), low("Popplio", 80, 150), low("Aria", 240, 150)]      # a partner's twin of the foe, name plates gone
b = fight.state(); q = fight._targets(SCREEN[0], b); assert b["menu"] == "target" and (q[0]["x"], q[0]["y"]) == (240, 60), q

# an Illusion: the plate shows Zephyr's name, but it is Shade who stands there and is hurt
import struct
from PIL import Image, ImageDraw
def over(*full):                                                                                                        # the two bars over the foes' heads, as seen in the recording of 12-23
    im = Image.new("RGB", (960, 576), (30, 90, 60)); d = ImageDraw.Draw(im)
    for x, f in zip((367, 687), full): d.rectangle((x, 48, x + 206, 62), fill=(66, 66, 66)); f and d.rectangle((x, 48, x + 206 * f, 62), fill=(250, 2, 70) if f < .2 else (120, 251, 40))
    return im
twin = lambda *hp: [dict(name="Dewpider", hp=h, max_hp=50, out=True) for h in hp]; share = lambda bars, *hp: [f["hp_ratio"] for f in (setattr(boot, "screens", lambda: (over(*bars), None)), fight._theirs(["Dewpider"] * 2, twin(*hp)))[1]]
assert share((.12, 1), 50, 6) == share((.12, 1), 6, 50) == [6 / 48, 1.0] and share((1, .12), 6, 50) == [1.0, 6 / 48], share((.12, 1), 50, 6)      # whichever stands first in the table
assert share((.8, 1), 6, 50) == ["unknown"] * 2 and share((1, 1), 50, 50) == [1.0, 1.0]      # the bar still running down: not said; equal ones need no look
party[:] = [dict(key=1, name="Aria", species=728, hp=44, max_hp=44, level=15, moves=[55], pp=[25]), dict(key=2, name="Shade", species=570, hp=37, max_hp=37, level=13, moves=[228], pp=[20]), dict(key=3, name="Zephyr", species=425, hp=43, max_hp=43, level=11, moves=[16], pp=[35])]
raw = bytearray(fight.STEP * 24 + 0x20)
def record(i, like, sp, mx, cu, lv, flags): struct.pack_into("<IIIHHH", raw, fight.STEP * i, 0x3002F000 + i * 0x1E4, like and 0x3002F000 + (like - 1) * 0x1E4, 1000, sp, mx, cu); raw[fight.STEP * i + 0x18] = lv; raw[fight.STEP * i + 0x1C] = flags
record(0, 0, 728, 44, 44, 15, 0x40); record(1, 3, 570, 40, 11, 14, 0x80); record(2, 0, 425, 43, 43, 11, 0); record(12, 0, 425, 32, 32, 8, 0x80)
fight.rd = lambda a, n: bytes(raw[a - fight.SIDES:a - fight.SIDES + n]); fight._records = RECORDS
assert [(m["name"], m["level"], m["hp"], m["max_hp"]) for m in fight.party_hp()] == [("Aria", 15, 44, 44), ("Shade", 14, 11, 40), ("Zephyr", 11, 43, 43)], fight.party_hp()
raw[fight.STEP * 12 + 0x1EA:fight.STEP * 12 + 0x1F1] = bytes([5, 6, 8, 6, 6, 6, 6]); raw[0x1EA:0x1F1] = bytes([6] * 7); raw[0x1C] |= 0x80; q = fight._records()      # stat changes, each side by its plates (12-24, a Blacephalon's aura)
assert fight._staged([dict(name="Zephyr", hp_ratio=1.0)], [x for i, x in q.items() if i >= 12])[0].get("stat_stages") is None and fight._staged([dict(name=q[12]["name"])], [q[12]]) == [dict(name=q[12]["name"], stat_stages={"Attack": -1, "Sp. Atk": 2})]
assert fight._staged([dict(name="Aria")], fight._called(q, False)) == [dict(name="Aria")] and fight._staged([dict(name="Noone")], [q[12]]) == [dict(name="Noone")] and fight._stages(bytes([6, 6, 6, 5, 6, 6, 6])) == {"Sp. Def": -1} and fight._stages(bytes([99] * 7)) == {}
raw[0x1EA:0x1F1] = bytes([6, 6, 6, 6, 8, 6, 6]); assert fight._staged([dict(name="Aria")], fight._called(fight._records(), False)) == [dict(name="Aria", stat_stages={"Speed": 2})]; raw[0x1C] = 0x40
_party = fight.G.party; fight.G.party = lambda: [dict(m, moves=[242, 371], pp=[8, 10]) for m in _party()]; struct.pack_into("<HBB2xHBB", raw, 0x1FC, 242, 5, 15, 242, 5, 15); struct.pack_into("<HBB", raw, 0x20A, 371, 0, 10)
assert fight.party_hp()[0]["pp"] == [5, 0] and fight.party_hp()[2]["pp"] == [8, 10], fight.party_hp(); fight.G.party = _party      # what is left of a move, as the battle has it
assert fight._ours(["Zephyr"]) == [dict(name="Shade", looks_like="Zephyr", hp=11, max_hp=40)] and fight._ours(["Aria"])[0]["hp"] == 44
raw[2 * fight.STEP + 0x1C] = 0x80; assert sorted((m["name"], m["hp"]) for m in fight._ours(["Zephyr", "Zephyr"])) == [("Shade", 11), ("Zephyr", 43)]      # both out at once
raw[fight.STEP + 0x1C] = 0x40; assert fight._ours(["Zephyr"]) == [dict(name="Zephyr", hp=43, max_hp=43)]      # now it is Zephyr itself

# lines shorter than one full look are heard all the same, each once and whole
AT = 0x30377030; box = [0, ""]; lines = ["Aria used Water Gun!", "It’s super effective!", "The opposing Zubat used Absorb!", "Aria used Water Gun!"]
def memory(a, n):
    if a != AT: return bytes(n)
    k = int((clock[0] - box[0]) / .12); t = lines[k] if k < len(lines) else ""; t = t[:max(1, int((clock[0] - box[0]) % .12 / .02 * 8))]
    return (struct.pack("<I", AT + 0x140) + bytes(0x13C) + t.encode("utf-16le") + bytes(n))[:n]
fight.rd = memory; fight.Ear.boxes = {AT: "an old line"}; ear = fight.Ear(); box[0] = clock[0] - .1; got = []
for _ in range(60): clock[0] += .01; ear.listen()
got = ear.take(); assert got == lines, got
new = P("A wild Abra appeared!", 10, 228, w=345); new["addr"] = 0x3037ada8; old = P("Aria used Water Gun!", 10, 208, w=370); old["addr"] = AT
assert ear.learn([new, old]) == ["A wild Abra appeared!"] and ear.learn([new, old]) == []                               # only the new box speaks through the slow look
log = []; [fight._note(log, m) for m in ("Aria used", "Aria used Water Gun!", "What will Aria do?", "It’s super effective!")]; assert log == ["Aria used Water Gun!", "It’s super effective!"]
fight.rd = lambda a, n: bytes(n); ear.listen(); assert not fight.Ear.boxes                                               # a box that is gone is forgotten

# items from the battle bag: one that asks for whom, one that does not, one in a pocket moved aside by the Rotom Powers, one that is refused
fight.rd = lambda a, n: bytes(n); fight.Ear.boxes = {}; B = dict(); row = lambda t, y: P(t, 235, y, "bottom", 140)
POCKETS = {170: ["Potion"], 253: ["Poké Ball"], 295: ["X Attack"], 128: ["Roto Boost"]}
def page(*a):
    clock[0] += .03
    if B["at"] == "bag": return [row(t, 40 + 28 * k) for k, t in enumerate(POCKETS.get(B["tab"], []))]
    if B["at"] == "info": return [low("Use", 160, 215)]
    if B["at"] == "who": return [low("Which Pokémon do you\nwant to use this item on?", 200, 4), P("Shade", 40, 12, "bottom")]
    if B["at"] == "no": return [low("It’s no good! It’s impossible to aim\nunless there is only one Pokémon!", 20, 20)]
    return plates
def touch(x, y):
    B["taps"].append((x, y))
    if y == fight.A.TAB_Y: B["tab"] = x
    elif B["at"] == "command": B["at"] = "bag"
    elif B["at"] == "bag": B["at"] = "info"
    elif B["at"] == "info": B["n"] += 1; B["at"] = ("info" if B["n"] <= B["miss"] else {"Potion": "who", "Poké Ball": "no"}.get(POCKETS[B["tab"]][0], "used"))
def key(b, h=0):
    if b == "A": B["at"] = "used" if B["at"] == "who" else "command" if B["at"] == "no" else B["at"]
    if b == "B": B["at"] = "command"
ui.scan, ui.tap, fight.press = page, touch, key; fight._to_command = lambda t=20: dict(menu="command") if B.update(at="command") is None else None
fight._command_up = lambda l: B["at"] == "command"; was = fight._resolve
fight._resolve = lambda asked, *a, **k: dict(outcome="not_allowed" if B["at"] == "no" else "your_turn", asked=asked, at=B["at"])
def use(name, slot=None, miss=0): B.clear(); B.update(at="command", tab=170, taps=[], n=0, miss=miss); r = fight.item(name, slot); return r["outcome"], r.get("asked"), r.get("at")
assert use("Potion", 2) == ("your_turn", "Potion on Shade", "used") and use("Potion")[0] == "needs_slot" and use("Potion", 2, miss=2)[0] == "your_turn" and use("Potion", 0)[0] == use("Potion", 9)[0] == "no_such_slot" and use("X Attack", miss=4) == ("your_turn", "X Attack", "used")
assert use("X Attack") == ("your_turn", "X Attack", "used") and use("X Attack", 1, miss=1)[2] == "used" and use("Roto Boost") == ("your_turn", "Roto Boost", "used") and use("Elixir")[0] == "not_usable_here"
# straight to the pocket an item belongs in, a pocket of other things is not leafed through, and one that lies where nobody expects it is still found (12-24: 109 s for an X Attack)
fight._tab.clear(); use("X Attack"); assert [t for t in B["taps"] if t[1] == fight.A.TAB_Y][0][0] == 295 and fight._tab["battle"] == 295
downs = []; fight.press = lambda b, h=0: (downs.append(b) if b == "DOWN" else None, key(b, h)); keep = dict(POCKETS); POCKETS.clear(); POCKETS.update({170: ["Potion", "Ether"], 253: ["Full Heal"], 274: ["X Speed"]}); fight._tab.clear()
assert use("X Speed", 1)[0] == "your_turn" and not downs and use("X Speed", 1)[0] == "your_turn" and [t[0] for t in B["taps"] if t[1] == fight.A.TAB_Y] == [274], (downs, B["taps"])
POCKETS.update({170: ["Potion", "X Attack"], 274: ["Poké Ball"]}); fight._tab.clear(); assert use("X Attack", 2)[0] == "your_turn" and use("Full Heal", 1)[0] == "your_turn" and use("Elixir")[0] == "not_usable_here"
POCKETS.clear(); POCKETS.update(keep); fight.press = key; fight._tab.clear()
# after a restart the page with "Use" stands outside the stretch the battle look reads: only the look over everything shows it (12-24, against Nanu)
ui.scan = lambda ranges=None, sure=False: [i for i in page() if not (ranges == fight.UI and i["text"] in ("Use", "Shade") or ranges == fight.UI and i["text"].startswith("Which"))]
assert use("Potion", 2) == ("your_turn", "Potion on Shade", "used") and use("X Attack") == ("your_turn", "X Attack", "used"), use("Potion", 2)
ui.scan = page
fight._resolve = was

# two of ours out: the lower screen's words stand elsewhere in memory
near_, far_ = [P("Petilil", 175, 12), P("Cottonee", 308, 12), P("Shade", 173, 208), P("Aria", 41, 208)], [low("L+A Move info", 316, 10), low("Icy Wind", 165, 138), low("Bubble Beam", 165, 88)]
ui.scan = lambda ranges=None, sure=False: [dict(i, addr=0x30300000, root=0x30300000) for i in near_] if ranges == fight.UI else [dict(i, addr=0x31900000, root=0x31900000) for i in far_] if ranges[0][0] >= 0x31200000 else []
fight._command_up = lambda l: False; fight.rd = lambda a, n: bytes(raw[a - fight.SIDES:a - fight.SIDES + n]) if a == fight.SIDES else bytes(n)
b = fight.state(); assert b["menu"] == "moves" and b["moves"] == ["Bubble Beam", "Icy Wind"] and [m["name"] for m in b["mine"]] == ["Shade", "Aria"], b
near_.pop(2); assert fight.state()["menu"] == "moves"                                                                    # one of the two has fallen: still a double battle
fight._double[0] = -1e9; assert fight.state()["menu"] is None                                                            # one of ours from the start: only the usual place is read
print("battle pages ok")
# the last words of a beaten trainer, whatever they end with; a question is left to the player
fight.press = lambda b, h=0: PRESSED.append(b); fight.Ear.learn = lambda self, s: []; fight.G.pos = lambda: __import__("numpy").zeros(3)
for words, moved in (("Dance, dance. ♪", True), ("You sure are strong~", True), ("Give a nickname to the caught Dewpider?", False)):
    PRESSED.clear(); near_.clear() if isinstance(near_, dict) else None; fight.look = lambda *a: [said(words)]; fight._resolve(None, 8); assert ("A" in PRESSED) == moved, (words, PRESSED)
for words, pressed in (("Hapu is about to send in Flygon.", False), ("Hapu sent out Flygon.", True)): PRESSED.clear(); fight.look = lambda *a: [said(words)]; fight._resolve(None, 6); assert ("A" in PRESSED) == pressed, (words, PRESSED)      # the question after it comes by itself
assert fight._share("Pelipper", [dict(name="Pelipper", hp=1, max_hp=160)]) == 1 / 48 and fight._share("Pelipper", [dict(name="Pelipper", hp=0, max_hp=160)]) == 0.0      # a sliver is not beaten (12-24)
print("last words ok")
# a Battle Royal as the game drew it on 12-23: three foes, one of them in a partner's place of the table, and the lower screen's words up in memory as in a double battle
import importlib; importlib.reload(fight); fight.time = type("T", (), dict(time=staticmethod(lambda: clock[0]), sleep=staticmethod(lambda x: clock.__setitem__(0, clock[0] + x))))
party[:] = [dict(key=1, name="Cha", species=701, hp=91, max_hp=91, level=29, moves=[355, 468, 560, 17], pp=[10] * 4)]; one = lambda n, sp, hp, mx: dict(name=n, species=sp, hp=hp, max_hp=mx, level=20, out=True, me=1, like=0)
R4 = {0: one("Hawlucha", 701, 91, 91), 6: one("Rockruff", 744, 25, 50), 12: one("Torracat", 726, 73, 73), 18: one("Type: Null", 772, 74, 74)}; fight._records = lambda: R4; fight._command_up = lambda l: any(i["text"] == "FIGHT" for i in l)
corners = [P("Rockruff", 308, 12), P("Cha", 41, 208), P("Type: Null", 41, 12), P("Torracat", 308, 208)]; page = []; ui.scan = lambda *a, sure=False: corners + (page if sure else []); fight._far = lambda: page
page[:] = [low("FIGHT", 250, 120)]; b = fight.state(); assert b["menu"] == "command" and b["foes"] == [dict(name="Type: Null", hp_ratio=1.0), dict(name="Rockruff", hp_ratio=.5), dict(name="Torracat", hp_ratio=1.0)] and [m["name"] for m in b["mine"]] == ["Cha"], b
page[:] = [low("Gladion", 40, 93, 50), low("The Royal", 196, 93, 50), low("Herta", 40, 197, 50), low("Hau", 196, 197, 50), low("Type: Null", 82, 56, 50), low("Rockruff", 237, 56, 50), low("Cha", 82, 160, 50), low("Torracat", 237, 160, 50)]; b = fight.state(); q = fight._targets(fight.look(), b); assert b["menu"] == "target" and [i["text"] for i in q if i["theirs"]] == [f["name"] for f in b["foes"]] == ["Type: Null", "Rockruff", "Torracat"] and q[-1]["text"] == "Cha", (b, q)
print("battle royal ok")
from PIL import Image as I_, ImageDraw as D_
def lower(left, bag, dim=1.0):                                                                                          # the four buttons as flat colours, taken from the recording
    im = I_.new("RGB", (320, 240), (200, 240, 230)); d = D_.Draw(im); c = lambda *v: tuple(int(x * dim) for x in v); d.rectangle((262, 60, 318, 185), fill=c(240, 82, 117)); d.rectangle((4, 50, 70, 105), fill=c(*left)); d.rectangle((4, 135, 70, 190), fill=c(*bag)); return im
importlib.reload(fight)
for left, bag, dim, up in (((90, 200, 60), (230, 170, 40), 1, True), ((124, 212, 51), (64, 221, 182), 1, True), ((124, 212, 51), (64, 221, 182), .45, False), ((90, 200, 60), (230, 170, 40), .45, False)):
    fight.menu.picture = lambda: lower(left, bag, dim); assert fight._command_up([]) == up, (left, bag, dim)
print("command buttons ok")
fight.time = type("T", (), dict(time=staticmethod(lambda: clock[0]), sleep=staticmethod(lambda x: clock.__setitem__(0, clock[0] + x)))); fight._records = lambda: R4; fight._command_up = lambda l: False; fight._far = lambda: page; fight.press = lambda b, h=0: PRESSED.append(b); fight.Ear.learn = lambda self, s: []
page[:] = [low("Something new", 100, 100)]; t = clock[0]; r = fight._resolve(None, 150); assert r["outcome"] == "other_screen" and "Something new" in r["text"] and clock[0] - t < 40, (r, clock[0] - t)      # an unknown page is handed over, not stared at
print("unknown page ok")
# a move for ourselves while one foe stands on a page of targets: the page does not take the foe, so it is confirmed on our own
party[:] = [dict(key=1, name="Cha", species=701, hp=94, max_hp=94, level=30, moves=[468], pp=[15])]; fight._records = lambda: {0: one("Hawlucha", 701, 94, 94), 12: one("Cubone", 104, 40, 89)}
ui.scan = lambda *a, **k: [P("Cubone", 308, 12), P("Cha", 41, 208)] + ([] if done else [low("Cubone", 240, 60, 50), low("Cha", 80, 150, 50)]); fight._far = lambda: []; importlib.reload; done = []; touched = []
def touch(x, y): touched.append((x, y)); (x, y) == (80, 150) and done.append(1)
ui.tap = touch; fight._command_up = lambda l: bool(done); t = clock[0]; r = fight._resolve("Hone Claws", 60); assert r["outcome"] == "your_turn" and touched == [(240, 60), (80, 150)] and clock[0] - t < 12, (r, touched, clock[0] - t)
print("own moves ok")
# a question that stands where none has stood before: the quick look sees only the message above it. Nothing may be pressed
import importlib as il; il.reload(fight); fight.time = type("T", (), dict(time=staticmethod(lambda: clock[0]), sleep=staticmethod(lambda x: clock.__setitem__(0, clock[0] + x))))
fight._records = lambda: {0: one("Hawlucha", 701, 94, 94), 12: one("Cubone", 104, 40, 89)}; fight._command_up = lambda l: False; fight.press = lambda b, h=0: PRESSED.append(b); fight._far = lambda: []; fight.Ear.learn = lambda self, s: []; PRESSED.clear()
words = [P("Cubone", 308, 12), P("Cha", 41, 208), said("Cha wants to rest.")]; hidden = [low("Yes", 160, 90), low("No", 160, 140)]
ui.scan = lambda *a, sure=False: (clock.__setitem__(0, clock[0] + .05), words + (hidden if sure else []))[1]; fight._resolve(None, 6); assert not PRESSED, PRESSED
hidden = []; fight._resolve(None, 6); assert "A" in PRESSED                                                             # and without one the line is turned as before
# whom number 2 means: a foe the quick look missed still counts
taps = []; ui.tap = lambda x, y: taps.append((x, y)); words = [P("Cubone", 308, 12), P("Salazzle", 120, 12), P("Cha", 41, 208), low("Cubone", 240, 60), low("Cha", 80, 150)]; hidden = [low("Salazzle", 80, 60)]
fight._records = lambda: {0: one("Hawlucha", 701, 94, 94), 12: one("Cubone", 104, 40, 89), 13: one("Salazzle", 758, 40, 60)}; fight._resolve("Aqua Jet", 4, target=2); assert taps and taps[0] == (240, 60), taps
print("unseen questions ok")
# beside a partner (Hau's Eevee): the words of the lower screen stand up in memory too
il.reload(fight); fight.time = type("T", (), dict(time=staticmethod(lambda: clock[0]), sleep=staticmethod(lambda x: clock.__setitem__(0, clock[0] + x)))); G.party = lambda: party
party[:] = [dict(key=1, name="Truffle", species=749, hp=71, max_hp=88, level=27, moves=[667, 24, 23, 523], pp=[9] * 4)]; tagr = {0: one("Mudbray", 749, 71, 88), 6: one("Eevee", 133, 61, 61), 12: one("Ekans", 23, 50, 50), 18: one("Salandit", 757, 28, 48)}
fight._records = lambda: tagr; up = [P("Ekans", 175, 12), P("Salandit", 308, 12), P("Eevee", 173, 208), P("Truffle", 41, 208)]; ui.scan = lambda *a, sure=False: up; fight._command_up = lambda l: False
fight._far = lambda: [low("L+A Move info", 316, 10), low("High Horsepower", 165, 38), low("Double Kick", 165, 88), low("Stomp", 165, 138), low("Bulldoze", 165, 188)]; b = fight.state()
assert b["menu"] == "moves" and "High Horsepower" in b["moves"] and [f["name"] for f in b["foes"]] == ["Ekans", "Salandit"], b
fight._far = lambda: [low("Ekans", 83, 92, 50), low("Salandit", 236, 92, 50), low("Truffle", 83, 170, 50), low("Eevee", 236, 170, 50)]; b = fight.state(); q = fight._targets(fight.look(), b); assert b["menu"] == "target" and [i["text"] for i in q][:2] == ["Ekans", "Salandit"] and [i["theirs"] for i in q] == [True, True, False, False], q
print("partner ok")
# the Switch button misses the first touch
il.reload(fight); fight.anywhere = lambda: fight.look(); fight.time = type("T", (), dict(time=staticmethod(lambda: clock[0]), sleep=staticmethod(lambda x: clock.__setitem__(0, clock[0] + x)))); sw = dict(page="party", n=0)
fight.state = lambda s=None: dict(menu="party", foes=[], mine=[], message="", text=[]); fight.party_hp = lambda: [dict(name="Odette", hp=61, max_hp=68), dict(name="Truffle", hp=95, max_hp=95)]; fight._resolve = lambda a, **k: dict(outcome="your_turn", asked=a)
fight.look = lambda *a: [low("Odette", 80, 40), low("Truffle", 240, 160)] if sw["page"] == "party" else [low("Switch", 183, 181), low("Summary", 183, 210)] if sw["page"] == "one" else []
def tap2(x, y):
    if sw["page"] == "party": sw["page"] = "one"
    else: sw["n"] += 1; sw["page"] = "gone" if sw["n"] > 1 else "one"
ui.tap = tap2; r = fight.switch(2); assert r["outcome"] == "your_turn" and sw == dict(page="gone", n=2), (r, sw)
print("switch again ok")

# Z-Power: the touch on the move is lost while the page turns over; a move the game really refuses is said to be so
def zmove(lost, z=True, refuses=False):
    il.reload(fight); fight.time = type("T", (), dict(time=staticmethod(lambda: clock[0]), sleep=staticmethod(lambda x: clock.__setitem__(0, clock[0] + x)))); q = dict(page="command", n=0, z=False)
    fight._to_command = lambda t=20: dict(menu="command"); fight.look = fight.anywhere = lambda *a: [low("Thunderbolt", 165, 138)] if q["page"] == "moves" else []
    fight.state = lambda s=None: dict(menu=q["page"] if q["page"] != "gone" else None, moves=["Thunderbolt"], text=["Thunderbolt"], foes=[], mine=[], message=""); fight._resolve = lambda a, **k: dict(outcome="your_turn", asked=a, log=["Volta surrounded itself with its Z-Power!"])
    def tap(x, y):
        if q["page"] == "command": q["page"] = "moves"
        elif (x, y) == (55, 130): q["z"] = True
        else: q["n"] += 1; q["page"] = "moves" if refuses or q["n"] <= lost else "gone"
    ui.tap = tap; r = fight.move("Thunderbolt", z=z); return r["outcome"], r.get("z_move"), q["n"]
assert zmove(0) == ("your_turn", True, 1) and zmove(1) == ("your_turn", True, 2) and zmove(2) == ("your_turn", True, 3) and zmove(0, refuses=True)[0] == "move_refused" and zmove(1, z=False) == ("move_refused", None, 1), [zmove(0), zmove(1), zmove(2), zmove(0, refuses=True), zmove(1, z=False)]
print("z touch ok")
il.reload(fight); fight.time = type("T", (), dict(time=staticmethod(lambda: clock[0]), sleep=staticmethod(lambda x: clock.__setitem__(0, clock[0] + x)))); fight.anywhere = lambda: fight.look(); fight.state = lambda s=None: dict(menu="party", foes=[], mine=[], message="", text=[]); fight.party_hp = lambda: [dict(name="Odette", hp=61, max_hp=68), dict(name="Truffle", hp=95, max_hp=95)]; fight._resolve = lambda a, **k: dict(outcome="your_turn", asked=a); ui.tap = tap2
# the team page comes up late
sw.update(page="wait", n=0); late = [4]
def look3(*a):
    if sw["page"] == "wait": late[0] -= 1; sw["page"] = "party" if late[0] <= 0 else "wait"; return []
    return [low("Odette", 80, 40), low("Truffle", 240, 160)] if sw["page"] == "party" else [low("Switch", 183, 181)] if sw["page"] == "one" else []
fight.look = look3; r = fight.switch(2); assert r["outcome"] == "your_turn", (r, sw)
fight.look = lambda *a: []; clock[0] = 0.0; assert fight.switch(2)["outcome"] == "no_such_pokemon" and clock[0] < 6
print("late team page ok")
