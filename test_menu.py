"""Using an item in the field, against a made-up bag: the first touch is missed, and the next page's question holds the button's own words."""
import os; os.environ["GEN7_TITLE"] = "0x00040000001B5000"
import boot
boot.procs = lambda: None                    # no emulator here
import menu, ui, game as G
clock = [0.0]; sleep = lambda x: clock.__setitem__(0, clock[0] + x)
menu.time = type("T", (), dict(time=staticmethod(lambda: clock[0]), sleep=staticmethod(sleep)))
REAL_OPEN = menu._open_item
low = lambda t, x, y: dict(text=t, x=x, y=y, screen="bottom", w=100, h=20, name="", root=0, addr=0)
def run(misses, deaf):
    st = dict(page="menu", hp=22, taps=[], a=0); clock[0] = 0.0
    def look(*r, **k):
        sleep(.02)
        if st["page"] == "menu": return [low("What do you want to do with\nthe Potion?", 6, 24), low("Use this item", 295, 139), low("Give to Pokémon", 295, 167)]
        if st["page"] == "who": return [low("Which Pokémon do you\nwant to use this item on?", 317, 4), low("Aria", 40, 12)]
        if st["page"] == "said": return [low("Aria’s HP was restored", 20, 20)]
        return []
    def tap(x, y):
        st["taps"].append((x, y))
        if st["page"] == "menu" and len(st["taps"]) > misses and y == 139: st["page"] = "who"
    def press(b, h=0):
        if b != "A": return
        if st["page"] == "who":
            st["a"] += 1
            if st["a"] > deaf: st.update(page="said", hp=37)
        elif st["page"] == "said": st["page"] = "field"
    menu.look = ui.scan = look; ui.tap = tap; menu.press = press; menu._open_item = lambda n: (True, None); menu.close_all = lambda: True
    menu.in_field = lambda: st["page"] == "field"; menu.bag = lambda: dict(medicine=[("Potion", 5)])
    G.party = lambda: [dict(name="Aria", hp=st["hp"], level=12, pp=[1], moves=[1])]
    return menu.use_item("Potion", 1), st
for misses in (0, 1, 2):
    for deaf in (0, 1, 2):
        r, st = run(misses, deaf); assert r["outcome"] == "used" and all(t == (295, 139) for t in st["taps"]) and len(st["taps"]) == misses + 1, (misses, deaf, r, st)

def bag_opens(first, lost=0, at=None):
    """The bag comes up on one pocket; the item lies in another. An empty pocket shows no SORT."""
    st = dict(tab=None, pressed=[], taps=[]); clock[0] = 0.0; top = lambda t, x, y, w=100: dict(low(t, x, y), screen="top", w=w)
    menu.bag = lambda: dict(medicine=[("Potion", 5), ("Antidote", 1)], berries=[])
    def look(*r, **k):
        sleep(.02)
        if st["tab"] is None: return []
        if st["tab"] == "berries": return [top("Berries", 200, 14), top("MONEY", 6, 202), low("Empty", 230, 120)]
        return [top("Medicine", 200, 14), top("SORT", 180, 228), top("MONEY", 6, 202), top("Potion", 200, 42, 240), low("Potion", 237, 18)]
    menu.look = ui.scan = look; menu.tiles_open = lambda: True; menu._tile = lambda n: st.update(tab=first); menu.close_all = lambda: st.update(tab=None)
    ui.tap = lambda x, y: (st["taps"].append(x), st.update(tab="medicine") if abs(x - (at or menu.POCKETS["medicine"][2])) < 8 and len(st["taps"]) > lost else None); menu.press = lambda b, h=0: st["pressed"].append(b)
    return REAL_OPEN("Potion"), st
import os
if menu.POCKETS:
    for first in ("medicine", "berries"): r, st = bag_opens(first); assert r == (True, None) and st["pressed"] == ["A"], (first, r, st)
    r, st = bag_opens("berries", lost=1); assert r == (True, None) and len(st["taps"]) == 2, (r, st)          # the first touch was lost
    r, st = bag_opens("berries", at=134); assert r == (True, None) and st["taps"][-1] == 134, (r, st)        # the tab is somewhere else (12-23: Rotom Powers at 134, not 278)
    r, st = bag_opens("berries", at=999); assert r[1]["outcome"] == "pocket_did_not_open" and clock[0] < 25, (r, clock)
    assert menu.POCKETS["rotom"][2] == 134

