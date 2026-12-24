"""People and items on the map, read from a made-up memory laid out like Ultra Sun's."""
import os, struct
os.environ["GEN7_TITLE"] = "0x00040000001B5000"
import boot
boot.procs = lambda: None                    # no emulator here
import game as G
WINDOWS, SPAN = G.windows, G._span
A = G.A; mem = {}
def put(a, fmt, *v):
    for k, b in enumerate(struct.pack("<" + fmt, *v)): mem[a + k] = b
G.rd = lambda a, n: bytes(mem.get(a + k, 0) for k in range(n))
def person(i, x, y, z, there=1, shown=1.0): b = A.ACTORS + i * A.ACTOR_SIZE; put(b - 0xC, "I", 0x308B0000 * there); put(b, "3f", x, y, z); put(b + 0x30, "f", shown)
person(0, 3858, 4, 2839); person(4, 2383, 4, 2479); person(5, 3780, 49, 1611); person(6, 3602, 4, 3017, shown=0); person(7, 500, 4, 500, there=0); person(8, 1889, 900, 1595)
assert [i for i, _ in G.actors((2000, 4, 2000))] == [0, 4, 5], G.actors((2000, 4, 2000))      # not the hidden one, the empty place, or another floor

A.THINGS = (0x7B2848, 0x30380000, 0x1000)
def thing(n, x, z, there=1, model=0x1D, rec=True):
    a, r = 0x30380100 + 0x100 * n, 0x31A80000 + 0x40 * n; put(a, "I", 0x7B2848); put(a + 0x10, "I3f", there, x, 0, z); put(a + 0x4C, "I", r)
    if rec: put(r + 4, "3f", x, 0, z); put(r + 0x30, "I", model)
thing(0, 100, 200, model=0x65); thing(1, 300, 400, rec=False); thing(2, 500, 600, there=0); thing(3, 700, 800)
assert G.items() == [(3, (700.0, 0.0, 800.0))], G.items()      # not a door, one that cannot be read, or one already taken; the id counts them all
assert 0x1E in G.BALL and 0x27 not in G.BALL      # the yellow ball of a machine is an item; a Totem Sticker is found by looking
A.DOORS = 0x300008B4; put(A.ZONE, "H", 62); p = 0x31A89F64; put(A.DOORS, "I", p)
def doors(*parts):
    """One part for each zone drawn together, the way the game keeps them: a count, the doors, and boxes behind them."""
    at = 8 + 4 * len(parts); ends = [at]
    for q in parts:
        put(p + at, "I", len(q))
        for k, (own, a, stand, to, kind) in enumerate(q): put(p + at + 4 + 0x58 * k, "I3f4f3I2I2HI3f", 3, *a, 0, 0, 0, 1, 0, 0, 0, 0, 0, own, to, kind, *stand)
        at += 4 + 0x58 * len(q) + 0x1C * len(q); ends.append(at)
    put(p, "2H", 0x4D45, len(parts)); put(p + 4, f"{len(ends)}I", *ends)
exit_, front = (62, (3823, 2, 3292), (3823, 2, 3142), 0, 8), (62, (3750, 45, 1519), (3750, 45, 1594), 55, 1)
doors([exit_, front]); d = G.doors(); assert [(x["id"], x["press"], x["at"][0], x["stand"][2]) for x in d] == [(0, False, 3823.0, 3142.0), (1, True, 3750.0, 1594.0)] and "Trainers" in d[1]["to"], d
doors([(12, (1, 2, 3), (4, 5, 6), 0, 1)], [], [exit_]); d = G.doors(); assert [x["id"] for x in d] == [0, 1] and d[1]["at"][0] == 3823, d      # out of doors
put(A.DOORS, "I", 0); put(A.DOORS + 0x100, "I", p); assert len(G.doors()) == 2 and G._door_at[0] == A.DOORS + 0x100                      # the list has moved a little
put(A.ZONE, "H", 7); assert G.doors() == []                                                         # the list of another map

# ground seen before joins two streets when the piece between them is not loaded
np = G.np
def mesh(x0, x1, z0, z1, y=0.0):
    v = np.array([[[x0, y, z0, 1], [x0, y, z1, 1], [x1, y, z0, 1]], [[x1, y, z0, 1], [x0, y, z1, 1], [x1, y, z1, 1]]], "<f4"); r = np.zeros(2, G.TRI); r["v"] = v; r["n"][:, 1] = 1; r["a"] = (1, 1)
    return G.MESH + struct.pack("<I", 2) + r.tobytes()
