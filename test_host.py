"""Choosing from a list by where the red arrow is seen, against a made-up upper screen whose first button press is lost."""
import os
os.environ["GEN7_TITLE"] = "0x00040000001B5000"
import boot
boot.procs = lambda: None                    # no emulator here
import game as G, ui
G.attach = lambda: None
import host
from PIL import Image, ImageDraw
clock = [0.0]; host.time = type("T", (), dict(time=staticmethod(lambda: clock[0]), sleep=staticmethod(lambda x: clock.__setitem__(0, clock[0] + x))))
Y = lambda i: 134 + 20 * i
def ask(options, want, lost=0, arrow=True, red=()):
    st = dict(at=0, lost=lost, chosen=None, old=0)
    def screens():
        im = Image.new("RGB", (960, 576), (40, 160, 90)); d = ImageDraw.Draw(im)
        for r in red: d.rectangle((262 * 2.4, (Y(r) - 8) * 2.4, 282 * 2.4, (Y(r) + 8) * 2.4), fill=(225, 40, 80))      # something red behind the list
        if arrow: x, y = 286 * 2.4, Y(st["at"]) * 2.4; d.polygon([(x - 20, y - 12), (x + 14, y), (x - 20, y + 12)], fill=(230, 50, 50))
        return im, None
    def press(b, h=0):
        if st["lost"]: st["lost"] -= 1; return
        if b == "A": st["chosen"] = options[st["at"]]
        else: st["at"] = (st["at"] + (1 if b == "DOWN" else -1)) % len(options)
    def old(n): st["old"] += 1; [press("DOWN") for _ in range(n)]; press("A")
    boot.screens, boot.press = screens, press; ui.scan = lambda *a, **k: [dict(text=o, x=332, y=Y(i), screen="top", w=80, h=16) for i, o in enumerate(options)]
    G.windows = lambda *a, **k: [["Buy more?"], options]; host.g = type("g", (), dict(choose=staticmethod(old))); r = host.choose(want); return r["outcome"], st["chosen"], st["old"]
for lost in (0, 1, 2):
    assert ask(["Yes", "No"], "No", lost) == ("chosen", "No", 0) and ask(["Fire", "Water", "Grass"], 2, lost) == ("chosen", "Grass", 0), lost
for red in ((1,), (0,), (0, 1)):
    for lost in (0, 1, 2): assert ask(["Yes", "No"], "No", lost, red=red) == ("chosen", "No", 0), (red, lost)
    assert ask(["Yes", "No"], "Yes", red=red) == ("chosen", "Yes", 0)
assert ask(["Yes", "No"], "Yes") == ("chosen", "Yes", 0) and ask(["Yes", "No"], "No", arrow=False) == ("chosen", "No", 1) and ask(["Yes", "No"], "Maybe")[0] == "no_such_option"      # no arrow to be seen: as before
assert host._list([["That is $198."], ["$  45,470"]]) is None and host._list([["That is $198."], ["$  45,470"], ["Yes", "No"]]) == ["Yes", "No"] and host._list([["Well?"], ["Fire", "Water"]]) == ["Fire", "Water"]
print("choice ok")
# balls refused: only with balls in the bag and the same answer twice does the place keep its catch
class Rules:
    def __init__(s): s.asked = 0
    def refused(s, z): s.asked += 1; return True
no = dict(outcome="no_balls_here", text=[])
for balls, second, asked in ((0, no, 0), (3, dict(outcome="caught"), 0), (3, no, 1)):
    host.R.rules = Rules(); host.menu.bag = lambda: dict(items=[("Net Ball", balls), ("Potion", 2)], z=[("Normalium Z", 1)])
    r = host._no_ball(dict(no), lambda: dict(second)); assert host.R.rules.asked == asked and ("note" in r) == bool(asked), (balls, second)
host.R.rules = None
print("refused balls ok")
whites = host._balloon
# fishing: reel in at the balloon, whatever the water glitters; and only once
def cast(series, face=False, log=(), out="can_walk"):
    st = dict(k=0, a=[]); host.boot.press = lambda b, h=0: st["a"].append((b, st["k"])); host.menu.rotom_face = lambda: face; host.G.windows = lambda *a, **k: [["Nothing"]] if st["k"] >= len(series) else []
    def balloon(): st["k"] += 1; clock[0] += .1; return series[min(st["k"], len(series)) - 1]
    host.G.afoot = lambda: True
    host._afoot, host._balloon, host.advance = lambda: None, balloon, lambda t: dict(outcome=out, log=list(log)); return host.fish(), st["a"]