def crystal():
    """The words after the choice are only in the full look, and there is a question about swapping."""
    st = dict(page="who", item=1, taps=[]); clock[0] = 0.0; Z = next(i for i, n in enumerate(menu.N["items"]) if n == "Normalium Z"); prompt = [low("Which Pokémon do you\nwant to use this item on?", 317, 4), low("Shade", 40, 10)]
    def full(*r, **k):
        sleep(.1); return {"who": prompt, "words": [low("The Normalium Z will be given to", 6, 14), low("the Pokémon so that the Pokémon can use", 6, 34)], "swap": [low("Shade is already holding a Quick Claw.", 6, 14), low("Yes", 295, 107), low("No", 295, 135)]}[st["page"]]
    def press(b, h=0):
        if b == "A": st["page"] = {"who": "words", "words": "swap"}.get(st["page"], st["page"])
    def tap(x, y): st["taps"].append(y); st.update(page="who", item=Z) if st["page"] == "swap" and y == 107 else None
    menu.look = lambda: (sleep(.02), prompt if st["page"] == "who" else [])[1]; ui.scan = full; ui.tap = tap; menu.press = press; menu._open_item = lambda n: (True, None); menu._action = lambda l: None; menu.close_all = lambda: True; menu.in_field = lambda: False
    menu.bag = lambda: dict(z=[("Normalium Z", 1)]); G.party = lambda: [dict(name="Shade", hp=44, level=16, pp=[1], moves=[1], item=st["item"])]
    r = menu.use_item("Normalium Z", 1); return r["outcome"], r["changed"] and r["changed"][0].get("holds"), clock[0] < 12
assert crystal() == ("used", "Normalium Z", True), crystal()

# a question outside the stretch the quick look has settled on is seen within three looks
full = [dict(low("Potion", 237, 18), addr=0x30100000, root=0x30100000), dict(low("Which Pokémon do you\nwant to use this item on?", 317, 4), addr=0x30600000, root=0x30600000)]; shown = [1]; REAL_SCAN = ui.scan
ui.scan = lambda ranges, **k: [i for i in full[:shown[0]] if any(lo <= i["addr"] < hi for lo, hi in ranges)]
near = ui.Near(((0x30000000, 0x30800000),)); assert len(near()) == 1; shown[0] = 2; assert max(len(near()) for _ in range(3)) == 2; ui.scan = REAL_SCAN
print("bag ok")

# the Roto Loto as the recording of 12-23 shows it: his words, the wheel, his words again, the item, and the map with him still talking beside it
from PIL import Image, ImageDraw
def screen(kind, flash=False):
    im = Image.new("RGB", (320, 240), (220, 60, 55)); d = ImageDraw.Draw(im)
    if kind == "talk": d.rectangle((0, 0, 320, 160), fill=(120, 215, 240)); return im
    d.rectangle((145, 0, 175, 40), fill=(60, 45, 45)); d.rectangle((60, 20, 110, 85), fill=(190, 210, 60) if flash else menu.EYES); d.rectangle((205, 20, 255, 85), fill=(190, 210, 60) if flash else menu.EYES)
    d.rectangle((50, 90, 270, 235), fill=(250, 250, 250) if kind == "wheel" else (40, 110, 60)); return im
def loto(end_talk, flash=True, asks=False):
    steps = ["talk", "talk", "wheel", "talk", "window", "ask" if asks else "talk", "map"]; st = dict(k=-1, a=0, t=0); clock[0] = 0.0; have = {}
    now = lambda: steps[st["k"]] if st["k"] >= 0 else "map"
    def go(*a):
        st["t"] += 1
        if st["k"] < len(steps) - 1: st["k"] += 1
        if now() == "window": have["Roto Boost"] = 2
    menu.picture = lambda: (sleep(.05), screen(now() if now() in ("talk", "wheel", "map") else "talk", flash and st["k"] < 0))[1]
    menu.bag = lambda: dict(rotom=list(have.items())); G.windows = lambda *a, **k: [["You obtained 2 Roto Boosts!"]] if now() == "window" else [["Really?"], ["Yes", "No"]] if now() == "ask" else []
    ui.scan = lambda *a, **k: [low("That’s some special Rotom Power!", 9, 199)] if now() == "talk" or now() == "map" and st["k"] > 0 and end_talk else []
    ui.tap = go; menu.press = go; r = menu.roto_loto(); return r["outcome"], r.get("got"), clock[0] < 30, st["t"]