wall = np.zeros(1, G.TRI); wall["v"] = [[[2000, 0, 0, 1], [2000, 200, 0, 1], [2000, 0, 600, 1]]]; wall["n"][:, 0] = 1; wall = G.MESH + struct.pack("<I", 1) + wall.tobytes()
south, west, north = mesh(0, 3500, 2300, 2600), mesh(0, 300, 200, 2400), mesh(0, 3500, 0, 300)
now, before = G.Ground(south + north), G.Ground(west + north + wall); a, b = np.array([2500., 0, 2450.]), np.array([1700., 0, 150.])
assert now.path(a, b, pad=300)[1] is False; both = now.with_memory(before.parts, a, near=500); pts, ok = both.path(a, b, pad=2300); assert ok and min(q[0] for q in pts) < 400, pts
assert len(both.segs) > len(now.segs) and now.with_memory(before.parts, np.array([1000., 0, 450.]), near=9000) is None and now.with_memory(now.parts, a) is None      # nothing remembered is trusted close by

# a room left behind lies in memory still: its walls count only as long as there is a way with them; floors one above the other have each their own walls
def upright(x0, z0, x1, z1, y0, y1):
    t = np.zeros(2, G.TRI); t["v"] = [[[x0, y0, z0, 1], [x1, y0, z1, 1], [x0, y1, z0, 1]], [[x1, y0, z1, 1], [x1, y1, z1, 1], [x0, y1, z0, 1]]]; t["n"][:, 0] = 1; t["a"] = (0xFFFFFFFF, 0); return G.MESH + struct.pack("<I", 2) + t.tobytes()
floor, own, left = mesh(0, 2000, 0, 1200), upright(1500, 0, 1500, 300, -100, 600), upright(1000, 0, 1000, 1200, -400, 800); a, b = np.array([200., 0, 600.]), np.array([1800., 0, 600.])
g = G.Ground(floor + own + left); assert not g.path(a, b)[1] and g.this_room().path(a, b)[1] and len(g.this_room().segs) < len(g.segs) and G.Ground(floor + own).this_room() is None
g = G.Ground(floor + own + upright(1000, 0, 1000, 1200, -100, 600)); assert g.this_room() is None and not g.path(a, b)[1]      # a wall of this room stays one
g = G.Ground(mesh(0, 2000, 0, 1200, y=300.) + floor + upright(1000, 0, 1000, 1200, 0, 120)); assert g.path(a + (0, 300, 0), b + (0, 300, 0))[1] and not g.path(a, b)[1]      # above the wall, and before it