r, a = cast([396, 346, 374, 420, 1994, 1700], out="battle", log=["A wild Magikarp appeared!"]); assert r["outcome"] == "battle_started" and a == [("A", 0), ("A", 5)], (r, a)
r, a = cast([396, 472, 288, 452, 501, 333], log=["Nothing seems to be biting..."]); assert r["outcome"] == "no_bite" and len(a) == 1, (r, a)
r, a = cast([400] * 3 + [1400] * 3, log=["You reeled your line in too slow!"]); assert r["outcome"] == "too_late" and len(a) == 2, r
r, a = cast([400], face=True); assert r["outcome"] == "no_fishing_spot_here", r
for top in (20, 200):                         # over a head near the top, and over one in the middle
    im = Image.new("RGB", (960, 576), (40, 140, 130)); host.boot.strip = lambda a, b: im.crop((0, a, 960, b)); assert whites() == 0; ImageDraw.Draw(im).rectangle((490, top, 529, top + 39), fill=(240, 250, 250)); assert whites() == 1600
print("fishing ok")

# the pages after an evolution outside a battle, as read on 12-23; not the team, not a trade
page = lambda *t: host._dex_page(t)
assert page("Gyarados", "112", "Magikarp", "111") and page("Gyarados", "112", "Magikarp", "111", "Alola Pokédex", "Melemele Pokédex", "Akala Pokédex", "Hot diggity! Look at you—you’re on fire, partner!")
assert not page("Aria", "/", "112", "l", "29", "Choose a Pokémon.") and not page("Box 1", "Party", "Pokédex No.", "107", "Psyduck", "OT") and not page("Psyduck", "Next", "Cry", "Action", "107") and not page("Give a nickname to Dewpider?", "Yes", "No") and not page()
print("dex pages ok")
# long options: the arrow stands further left
def wide(want):
    st = dict(at=0, got=None); opts = ["The left Marowak", "The middle Marowak", "The right Marowak", "Show me again!"]; Yy = lambda i: 134 + 20 * i
    def screens():
        im = Image.new("RGB", (960, 576), (250, 120, 20)); d = ImageDraw.Draw(im); x, y = 230 * 2.4, Yy(st["at"]) * 2.4; d.polygon([(x - 14, y - 12), (x + 18, y), (x - 14, y + 12)], fill=(230, 40, 60)); return im, None
    def press(b, h=0):
        if b == "A": st["got"] = opts[st["at"]]
        else: st["at"] = (st["at"] + 1) % 4
    boot.screens, boot.press = screens, press; host.boot = boot; ui.scan = lambda *a, **k: [dict(text=o, x=306, y=Yy(i), screen="top", w=132, h=16) for i, o in enumerate(opts)]; G.windows = lambda *a, **k: [["Kiawe", "Which?"], opts]
    host.g = type("g", (), dict(choose=staticmethod(lambda n: st.__setitem__("got", "blind")))); host.choose(want); return st["got"]
for o in ("The middle Marowak", "Show me again!", "The right Marowak"): assert wide(o) == o, (o, wide(o))
print("long options ok")
# a place without position, map or words: handed back, not waited for
host.G.windows = lambda *a, **k: []; host.menu.rotom_face = lambda *a: None; host._fight = lambda: None; host.G.pos = lambda: __import__("numpy").zeros(3); host.G.banner = lambda *a: None; host.G.CAM.get = lambda *a: None; ui.scan = lambda *a, **k: (host.time.sleep(.05), [])[1]; ui.find = lambda *a, **k: []; host._caption = lambda sure=True: ""
host.g = type("g", (), dict(place=None)); host.time = type("T", (), dict(time=staticmethod(lambda: clock[0]), sleep=staticmethod(lambda x: clock.__setitem__(0, clock[0] + x)))); t = clock[0]; r = host._advance(150, type("S", (), dict(look=lambda *a: None))()); assert r["outcome"] == "other_screen" and clock[0] - t < 16, (r, clock[0] - t)
print("plaza ok")
# the first thing done in a battle is a ball: the look that tells it is wild comes first
seen = []; host.R.rules = type("Ru", (), dict(battle=None, meet=lambda s, *a: seen.append(a), closed_at=lambda s, *a: False, see_boxed=lambda s, b: None))(); host.pcbox.boxed = lambda: []; host.R.wild = False; host._fight = lambda: setattr(host.R, "wild", True)
host.G.mon = lambda b: dict(species=767, key=5); host.boot.rd = lambda a, n: b""; host.menu.bag = lambda: dict(items=[("Quick Ball", 3)], z=[]); host._place = lambda: "Route 8"; host._begin(); assert seen and seen[0][:3] == ("Route 8", "Wimpod", 5), seen
host.R.rules = None; host.R.wild = False
print("first ball ok")
# nobody saw the battle begin: its end still says it was a wild one
import nuzlocke, tempfile, os as os_
def after(log, places=None, facing=None):
    ru = nuzlocke.Rules(os_.path.join(tempfile.mkdtemp(), "n.json")); ru.places.update(places or {}); host.R.rules, host.R.boss, host.R.facing = ru, False, facing; host.G.mon = lambda b: None; host.boot.rd = lambda a, n: b""; host.menu.bag = lambda: dict(items=[], z=[("Grassium Z", 1)]); host._place = lambda: "Lush Jungle"; host._late(log); return ru.places.get("Lush Jungle")