if menu.A.LABELS:
    for talk in (False, True): assert loto(talk) == ("got_power", {"Roto Boost": 2}, True, 7), loto(talk)      # no touch once the map is back
    assert loto(True, flash=False)[0] == "eyes_do_not_flash" and loto(False, asks=True)[0] == "question"
print("loto ok")
# mounting: over as soon as we sit, and the menu is not left open where the game says no
def mount(after):
    st = dict(t=0.0, tapped=None, closed=0); row = lambda t, y, x=125: dict(text=t, x=x, y=y, screen="bottom")
    pager = [row("Tauros Charge", 14), row("Lapras Paddle", 74)]
    menu.time = type("T", (), dict(time=staticmethod(lambda: st["t"]), sleep=staticmethod(lambda d: st.__setitem__("t", st["t"] + d))))
    menu.press = lambda *a: None; menu.ui.scan = lambda *a, **k: pager if st["tapped"] is None else after(st["t"] - st["tapped"], pager, row)
    menu.ui.tap = lambda x, y: st.__setitem__("tapped", st["t"]); menu.rotom_face = lambda im=None: st["t"] - st["tapped"] > .5; menu.close_all = lambda: st.__setitem__("closed", st["closed"] + 1)
    return menu.ride("Lapras"), st
r, st = mount(lambda t, p, row: []); assert r["outcome"] == "riding" and st["t"] - st["tapped"] < .8 and not st["closed"], (r, st)
r, st = mount(lambda t, p, row: p + [row("You can’t call this Pokémon here.", 226, 46)]); assert r == dict(outcome="cannot_ride_here", why="You can’t call this Pokémon here.") and st["closed"] == 1, r
r, st = mount(lambda t, p, row: p + [row("There’s no space to call this Pokémon.", 226, 46)] if t < .4 else []); assert r["outcome"] == "riding" and not st["closed"], r      # the line about the one chosen before
r, st = mount(lambda t, p, row: p + [row("This Mudsdale can run over rocky terrain.", 226, 46)]); assert r["outcome"] == "cannot_ride_here" and "greyed" in r["why"] and st["closed"] == 1, r      # greyed out: the list just stays
print("mounting ok")
# a candy that brings an evolution: said so, and the bag is left alone (B would stop the evolution)
def candy(evolves):
    st = dict(page="menu", lv=19, a=0, back=None, closed=0); clock[0] = 0.0; menu.time = type("T", (), dict(time=staticmethod(lambda: clock[0]), sleep=staticmethod(sleep)))
    def look(*r, **k):
        sleep(.02)
        if st["page"] == "menu": return [low("Use this item", 295, 139)]
        if st["page"] == "said": return [low("Tempest was elevated to Lv. 20!", 20, 20)]
        if st["back"] and evolves and clock[0] - st["back"] > 1.2: return [dict(low("Tempest is evolving!", 6, 220), screen="top")]
        return [low("Which Pokémon do you\nwant to use this item on?", 317, 4), low("Tempest", 40, 12)]
    def press(b, h=0):
        if b == "A" and st["page"] == "who": st.update(page="said", lv=20)
        elif b == "A" and st["page"] == "said": st.update(page="who2", back=clock[0])
    menu.look = ui.scan = look; ui.tap = lambda x, y: st.__setitem__("page", "who"); menu.press = press; menu._open_item = lambda n: (True, None); menu.close_all = lambda: st.__setitem__("closed", 1)
    menu.in_field = lambda: False; menu.bag = lambda: dict(medicine=[("Rare Candy", 2)]); menu._pick_bag_target = lambda s: press("A") or True; menu._action = lambda l: st.__setitem__("page", "who")
    G.party = lambda: [dict(name="Tempest", hp=39, level=st["lv"], pp=[1], moves=[1])]; return menu.use_item("Rare Candy", 1), st