# a snag the plan does not show is walked round; one we cannot get past, or the goal itself, is reported as before
class Walk(G.Game):
    def __init__(self, rock, end=None): self.known = {}; self.map = (); self.foot = None; self.at = np.array([200., 0, 200.]); self.rock = rock; self.tries = 0; self.ground = G.Ground(mesh(0, 2000, 0, 1200))
    def refresh(self): return self
    def follow(self, pts, tmax=40):
        self.tries += 1
        for w in pts[1:]:
            w = np.array(w); d = w - self.at; n = np.hypot(d[0], d[2]) or 1
            for k in range(int(n // 10) + 1):
                p = self.at + d / n * min(10, n); self.aim = (d[0] / n, d[2] / n)
                if any(np.hypot(p[0] - r[0], p[2] - r[1]) < r[2] for r in self.rock): return "blocked"
                self.at = p; d = w - self.at; n = np.hypot(d[0], d[2]) or 1
        return "arrived"
def walk(rock, to=(1800, 200)):
    w = Walk(rock); G.pos = lambda: w.at.copy(); G.actors = lambda p=None: []; r = w.go(*to); return r["outcome"], w.tries
assert walk([]) == ("arrived", 1) and walk([(1000, 200, 60)])[0] == "arrived" and walk([(1000, 200, 60)])[1] in (3, 5, 7), walk([(1000, 200, 60)])
# where we were held up once, the next walk goes round at once; with no other way it is tried again as before; another way of travelling does not count it
w = Walk([]); w.ground = G.Ground(floor + own + left); G.pos = lambda: w.at.copy(); G.actors = lambda p=None: []; assert w.go(1800, 600)["outcome"] == "arrived"
w = Walk([]); w.ground = G.Ground(floor + mesh(1500, 2000, 0, 1200, y=300.)); w.at = np.array([200., 300., 600.]); G.pos = lambda: w.at.copy(); r = w.go(1800, 600); assert r["outcome"] == "arrived", r      # the floor meant is the one we can get to
g = G.Ground(floor + upright(990, 0, 990, 1200, 0, 200)); assert not g.path(a, b, least=.35)[1] and G.Ground(floor + upright(990, 0, 990, 550, 0, 200) + upright(990, 610, 990, 1200, 0, 200)).path(a, b, least=.35)[1]      # narrow is a gap, not a wall
w = Walk([(1000, 200, 60)]); G.pos = lambda: w.at.copy(); G.actors = lambda p=None: []; zn = G.zone_number; G.zone_number = lambda: 7; assert w.go(1800, 200)["outcome"] == "arrived" and w.tries > 1 and w.held_up
w.tries = 0; r = w.go(200, 200); assert r["outcome"] == "arrived" and w.tries == 1, (r, w.tries)
w.tries = 0; w.run = False; r = w.go(1800, 200); assert w.tries > 1, w.tries
w = Walk([(1000, y, 80) for y in range(0, 1300, 60)]); G.pos = lambda: w.at.copy(); assert w.go(1800, 200)["outcome"] == "blocked" and w.go(1800, 200)["outcome"] == "blocked"
import tempfile; G.WALKS = tempfile.mkdtemp(); assert w.go(1800, 200)["outcome"] == "blocked"; kept = [np.load(os.path.join(G.WALKS, f)) for f in os.listdir(G.WALKS)]      # a walk that failed can be walked again offline
assert len(kept) == 1 and len(kept[0]["floor"]) and kept[0]["goal"][0] == 1800 and len(kept[0]["snags"]) and len(kept[0]["way"]), kept
G.WALKS = "/nowhere"
w = Walk([(1000, y, 60) for y in range(-40, 900, 40)]); G.pos = lambda: w.at.copy(); runs = [w.go(1800, 200)["outcome"] for _ in range(6)]; assert runs[-1] == "arrived" and "blocked" in runs, runs      # a long wall that is not on the plan: its end is found, piece by piece
G.zone_number = zn
# a gap narrower than we like is still a way, when there is no other
def gap(width):
    a, b = 600 - width / 2, 600 + width / 2; walls = np.zeros(4, G.TRI); walls["v"] = [[[1000, 0, z0, 1], [1000, 200, z0, 1], [1000, 0, z1, 1]] for z0, z1 in ((-50, a), (b, 1250))] + [[[1000, 200, z0, 1], [1000, 200, z1, 1], [1000, 0, z1, 1]] for z0, z1 in ((-50, a), (b, 1250))]; walls["n"][:, 0] = 1
    w = Walk([]); w.ground = G.Ground(mesh(0, 2000, 0, 1200) + G.MESH + struct.pack("<I", 4) + walls.tobytes()); w.at = np.array([200., 0, 600.]); G.pos = lambda: w.at.copy(); return w.go(1800, 600)["outcome"]
assert [gap(x) for x in (200, 100, 60, 45, 8)] == ["arrived"] * 4 + ["closest_reachable"], [gap(x) for x in (200, 100, 60, 45, 8)]
# a door one walks into on the straight way is passed at a distance; when it is the only way, or the goal, it is walked through
real_doors = G.doors
def past(at, to=(1800, 200), press=False, ground=None):
    G.doors = lambda: [dict(id=0, press=press, at=at)]; w = Walk([]); w.ground = ground or w.ground; G.pos = lambda: w.at.copy(); G.actors = lambda p=None: []; near = [9e9]; step = w.follow
    def follow(pts, tmax=40):
        for u, v in zip(pts, pts[1:]): near[0] = min(near[0], *(np.hypot(u[0] + (v[0] - u[0]) * t - at[0], u[2] + (v[2] - u[2]) * t - at[2]) for t in np.linspace(0, 1, 60)))
        return step(pts, tmax)
    w.follow = follow; r = w.go(*to); return r["outcome"], near[0]
o, d = past((1000., 0., 200.)); assert o == "arrived" and d > 60, (o, d)
o, d = past((1000., 0., 200.), press=True); assert o == "arrived" and d < 60, (o, d)
o, d = past((1700., 0., 200.)); assert o == "arrived", (o, d)
o, d = past((300., 0., 260.), to=(700, 330)); assert o == "arrived" and d > 60, (o, d)      # the door we have just come in by
o, d = past((1000., 0., 200.), ground=G.Ground(mesh(0, 2000, 140, 260))); assert o == "arrived" and d < 60, (o, d)
G.doors = real_doors
class Met(Walk):
    def follow(self, pts, tmax=40): r = super().follow(pts, tmax); return "message_opened" if self.tries == 2 else r      # someone speaks to us as we step back
w = Met([(1000, 200, 60)]); G.pos = lambda: w.at.copy(); assert w.go(1800, 200)["outcome"] == "message_opened"
assert walk([(1000, y, 80) for y in range(0, 1300, 60)])[0] == "blocked" and walk([(1800, 200, 100)]) == ("blocked", 1)
n = walk([(1000, y, 80) for y in range(0, 1300, 60)])[1]; assert n <= 7, n

# through a door: what is up when we get there decides, and A is pressed only at a door that wants it
put(A.ZONE, "H", 62); doors([exit_, front]); G._door_at[0] = None; put(A.DOORS, "I", p); clock = [0.0]; W = dict()
G.time = type("T", (), dict(time=staticmethod(lambda: clock[0]), sleep=staticmethod(lambda x: clock.__setitem__(0, clock[0] + max(x, .01)))))
G.windows = lambda *a, **k: W["win"]; G.pos = lambda: G.np.array(W["pos"], float); G.CAM.read = lambda: None if W["cam"] == 0 else 1; G.CAM.get = lambda *a: 1 if W["cam"] else None
def press(b, h=0): W["a"] += 1; W["pos"] = (2900, 6, 2700) if W["opens"] and W["a"] >= W["opens"] else W["pos"]
G.press = press; g = G.Game.__new__(G.Game); g.foot = None
def go(x, z, y=None): W["pos"] = (x, y, z); return dict(outcome="arrived", left=5, legs=1)
def follow(pts, tmax=0): W["win"] = [["Hey!"]] if W["talk"] else []; W["pos"] = W["walks"] or W["pos"]; return "arrived"
g.go, g.follow = go, follow
def enter(i, **k): W.clear(); W.update(win=[], pos=(3800, 4, 1900), cam=1, a=0, opens=0, talk=False, walks=None); W.update(k); return g.enter(i)["outcome"], W["a"]
assert enter(1, opens=1) == ("new_area", 1) and enter(1, opens=3) == ("new_area", 3) and enter(1) == ("door_did_not_open", 3)
assert enter(1, talk=True) == ("message_opened", 0) and enter(0, walks=(24398, -996, 20784)) == ("new_area", 0) and enter(0) == ("door_did_not_open", 3) and enter(0, opens=1) == ("new_area", 1) and enter(9)[0] == "no_such_door"
print("map ok")
# talking to somebody who keeps moving: gone after, not spoken to where they were; one who stands is tried twice, as before
import math as m_
def chat(step, reach=130, tries=60):
    st = dict(t=0.0, me=np.array([0., 0., 0.]), n=0); at = lambda: np.array([900. + step * (1 - abs(1 - (st["t"] / 2.5) % 2)), 0., 0.])
    class T: time = staticmethod(lambda: st["t"]); sleep = staticmethod(lambda x: st.__setitem__("t", st["t"] + x))
    g = object.__new__(G.Game); old = G.time, G.actors, G.pos, G.press
    def go(x, z, y=None, skip=None): st["t"] += 2; st["me"] = np.array([x - 60., 0., z]); return dict(outcome="arrived")
    def follow(path, tmax=3): st["t"] += min(tmax, .5); d = path[1] - st["me"]; n = np.linalg.norm(d); st["me"] = st["me"] + d * min(1, max(0, n - 60) / n) if n else st["me"]
    def press(b, h=0): st["n"] += 1; st["heard"] = np.linalg.norm(at() - st["me"]) < reach
    g.go, g.follow, g.dialog = go, follow, lambda: ["Hi!"] if st.get("heard") else []; G.time, G.actors, G.pos, G.press = T, lambda: [(7, at())], lambda: st["me"].copy(), press
    try: return g.talk(7)["outcome"], st["n"]
    finally: G.time, G.actors, G.pos, G.press = old
assert chat(0) == ("talking", 1) and chat(0, reach=-1) == ("no_reply", 2), (chat(0), chat(0, reach=-1))
assert chat(500)[0] == "talking" and chat(1200)[0] == "talking", (chat(500), chat(1200))
print("moving people ok")
# windows: only where they have stood before is read, everything when it must be sure; a new place is learned
blocks = {0x329E: [(0x329E0100, "Hello")]}; reads = []
def span(lo, hi): reads.append((lo, hi)); return sorted(w for ws in blocks.values() for w in ws if lo <= w[0] < hi)
G.windows, G._span = WINDOWS, span; G._whole[0] = G.time.time(); assert G.windows() == [["Hello"]] and all(hi - lo < 1 << 20 for lo, hi in reads), reads
blocks[0x3277] = [(0x32770100, "Yes"), (0x32770900, "No")]; assert G.windows() == [["Hello"]]
assert ["Yes", "No"] in G.windows(sure=True) and 0x3277 in G.SEEN and ["Yes", "No"] in G.windows(); blocks.clear(); assert G.windows() == []
G._whole[0] -= 5; reads.clear(); G.windows(); assert reads == [(0x32000000, 0x33000000)], reads
print("windows ok")
# on a long way B is held, and let go for the last steps
W2 = dict(p=np.array([0., 5., 0.])); held = []; g = object.__new__(G.Game); g.foot = None; g.place = None
G.pos = lambda: W2["p"].copy(); G.CAM.read = lambda: np.eye(3, 4); G.windows = lambda *a, **k: []; G.banner = lambda *a: None
def walk(btn=(), touch=None, cp=None): held.append((tuple(btn), W2["p"][0])); W2["p"] = W2["p"] + np.array([40. if btn else 20., 0, 0]) * bool(cp)
G.inp = walk; assert g.follow([(0, 0, 0), (1000, 0, 0)], 60) == "arrived" and held[0][0] == ("B",) and all(not b for b, x in held if x > 760), held[:3] + held[-3:]
W2["p"] = np.array([0., 5., 0.]); held.clear(); g.run = False; g.follow([(0, 0, 0), (1000, 0, 0)], 60); assert not any(b for b, _ in held)
print("running ok")
# running fast is not a new place; being somewhere else from one look to the next is
W2["p"] = np.array([0., 5., 0.]); g.run = True; g.foot = None; step = [180.]
def dash(btn=(), touch=None, cp=None):
    if cp: W2["p"] = W2["p"] + np.array([min(step[0], max(12., 3000 - W2["p"][0])), 0, 0])
G.inp = dash; assert g.follow([(0, 0, 0), (3000, 0, 0)], 60) == "arrived", W2
W2["p"] = np.array([0., 5., 0.]); g.foot = None; step[0] = 1500.; assert g.follow([(0, 0, 0), (9000, 0, 0)], 60) == "new_area"
# through a door into a room close by on the map; a long stride over a border between two zones is still walking
def slip(to, z1, y=5.):
    W2["p"] = np.array([0., 5., 0.]); g.foot = None; n = [0]; zs = [7]; old = G.zone_number; G.zone_number = lambda: zs[0]
    def inp(btn=(), touch=None, cp=None):
        if not cp: return
        n[0] += 1; W2["p"] = W2["p"] + np.array([30., 0, 0]) if n[0] != 5 else np.array([to[0], y, to[1]])
        if n[0] == 5: zs[0] = z1
    G.inp = inp; r = g.follow([(0, 0, 0), (900, 0, 0)], 60); G.zone_number = old; return r
assert slip((-300., 400.), 8) == "new_area" and slip((-300., 400.), 7, 245.) == "new_area" and slip((330., 0.), 8) == "arrived" and slip((330., 10.), 7) == "arrived", [slip((-300., 400.), 8), slip((-300., 400.), 7, 245.), slip((330., 0.), 8), slip((330., 10.), 7)]
print("fast running ok")
# a wild battle on the way to somebody: from then on nothing is pressed and nothing is steered (12-23: Sweet Scent chosen by talk())
def ambush():
    st = dict(t=0.0, a=0, me=np.array([100., 5., 100.])); old = G.time, G.actors, G.pos, G.press, G.CAM.read, G.CAM.get, G.windows, G.inp; sticks = []
    class T: time = staticmethod(lambda: st["t"]); sleep = staticmethod(lambda x: st.__setitem__("t", st["t"] + x))
    g = object.__new__(G.Game); g.foot = None; g.place = None; g.looks = 0; g.dialog = lambda: []
    def go(x, z, y=None, skip=None): st["me"] = np.zeros(3); return dict(outcome="blocked", left=900)
    g.go = go; G.time, G.actors, G.pos = T, lambda *a: [(10, np.array([900., 5., 100.]))], lambda: st["me"].copy(); G.press = lambda b, h=0: st.__setitem__("a", st["a"] + 1)
    G.CAM.read = G.CAM.get = lambda *a: np.eye(3, 4); G.windows = lambda *a, **k: []; G.inp = lambda btn=(), touch=None, cp=None: cp and sticks.append(cp)      # a camera can be found in a battle too
    try: r = g.talk(10); return r["outcome"], st["a"], len(sticks)
    finally: G.time, G.actors, G.pos, G.press, G.CAM.read, G.CAM.get, G.windows, G.inp = old
assert ambush() == ("scene_started", 0, 0), ambush()
print("ambush ok")