assert after(["Herta used a Quick Ball.", "Gotcha!", "Steenee was caught!"]) == dict(species="Steenee", key="?Steenee", end="caught")
assert after(["Cha used Wing Attack!", "The wild Fomantis fainted!"])["end"] == "gone" and after(["You got away safely!"], facing="Comfey") == dict(species="Comfey", key="?Comfey", end="gone")
assert after(["The opposing Natu fainted!", "You defeated Golfer Maile!"]) is None and after(["Steenee was caught!"], dict([("Lush Jungle", dict(species="A", key="1", end="gone"))]))["species"] == "A"
host.R.rules = nuzlocke.Rules(os_.path.join(tempfile.mkdtemp(), "n.json")); host.R.rules.places["Lush Jungle"] = dict(species="Steenee", key="?Steenee", end="caught"); host.R.wild = False; host._begin = lambda: None; host._fight = lambda: dict(foes=[dict(name="Fomantis")]); host.fight._records = lambda: {}; host.G.party = lambda: []
assert "first" in host._forbidden("ball", ("Quick Ball",)); host.R.rules = None
print("late rules ok")
# only somebody never owned before opens a strategy session, not one fetched from a box
ru = nuzlocke.Rules(os_.path.join(tempfile.mkdtemp(), "n.json")); ru.owned["7"] = dict(name="Volta", species=736); host.R.rules = ru; host.R.known = {"1"}; host.R.due = []; host._judge = lambda *a: None
host._count([dict(key=1, name="Aria", hp=9), dict(key=7, name="Volta", hp=9), dict(key=8, name="Serenade", hp=9)], None); assert host.R.due == ["Serenade has joined"], host.R.due; host.R.rules = None
print("joining ok")
# money received: the purse opens before the line, and is not the question
import importlib as il2; il2.reload(host); pages = [[["$ 105,140"], ["You received $12,000!"]], [["$ 105,140"], ["Buy it?"], ["Yes", "No"]]]; st5 = dict(k=0); clock[0] = 0.0
host.time = type("T", (), dict(time=staticmethod(lambda: clock[0]), sleep=staticmethod(lambda x: clock.__setitem__(0, clock[0] + x)))); host.G.windows = lambda *a, **k: pages[st5["k"]] if st5["k"] < 2 else []; host.boot.press = lambda b, h=0: st5.__setitem__("k", st5["k"] + 1); host.menu.rotom_face = lambda *a: False
r = host._advance(20, type("S", (), dict(look=lambda *a: None))()); assert r["outcome"] == "choice" and r["options"] == ["Yes", "No"] and r["question"] == "Buy it?" and r["log"] == ["You received $12,000!"], r
print("purse ok")
# where a catch goes is the player's to say: the answers are buttons on the lower screen
pages[:] = [[["Echo has been registered."]], [["Where do you want to send Echo to?"]]]; st5["k"] = 0; clock[0] = 0.0; ui.scan = lambda *a, **k: [dict(text=t, x=159, y=57 + 40 * n, screen="bottom", w=120, h=16) for n, t in enumerate(["Add to your party", "Send to a Box", "See Echo’s summary"])] if st5["k"] == 1 else [dict(text="Zzt! Nice!", x=9, y=199, screen="bottom", w=120, h=16)]
r = host._advance(20, type("S", (), dict(look=lambda *a: None))()); assert r["outcome"] == "question" and "Send to a Box" in r["text"] and st5["k"] == 1, (r, st5)
print("send question ok")
# a Ditto boxed a moment ago is owned: another one does not use up the next place
ru = nuzlocke.Rules(os_.path.join(tempfile.mkdtemp(), "n.json")); ru.armed = True; host.R.rules, host.R.wild, host.R.boss = ru, True, False; host.pcbox.boxed = lambda: [dict(key=9, name="Echo", species=132)]; host.G.mon = lambda b: dict(species=132, key=10); host.boot.rd = lambda a, n: b""
host.menu.bag = lambda: dict(items=[("Quick Ball", 3)], z=[]); host._place = lambda: "Konikoni City"; host._begin(); assert "Konikoni City" not in ru.places and ru.battle["why"] == "already own one", (ru.places, ru.battle)
ru.over(False); host.R.wild = False; host._late(["The wild Ditto fainted!"]); assert "Konikoni City" not in ru.places; host.R.rules = None
print("boxed ones known ok")
# the buttons come up late, with the keyboard's letters still readable meanwhile
n6 = [0]; st5["k"] = 0; clock[0] = 0.0; pages[:] = [[["Where do you want to send Relic to?"]], []]
def late(*a, **k): n6[0] += 1; return [dict(text=t, x=20 * i, y=150, screen="bottom", w=9, h=9) for i, t in enumerate(["Q", "W", "E"] if n6[0] < 5 else ["Add to your party", "Send to a Box"])]
ui.scan = late; r = host._advance(20, type("S", (), dict(look=lambda *a: None))()); assert r["outcome"] == "question" and st5["k"] == 0, (r, st5)
print("late buttons ok")
# the quick look does not know the place the buttons stand in, and the question runs over two lines (12-23: Castello)
st5["k"] = 0; clock[0] = 0.0; pages[:] = [[["Where do you want to send", "Castello to?"]], []]
ui.scan = lambda *a, sure=False, **k: [dict(text=t, x=159, y=57 + 40 * i, screen="bottom", w=99, h=9) for i, t in enumerate(["Add to your party", "Send to a Box"])] if sure else []
r = host._advance(20, type("S", (), dict(look=lambda *a: None))()); assert r["outcome"] == "question" and st5["k"] == 0, (r, st5)
print("unknown place ok")