r, st = candy(True); assert r["outcome"] == "event_started" and "evolving" in r["text"][0] and not st["closed"], (r, st)
r, st = candy(False); assert r["outcome"] == "used" and st["closed"], (r, st)
print("candy ok")
# an evolution stone: the evolution takes the screen over without a word in the bag
def stone(evolves):
    st = dict(page="who", at=None, closed=0); clock[0] = 0.0
    menu.look = ui.scan = lambda *r, **k: (sleep(.02), [low("Which Pokémon do you\nwant to use this item on?", 317, 4)] if st["page"] == "who" else [dict(low("What? Celesta is evolving!", 6, 220), screen="top")] if evolves and clock[0] - st["at"] > 3 else [] if evolves else [low("It won’t have any effect.", 20, 20)] if st["page"] == "no" else [])[1]
    def press(b, h=0):
        if b == "A": st.update(page={"who": "gone" if evolves else "no", "no": "field"}.get(st["page"], st["page"]), at=st["at"] or clock[0])
    menu.press = press; menu._open_item = lambda n: (True, None); menu._action = lambda l: None; menu.close_all = lambda: st.update(closed=1); menu._pick_bag_target = lambda s: press("A") or True; menu.in_field = lambda: st["page"] in ("gone", "field")
    menu.bag = lambda: dict(items=[("Ice Stone", 1)]); G.party = lambda: [dict(name="Celesta", hp=9, level=31, pp=[1], moves=[1])]; return menu.use_item("Ice Stone", 1), st
r, st = stone(True); assert r["outcome"] == "event_started" and not st["closed"], (r, st)
r, st = stone(False); assert r["outcome"] == "no_effect" and st["closed"], (r, st)
print("stone ok")
# several of one kind on the same one, without leaving the bag; stops where the game says it has no more effect, or when none are left
def feed(times, have, room, lose=()):
    st = dict(page="who", n=have, room=room, a=0, opened=0, press=0); clock[0] = 0.0
    def look(*r, **k):
        sleep(.02); return {"who": [low("Which Pokémon do you\nwant to use this item on?", 317, 4), low("Shade", 40, 12)], "said": [low("Shade’s base Speed rose!", 20, 20)], "no": [low("It won’t have any effect.", 20, 20)], "field": []}[st["page"]]
    def press(b, h=0):
        if b != "A": return
        st["press"] += 1
        if st["press"] in lose: return
        if st["page"] == "who": st.update(page="said" if st["room"] else "no"); st.update(n=st["n"] - 1, room=st["room"] - 1) if st["room"] else None
        elif st["page"] in ("said", "no"): st["page"] = "who" if st["n"] else "field"
    menu.look = ui.scan = look; menu.press = press; menu._open_item = lambda n: (st.update(opened=st["opened"] + 1), (True, None))[1]; menu.close_all = lambda: True; menu._action = lambda l: None; menu._pick_bag_target = lambda s: press("A") or True
    menu.in_field = lambda: st["page"] == "field"; menu.bag = lambda: dict(medicine=[("Carbos", st["n"])] if st["n"] else []); G.party = lambda: [dict(name="Shade", hp=9, level=9, pp=[1], moves=[1])]; return menu.use_item("Carbos", 1, times), st
for times, have, room, want in ((1, 5, 9, 1), (3, 5, 9, 3), (5, 5, 9, 5), (9, 5, 9, 5), (4, 6, 2, 2), (1, 1, 9, 1)):
    r, st = feed(times, have, room); assert have - st["n"] == want and r["left"] == have - want and r["outcome"] == "used" and st["opened"] == 1 and (times == 1 or r["used"] == want), (times, have, room, r, st)
