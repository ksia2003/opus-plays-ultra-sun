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
    boot.screens, boot.press = screens, press; ui.scan = lambda *a: [dict(text=o, x=332, y=Y(i), screen="top", w=80, h=16) for i, o in enumerate(options)]
    G.windows = lambda *a: [["Buy more?"], options]; host.g = type("g", (), dict(choose=staticmethod(old))); r = host.choose(want); return r["outcome"], st["chosen"], st["old"]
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