# two trainers at once leave data where a wild one's lies: once the game has said who challenges, the place stays open
import importlib as il3; il3.reload(host); N_ = host.N; ori = N_["species"].index("Oricorio")
def golf(first_look):
    ru = nuzlocke.Rules(os_.path.join(tempfile.mkdtemp(), "n.json")); ru.armed = True; host.R.rules, host.R.wild, host.R.boss, host.R.trainer = ru, False, False, False
    host.pcbox.boxed = lambda: []; host.G.mon = lambda b: dict(species=ori, key=77); host.boot.rd = lambda a, n: b""; host.menu.bag = lambda: dict(items=[("Quick Ball", 3)], z=[]); host._place = lambda: "Hano Grand Resort"; host.G.party = lambda: []
    host.fight.state = lambda: dict(foes=[dict(name="Oricorio")] * 2, mine=[], message=None, menu="command")
    if first_look: host._begin(); assert "Hano Grand Resort" in ru.places                     # looked at before a word was read
    host._note_wild(["You are challenged by Golf Buddies Tara and Tina!", "Golfer Tara sent out Oricorio!"]); host._begin(); assert not host.R.wild and "Hano Grand Resort" not in ru.places, ru.places
    host._note_wild(["The opposing Oricorio fainted!", "You received $3,120 for winning!"], True); assert not ru.places and not host.R.trainer
    host._heard("A wild Oricorio appeared!"); host._begin(); assert host.R.wild and ru.places["Hano Grand Resort"]["end"] == "open"; host._note_wild(["The wild Oricorio fainted!"], True); assert ru.places["Hano Grand Resort"]["end"] == "gone"