r, st = feed(3, 5, 0); assert r["outcome"] == "no_effect" and r["used"] == 0, r
r, st = feed(3, 6, 9, lose=(3,)); assert r["used"] == 3 and st["n"] == 3, (r, st)
print("several at once ok")
# a Rotom Power: asks for nobody, leaves the bag, speaks in the field
def power(starts):
    st = dict(page="menu", n=1); clock[0] = 0.0
    menu.look = ui.scan = lambda *r, **k: (sleep(.02), [low("Use this item", 295, 139)] if st["page"] == "menu" else [])[1]; menu._open_item = lambda n: (True, None); menu.close_all = lambda: True; menu._action = lambda l: st.update(page="talk", n=0) if starts else st.update(page="field")
    menu.bag = lambda: dict(rotom=[("Roto Exp. Points", st["n"])] if st["n"] else []); G.windows = lambda *a, **k: [["Your Pokémon will receive", "extra Exp. Points now!"]] if st["page"] == "talk" else []; menu.press = lambda b, h=0: st.update(page="field") if b == "A" else None
    menu.in_field = lambda: st["page"] == "field"; G.party = lambda: [dict(name="Aria", hp=9, level=9, pp=[1], moves=[1])]; return menu.use_item("Roto Exp. Points")
r = power(True); assert r["outcome"] == "used" and "extra Exp" in r["said"][0] and r["left"] == 0 and clock[0] < 5, (r, clock)
r = power(False); assert r["outcome"] == "no_effect" and r["left"] == 1, r
print("rotom power ok")
# taking back what somebody holds: the entry of its own little menu, not the button of the same name along the foot; touches get lost
def take(slot, lost=0, held=True):
    st = dict(page="party", n=0, item=[5, 0, 7, 9, 3, 4], taps=[]); clock[0] = 0.0
    if not held: st["item"][slot - 1] = 0
    foot = [low("Pokémon", 153, 226), low("Held Item", 278, 226)]; side = lambda *t: [low(w, 300, 134 + 28 * k) for k, w in enumerate(t)]
    menu.look = ui.scan = lambda *r, **k: (sleep(.02), foot + {"party": [], "one": side("Summary", "Restore", "Held Item", "Back"), "held": side("Use/Give", "Take", "Move", "Back"), "said": [low("You received the thing", 20, 20)]}[st["page"]])[1]
    def tap(x, y):
        st["n"] += 1; st["taps"].append((x, y))
        if st["n"] <= lost: return
        if st["page"] == "party" and (x, y) == menu._slot_at(slot): st["page"] = "one"
        elif st["page"] == "one" and (x, y) == (300, 190): st["page"] = "held"
        elif st["page"] == "held" and (x, y) == (300, 162): st["page"] = "said"; st["item"][slot - 1] = 0
    ui.tap = tap; menu.open_tile = lambda n, r: True; menu.press = lambda b, h=0: st.update(page="party"); menu.close_all = lambda: True
    G.party = lambda: [dict(name=f"P{k}", item=i) for k, i in enumerate(st["item"])]; return menu.take_held(slot), st
for slot in (1, 3, 4, 6):
    for lost in (0, 1, 2): r, st = take(slot, lost); assert r["outcome"] == "taken" and r["item"], (slot, lost, r, st)
r, st = take(4, 9); assert r["outcome"] == "menu_did_not_answer" and st["page"] == "party", r
assert take(2)[0]["outcome"] == "holds_nothing" and take(8 - 1)[0]["outcome"] == "no_such_slot"
print("taking back ok")
# a trainer has walked up: no menu is opened, nothing is touched
import importlib; importlib.reload(menu); hit = []; ck = [0.0]; menu.time = type("T", (), dict(time=staticmethod(lambda: ck[0]), sleep=staticmethod(lambda x: ck.__setitem__(0, ck[0] + x))))
menu.press = lambda b, h=0: hit.append(b); ui.tap = lambda x, y: hit.append((x, y)); menu.tiles_open = lambda: False; menu.in_field = lambda: False; G.afoot = lambda: False; G.battle = lambda: dict(menu="command"); ui.scan = lambda *a, **k: [dict(text="Archen", x=308, y=12, screen="top", w=60, h=16)]
menu.bag = lambda: dict(medicine=[("Super Potion", 3)]); r = menu.use_item("Super Potion", 2); assert r["outcome"] == "bag_did_not_open" and "battle" in r["why"] and "FIGHT" not in str(r), r
assert hit == [] and ck[0] < 3, (hit, ck)
print("no menu in a battle ok")