golf(False); golf(True)
ru = nuzlocke.Rules(os_.path.join(tempfile.mkdtemp(), "n.json")); ru.armed = True; host.R.rules = ru; ru.meet("Hano Grand Resort", "Oricorio", 77, 3, ori); host.R.wild = True; host._note_wild(["You received $3,120 for winning!"], True); assert not ru.places; host.R.rules = None      # only the end was seen
# a species never met: Rotom's line hides "A wild ... appeared!"; and a catch counts at once, while the naming still goes on
ru = nuzlocke.Rules(os_.path.join(tempfile.mkdtemp(), "n.json")); ru.armed = True; host.R.rules, host.R.wild, host.R.trainer = ru, False, False; host._place = lambda: "Hano Beach"; host.fight.state = lambda: dict(foes=[dict(name="Sandygast")], mine=[], message=None, menu="command"); host.G.mon = lambda b: None
host._note_wild(["I’ve never seen this Pokémon! Zzt!", "Go! Volta!"]); assert host.R.wild and not host.R.trainer
host.R.wild = False; host._note_wild(["Gotcha!", "Sandygast was caught!", "Volta gained 215 Exp. Points!"]); assert ru.places["Hano Beach"]["end"] == "caught"; host._note_wild(["Sandygast was caught!"], True); assert len(ru.places) == 1; host.R.rules = None
print("two trainers ok")
# only "Gotcha!" was seen: the place is written as caught at once, whether or not the battle was known from its start
for known in (True, False):
    ru = nuzlocke.Rules(os_.path.join(tempfile.mkdtemp(), "n.json")); ru.armed = True; host.R.rules, host.R.wild, host.R.trainer, host.R.facing = ru, known, False, "Scraggy"; host._place = lambda: "Route 16"; host.pcbox.boxed = lambda: []; host.G.party = lambda: []
    if known: ru.meet("Route 16", "Scraggy", 5, 3, 559)
    host._note_wild(["Herta used a Dusk Ball.", "Gotcha!", "Truffle gained 333 Exp. Points!"], True); assert ru.places["Route 16"]["end"] == "caught" and ru.places["Route 16"]["species"] == "Scraggy", (known, ru.places)
host.R.rules = host.R.facing = None
print("gotcha ok")
# the arrow on an orange carpet (colours measured in the recording of 12-23 18:01): "Maybe later" and "No" reached at the first press, "Yes" at none
from PIL import Image as Im, ImageDraw as Dr
def carpet(ground, want):
    st = dict(at=0, got=None, n=0); names = ["For sure!", "Maybe later", "Who are you?"]; ys = [100, 120, 140]
    def screens():
        im = Im.new("RGB", (400, 240), ground); d = Dr.Draw(im); d.rectangle((280, 88, 390, 152), fill=(208, 240, 224)); y = ys[st["at"]]; d.polygon([(266, y - 7), (284, y), (266, y + 7)], fill=(240, 130, 130)); d.polygon([(268, y), (280, y), (268, y + 5)], fill=(214, 30, 52)); return im, None
    def press(b, h=0): st.update(at=(st["at"] + 1) % 3, n=st["n"] + 1) if b == "DOWN" else st.update(got=st["at"])
    host.boot.screens = screens; host.boot.press = press; ui.scan = lambda *a, **k: [dict(text=t, x=290, y=y, w=60, h=16, screen="top") for t, y in zip(names, ys)]; host.R.options = names; host.time = type("T", (), dict(time=staticmethod(lambda: 0), sleep=staticmethod(lambda x: None)))
    assert host._pick(want) and st["got"] == want and st["n"] == want, (ground, want, st)
for ground in ((212, 84, 24), (224, 88, 28), (60, 120, 60), (200, 40, 45), (240, 235, 220)):
    for want in range(3): carpet(ground, want)
# a list that shows four of its six: the arrow stops at the third row and the words roll on under it
def rolling(want, opts=("Normal Z-Noodles", "Large Z-Noodles", "Extra-Large Z-Noodles", "Zumongous Z-Noodles", "Half a bowl", "No thanks"), lost=(), ground=(60, 120, 60)):
    st = dict(at=0, top=0, got=None, n=0); ys = [65, 85, 105, 125]
    def screens():
        im = Im.new("RGB", (400, 240), ground); d = Dr.Draw(im); d.rectangle((280, 55, 390, 135), fill=(208, 240, 224)); y = ys[st["at"] - st["top"]]; d.polygon([(256, y - 7), (274, y), (256, y + 7)], fill=(240, 130, 130)); d.polygon([(258, y), (270, y), (258, y + 5)], fill=(214, 30, 52)); return im, None
    def press(b, h=0):
        st["n"] += 1
        if b == "A": st["got"] = opts[st["at"]]; return
        if st["n"] in lost: return
        st["at"] = (st["at"] + 1) % len(opts); st["top"] = 0 if st["at"] == 0 else min(max(st["top"], st["at"] - 2), len(opts) - 4)
    host.boot.screens = screens; host.boot.press = press; ui.scan = lambda *a, **k: [dict(text=t, x=300, y=y, w=90, h=16, screen="top") for t, y in zip(opts[st["top"]:st["top"] + 4], ys)] + [dict(text="$ 351,652", x=344, y=14, w=60, h=16, screen="top")]
    host.G.windows = lambda *a, **k: [["What will it be?"], list(opts[st["top"]:st["top"] + 4])]; host.time = type("T", (), dict(time=staticmethod(lambda: 0), sleep=staticmethod(lambda x: None))); r = host.choose(want); return r["outcome"], st["got"]
for lost in ((), (2,), (1, 4)):
    for want in ("Normal Z-Noodles", "Large Z-Noodles", "Extra-Large Z-Noodles", "Zumongous Z-Noodles", "Half a bowl", "No thanks"): assert rolling(want, lost=lost) == ("chosen", want), (want, lost, rolling(want, lost=lost))
    assert rolling(3, lost=lost) == ("chosen", "Zumongous Z-Noodles")
assert rolling("Pizza") == ("no_such_option", None), rolling("Pizza")
print("rolling list ok")
print("arrow on a carpet ok")

# the question about a catch stands as a caption, with its answers on the lower screen, once they are up (12-23: Relic, Castello, Arachne)
il3.reload(host); clock[0] = 0.0; host.time = type("T", (), dict(time=staticmethod(lambda: clock[0]), sleep=staticmethod(lambda x: clock.__setitem__(0, clock[0] + x)))); told = dict(n=0, a=0)
def foot(*a, sure=False, **k):
    clock[0] += .05; told["n"] += 1; words = "Where do you want to send Arachne to?"[:4 * told["n"] + 8]; top = [dict(text=words, x=48, y=198, screen="top", w=200, h=16)]
    return top + ([dict(text=t, x=159, y=57 + 40 * i, screen="bottom", w=99, h=9) for i, t in enumerate(["Add to your party", "Send to a Box", "See Arachne’s summary"])] if told["n"] > 14 and sure else [])
ui.scan = foot; host.boot.press = lambda b, h=0: told.__setitem__("a", told["a"] + 1)
log = []; r = host._captions(log); assert r and r["outcome"] == "question" and "Send to a Box" in r["text"] and told["a"] == 0 and log == ["Where do you want to send Arachne to?"], (r, told, log)
said = ["Alola!", "Alola!", "Are you coming?", "Are you coming?", "Are you coming?", "The Alola", "The Alola", "", "", "", ""]; told["a"] = 0
ui.scan = lambda *a, **k: [dict(text=said[min(told["a"] + told.get("k", 0), 10)], x=48, y=198, screen="top", w=200, h=16)] if said[min(told["a"], 10)] else []
log = []; assert host._captions(log) is None and log == ["Alola!", "Are you coming?", "The Alola"], (log, told)      # a question to nobody, and a title without a stop, are read on
told.update(n=0, a=0)      # and the one about a new move outside a battle (12-24: declined three times, and A went back into the list each time)
ui.scan = lambda *a, sure=False, **k: (told.__setitem__("n", told["n"] + 1), [dict(text="Should an old move be forgotten and", x=6, y=200, screen="top", w=200, h=16), dict(text="replaced with Venom Drench?", x=6, y=220, screen="top", w=200, h=16)] + ([dict(text=t, x=159, y=90 + 60 * i, screen="bottom", w=99, h=9) for i, t in enumerate(["Forget an old move", "Keep old moves!"])] if told["n"] > 6 and sure else []))[1]
r = host._captions([]); assert r and r["outcome"] == "question" and "Keep old moves!" in r["text"] and told["a"] == 0, (r, told)
print("caption question ok")
host.G.actors = lambda p: [(8, (2260., 0., 5720.)), (9, (3000., 0., 5000.))]; r = host._in_the_way(dict(outcome="blocked", pos=[2253., -54., 5715.])); assert r["people_right_here"] == [8]; assert "people_right_here" not in host._in_the_way(dict(outcome="arrived", pos=[2253., -54., 5715.]))
print("in the way ok")

# the name keyboard comes up a while after the Yes; the Yes and No stay readable behind it (12-23: Kepler)
il3.reload(host); clock[0] = 0.0; host.time = type("T", (), dict(time=staticmethod(lambda: clock[0]), sleep=staticmethod(lambda x: clock.__setitem__(0, clock[0] + x)))); host.R.rules = None; keys = []; host._both_picture = lambda: Im.new("RGB", (8, 8)); up = [2.0]
ui.scan = lambda *a, **k: [dict(text="Grimer’s nickname?", x=6, y=217, screen="top"), dict(text="Yes", x=159, y=90, screen="bottom"), dict(text="No", x=159, y=150, screen="bottom")] + ([dict(text=c, x=9, y=110, screen="bottom") for c in ["1", "1", "Delete", "OK", *"QWERTYUIOPASDFGHJKLZXCVBNM"]] if clock[0] >= up[0] else []); ui.tap = lambda x, y: keys.append(clock[0])
r = host.type_name("Opal"); assert r["outcome"] == "typed" and len(keys) == 5 and keys[0] > 2.0, (r, keys)
up[0] = 0; r = host.type_name("Opal"); assert r["outcome"] == "typed", r
up[0] = 1e9; assert host.type_name("Opal")["outcome"] == "no_name_keyboard" and len(keys) == 10
asked = dict(yes=0); kb = [dict(text=c, x=9, y=110, screen="bottom") for c in "QWERTYUIOPASDFGHJKLZXCVBNM"]; keys.clear()      # called while the question is still open (12-23: Bobbin, 70 s)
ui.scan = lambda *a, **k: [dict(text="Would you like to give\nTogedemaru a nickname?" if not asked["yes"] else "Togedemaru’s nickname?", x=48, y=198, screen="top"), dict(text="Yes", x=159, y=90, screen="bottom")] + (kb if asked["yes"] else []); ui.tap = lambda x, y: asked.update(yes=1) if (x, y) == (159, 90) else keys.append(1)
assert host.type_name("Bobbin")["outcome"] == "typed" and asked["yes"] and len(keys) == 7, (asked, keys)
print("late keyboard ok")
# the Ultra Wormhole is flown at the real speed: slower while the game listens to the motion sensors, and back again even after a swap of the tools in between
def pace(ticks, speed=3.): p = host.Pace(450); assert p.presses == 70; return [p.step(t, speed) for t in ticks]
assert pace([5, 5, 5, 5, 5]) == [None] * 5 and pace([5, 5, 6, 7, 7, 8, 8, 8, 8, 8]) == [None, None, "minus", None, None, None, None, None, "plus", None], pace([5, 5, 6, 7, 7, 8, 8, 8, 8, 8])
assert pace([5, 5, 5, 5], 1.) == [None, None, "plus", None] and pace([5, 6, 7, None, None, 8, 8, 8, 8], 1.) == [None, "minus", None, None, None, None, None, None, "plus"], pace([5, 5, 5, 5], 1.)
p = host.Pace(450); sent = []; p.press = lambda way, n: sent.append((way, n)); t = [0]
def fly(n): [(t.__setitem__(0, t[0] + 1), p.act(t[0], 1.)) for _ in range(n)]
p.think(False); p.think(True); assert sent == []      # on foot nothing changes
p.think(False); fly(3); p.think(True); fly(2); p.think(False); fly(2); p.think(True); p.think(True); [p.act(t[0], .1) for _ in range(4)]; p.think(False); assert sent == [("minus", 70), ("minus", 18), ("plus", 18), ("minus", 18), ("plus", 88)], sent
sent.clear(); p.think(True); fly(2); p.think(False); assert sent == [("minus", 88), ("plus", 18)], sent      # the flight begins while it thinks
sent.clear(); p.slow, p.held = True, True; host.R.pace = p; host._in_flight("see", lambda: sent.append("look"))(); host._in_flight("tilt", lambda x: sent.append("tilt"))(1)
try: host._in_flight("stick", lambda: 1 / 0)()
except ZeroDivisionError: pass
assert sent == ["look", ("plus", 18), "tilt", ("minus", 18), ("plus", 18), ("minus", 18)], sent; host.R.pace = None      # time passes for what acts, not for a look, and stands still after an error too
print("pace ok")
