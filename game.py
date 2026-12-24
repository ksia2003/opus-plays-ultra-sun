"""Pokemon Sun on Azahar: observation and control. Runs on the PC next to the emulator (addresses are for Sun USA)."""
import heapq, json, math, os, re, struct, sys
from boot import time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from boot import rd, rq, inp, press, shot, procs, perf
from ui import text_at
from addr import A

np.seterr(all="ignore")
LO, HI = 0x30000000, 0x34800000
POS, PARTY, ACTORS, ACTOR_SIZE = A.POS, A.PARTY, A.ACTORS, A.ACTOR_SIZE
MESH = struct.pack("<I", 0x14120500)
TRI = np.dtype([("v", "<f4", (3, 4)), ("n", "<f4", 4), ("a", "<u4", 2)])
FOV = 1 / math.tan(math.radians(35) / 2)
WALKS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "walks")
CELL, RADIUS, LEVELS = 30.0, 42.0, 4          # grid pitch, clearance kept from walls, floors told apart above one spot
JUNK = re.compile(r"^[\s０-９0-9あ：:／/+—l\n]*$")


def attach():
    for pid, title, _ in procs() or []:
        if int(title, 16) >> 32 == 0x00040000:
            rq(4, struct.pack("<2I", 1, pid)); return title
    raise RuntimeError("no game running")


def heap(lo=LO, hi=HI):
    return b"".join(rd(a, 1 << 20) or bytes(1 << 20) for a in range(lo, hi, 1 << 20))


def pos():
    return np.array(struct.unpack("<3f", rd(POS, 12)), float)


# ---------------------------------------------------------------- camera
def _valid(m):
    return (np.isfinite(m).all() and np.abs(m[:, :3] @ m[:, :3].T - np.eye(3)).max() < 2e-3
            and abs(m[0, 1]) < 1e-3 and 100 < np.abs(m[:, 3]).max() < 1e5)


def project(m, p):
    v = m @ np.array([*p, 1.0])
    return None if v[2] > -1 else (200 + FOV * 120 * v[0] / -v[2], 120 - FOV * 120 * v[1] / -v[2], -v[2])


class Camera:
    addr = None

    def read(self):
        if not self.addr: return None
        m = np.frombuffer(rd(self.addr, 48), dtype="<f4").reshape(3, 4).astype(float)
        q = _valid(m) and project(m, pos())
        return m if q and -20 < q[0] < 420 and -20 < q[1] < 262 and q[2] < 6000 else None

    def get(self, data=None):
        m = self.read()
        if m is not None: return m
        p = pos(); v = np.frombuffer(data or heap(0x30000000, 0x31000000), dtype="<f4"); n = len(v) - 12; f = v[:n]
        k = (abs(v[1:n+1]) < 1e-3) & (abs(f*f + v[2:n+2]**2 - 1) < 1e-3) & (v[5:n+5] > .3) & (v[5:n+5] < .9999)
        best = None
        for i in np.where(k)[0]:
            m = v[i:i+12].reshape(3, 4).astype(float); q = _valid(m) and project(m, p)
            if q and 0 < q[0] < 400 and 20 < q[1] < 240 and 100 < q[2] < 6000:
                s = abs(q[0] - 200) + abs(q[1] - 150)
                if best is None or s < best[0]: best = (s, LO + 4 * int(i), m)
        self.addr = best and best[1]
        return best and best[2]


CAM = Camera()


# ---------------------------------------------------------------- text on screen
def lines(data=None):
    """Every text line a UI pane is showing. A live pane points at its own string 0x140 bytes further on."""
    data = data or heap(); u = np.frombuffer(data, dtype="<u4"); ad = np.arange(len(u), dtype=np.uint32) * 4 + LO; out = []
    for i in np.where(u == ad + 0x140)[0]:
        t = text_at(data, int(i) * 4 + 0x140, 400)
        if t and not JUNK.match(t) and all(c in "\n’‘“”…é♂♀—–×·•" or 32 <= ord(c) < 0x180 for c in t): out.append((LO + int(i) * 4, t))
    return out


# ---------------------------------------------------------------- ground
class Ground:
    def __init__(self, data):
        self.floor, self.kind, segs, i = [], [], [], -1; self.parts = {}      # parts: each mesh by its own bytes, for the memory of ground seen before
        while (i := data.find(MESH, i + 1)) >= 0:
            n = struct.unpack_from("<I", data, i + 4)[0]
            if i % 4 or not 0 < n < 60000 or i + 8 + 72 * n > len(data): continue
            r = np.frombuffer(data[i+8:i+8+72*n], dtype=TRI)
            if not (r["v"][:, :, 3] == 1).all(): continue
            V = r["v"][:, :, :3].astype(float); up = r["n"][:, 1] > .5; a = r["a"][:, 0]; walk = up & (a < 0xFFFF)
            if walk.any() and (r["a"][walk, 1] != 0).any(): self.floor.append(V[walk]); self.kind.append(a[walk]); self.parts[hash(r.tobytes())] = (V[walk], a[walk], None)
            W = V[~up]
            if len(W) and not walk.any():
                y0, y1 = W[:, :, 1].min(1), W[:, :, 1].max(1); mine = [np.column_stack([W[:, a_, 0], W[:, a_, 2], W[:, b_, 0], W[:, b_, 2], y0, y1]) for a_, b_ in ((0, 1), (1, 2), (2, 0))]
                segs += mine; self.parts[hash(r.tobytes())] = (None, None, np.concatenate(mine))
        self.floor = np.concatenate(self.floor) if self.floor else np.zeros((0, 3, 3)); self.kind = np.concatenate(self.kind) if self.kind else np.zeros(0)
        s = np.concatenate(segs) if segs else np.zeros((0, 6)); self.segs = s[np.hypot(s[:, 0] - s[:, 2], s[:, 1] - s[:, 3]) > 1]

    def with_memory(self, known, p, near=2500):
        """This ground and what was seen of the same map before, or None when nothing would be added. The game keeps only the ground around us in memory.
        Close by, only what is there now counts: a gate may have gone since."""
        far = []
        for k, (f, kind, s) in known.items():
            if k in self.parts: continue
            x, z = (f[:, :, 0], f[:, :, 2]) if f is not None else (s[:, (0, 2)], s[:, (1, 3)])
            if math.hypot(max(x.min() - p[0], p[0] - x.max(), 0), max(z.min() - p[2], p[2] - z.max(), 0)) > near: far.append((f, kind, s))
        if not far: return None
        g = Ground.__new__(Ground); g.parts = self.parts; F, S = [a for a in far if a[0] is not None], [a[2] for a in far if a[2] is not None]
        g.floor = np.concatenate([self.floor] + [a[0] for a in F]); g.kind = np.concatenate([self.kind] + [a[1] for a in F])
        s = np.concatenate([self.segs] + S); g.segs = s[np.hypot(s[:, 0] - s[:, 2], s[:, 1] - s[:, 3]) > 1]; return g

    def this_room(self):
        """This ground without the walls of rooms left behind, or None when there are none. The game leaves the last rooms lying in its memory (12-24: the altar's walls stood across
        the ramp of Megalo Tower). The room we are in lies first there, and all walls of one map reach from the same depth to the same height."""
        mine = (self.segs[:, 4:6].round() == self.segs[0, 4:6].round()).all(1) if len(self.segs) else np.ones(0, bool)
        if mine.all(): return None
        g = Ground.__new__(Ground); g.parts, g.floor, g.kind, g.segs = self.parts, self.floor, self.kind, self.segs[mine]; return g

    def ray(self, m, px, py):
        """World point of the floor seen at a top-screen pixel."""
        R = m[:, :3]; C = -R.T @ m[:, 3]; w = R.T @ np.array([(px - 200) / (FOV * 120), (120 - py) / (FOV * 120), -1.0])
        a, e1, e2 = self.floor[:, 0], self.floor[:, 1] - self.floor[:, 0], self.floor[:, 2] - self.floor[:, 0]
        h = np.cross(w, e2); d = (e1 * h).sum(1); s = C - a; u = (s * h).sum(1) / d; q = np.cross(s, e1); v = (q @ w) / d; t = (e2 * q).sum(1) / d
        k = np.where((abs(d) > 1e-6) & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1))[0]
        return C + w * t[k].min() if len(k) else None

    def grid(self, p, q, actors=(), pad=1500):
        x0, x1 = min(p[0], q[0]) - pad, max(p[0], q[0]) + pad; z0, z1 = min(p[2], q[2]) - pad, max(p[2], q[2]) + pad
        nx, nz = int((x1 - x0) / CELL) + 1, int((z1 - z0) / CELL) + 1; H = np.full((nx, nz, LEVELS), np.nan)
        for t in self.floor:
            i0, i1 = max(0, int((t[:, 0].min() - x0) / CELL)), min(nx - 1, int((t[:, 0].max() - x0) / CELL) + 1)
            j0, j1 = max(0, int((t[:, 2].min() - z0) / CELL)), min(nz - 1, int((t[:, 2].max() - z0) / CELL) + 1)
            if i1 < i0 or j1 < j0: continue
            X, Z = np.meshgrid(x0 + np.arange(i0, i1 + 1) * CELL, z0 + np.arange(j0, j1 + 1) * CELL, indexing="ij"); a, b, c = t
            d = (b[2]-c[2])*(a[0]-c[0]) + (c[0]-b[0])*(a[2]-c[2])
            if abs(d) < 1e-3: continue
            u = ((b[2]-c[2])*(X-c[0]) + (c[0]-b[0])*(Z-c[2])) / d; v = ((c[2]-a[2])*(X-c[0]) + (a[0]-c[0])*(Z-c[2])) / d
            k = (u >= -.02) & (v >= -.02) & (u + v <= 1.02); y = u*a[1] + v*b[1] + (1-u-v)*c[1]; h = H[i0:i1+1, j0:j1+1]
            left = k.copy()
            for n in range(LEVELS):                    # floors one above the other: each a level of its own
                new = left & np.isnan(h[..., n]); h[..., n][new] = y[new]; left &= ~new & (abs(h[..., n] - y) > 60)
                if not left.any(): break
        clear = np.full(H.shape, 1e9); r = 2 * RADIUS      # for every level its own walls: a ramp round a tower was measured by the walls of the ground under it (12-24, Megalo Tower)
        S = [(*s, 0) for s in self.segs] + [(a[0], a[2], a[0] + 1, a[2], a[1] - 50, a[1] + 100, 45) for a in actors]
        for ax, az, bx, bz, y0, y1, extra in S:
            i0, i1 = max(0, int((min(ax, bx) - r - extra - x0) / CELL)), min(nx - 1, int((max(ax, bx) + r + extra - x0) / CELL) + 1)
            j0, j1 = max(0, int((min(az, bz) - r - extra - z0) / CELL)), min(nz - 1, int((max(az, bz) + r + extra - z0) / CELL) + 1)
            if i1 < i0 or j1 < j0: continue
            X, Z = np.meshgrid(x0 + np.arange(i0, i1 + 1) * CELL, z0 + np.arange(j0, j1 + 1) * CELL, indexing="ij"); L = (bx-ax)**2 + (bz-az)**2
            t = np.clip(((X-ax)*(bx-ax) + (Z-az)*(bz-az)) / L, 0, 1); dist = np.hypot(X - ax - t*(bx-ax), Z - az - t*(bz-az)) - extra
            y = H[i0:i1+1, j0:j1+1]; hit = (y1 > y + 8) & (y0 < y + 120) & (dist < r)[..., None]
            if hit.any(): c = clear[i0:i1+1, j0:j1+1]; c[hit] = np.minimum(c, dist[..., None])[hit]
        return x0, z0, H, clear

    def path(self, p, q, actors=(), pad=1500, least=.75):
        """A* over the floor; returns (points, reached). Falls back to the closest reachable spot."""
        x0, z0, H, clear = self.grid(p, q, actors, pad); nx, nz, _ = clear.shape
        def near(pt):
            i, j = int(round((pt[0]-x0)/CELL)), int(round((pt[2]-z0)/CELL)); best = None
            for di in range(-4, 5):
                for dj in range(-4, 5):
                    a, b = i + di, j + dj
                    if 0 <= a < nx and 0 <= b < nz and not np.isnan(H[a, b, 0]):
                        L = int(np.nanargmin(abs(H[a, b] - pt[1]))); c = di*di + dj*dj + (20 if clear[a, b, L] < RADIUS * .6 else 0) + abs(H[a, b, L] - pt[1]) / 10
                        if best is None or c < best[0]: best = (c, (a, b, L))
            return best and best[1]
        w0 = self.segs; w0 = w0[(np.maximum(w0[:, 0], w0[:, 2]) > x0) & (np.minimum(w0[:, 0], w0[:, 2]) < x0 + nx * CELL) & (np.maximum(w0[:, 1], w0[:, 3]) > z0) & (np.minimum(w0[:, 1], w0[:, 3]) < z0 + nz * CELL)] if least < .5 else w0[:0]
        def through(n, m):
            """Does the step lead through a wall? Squeezing by at half a cell's distance, two neighbours can lie on either side of one (12-24, Verdant Cavern: a way straight through the rock)."""
            ax, az, bx, bz, y = x0 + n[0] * CELL, z0 + n[1] * CELL, x0 + m[0] * CELL, z0 + m[1] * CELL, H[n]
            side = lambda px, pz, qx, qz, rx, rz: (qx - px) * (rz - pz) - (qz - pz) * (rx - px)
            cx, cz, dx, dz = w0[:, 0], w0[:, 1], w0[:, 2], w0[:, 3]
            return bool(((w0[:, 5] > y + 8) & (w0[:, 4] < y + 120) & (side(ax, az, bx, bz, cx, cz) * side(ax, az, bx, bz, dx, dz) <= 0) & (side(cx, cz, dx, dz, ax, az) * side(cx, cz, dx, dz, bx, bz) <= 0)).any())
        s, g = near(p), near(q)
        if s is None: return [], False
        goal = (int(round((q[0]-x0)/CELL)), int(round((q[2]-z0)/CELL))); h = lambda n: math.hypot(n[0]-goal[0], n[1]-goal[1])
        cost, prev, heap_, close = {s: 0}, {}, [(h(s), s)], s; done = set()
        while heap_:
            _, n = heapq.heappop(heap_)
            if n in done: continue
            done.add(n)
            if h(n) < h(close): close = n
            if n == g: close = n; break
            for di in (-1, 0, 1):
                for dj in (-1, 0, 1):
                    a, b = n[0] + di, n[1] + dj
                    if not (di or dj) or not (0 <= a < nx and 0 <= b < nz): continue
                    for L in range(LEVELS):
                        y = H[a, b, L]
                        if np.isnan(y): break
                        c = clear[a, b, L]
                        if abs(y - H[n]) > 45 or c < RADIUS * least and len(done) > 12: continue
                        w = cost[n] + math.hypot(di, dj) * (1 + max(0, 2*RADIUS - c) / RADIUS); m = (a, b, L)
                        if w < cost.get(m, 1e18) and not (len(w0) and min(c, clear[n]) < 1.42 * CELL and through(n, m)): cost[m] = w; prev[m] = n; heapq.heappush(heap_, (w + h(m), m))
        out = [close]
        while out[-1] in prev: out.append(prev[out[-1]])
        out.reverse(); pts = [(x0 + a*CELL, H[a, b, L], z0 + b*CELL) for a, b, L in out]
        keep, i = [pts[0]], 0                      # straighten: skip points while the line stays clear
        ok = lambda u, v: all((lambda a, b, y: any(abs(H[a, b, L] - y) < 90 and clear[a, b, L] >= RADIUS for L in range(LEVELS)))(int(round((u[0]+(v[0]-u[0])*t-x0)/CELL)), int(round((u[2]+(v[2]-u[2])*t-z0)/CELL)), u[1]+(v[1]-u[1])*t) for t in np.linspace(0, 1, max(2, int(math.hypot(v[0]-u[0], v[2]-u[2]) / 20))))
        while i < len(pts) - 1:
            j = min(len(pts) - 1, i + 25)
            while j > i + 1 and not ok(pts[i], pts[j]): j -= 1
            keep.append(pts[j]); i = j
        return keep, close == g


# ---------------------------------------------------------------- party
ORD = "ABCD ABDC ACBD ACDB ADBC ADCB BACD BADC BCAD BCDA BDAC BDCA CABD CADB CBAD CBDA CDAB CDBA DABC DACB DBAC DBCA DCAB DCBA".split()
def _xor(d, s):
    o = bytearray(d)
    for i in range(0, len(o), 2):
        s = (s * 0x41C64E6D + 0x6073) & 0xffffffff; struct.pack_into("<H", o, i, struct.unpack_from("<H", o, i)[0] ^ (s >> 16))
    return bytes(o)
def pk7(r):
    """A stored Pokemon (232 bytes): what it is, whoever holds it. None for an empty or broken slot."""
    ek = struct.unpack_from("<I", r)[0]; b = _xor(r[8:232], ek); o = ORD[((ek >> 13) & 31) % 24]; p = r[:8] + b"".join(b[56*o.index(c):56*o.index(c)+56] for c in "ABCD")
    if sum(struct.unpack("<112H", p[8:232])) & 0xffff != struct.unpack_from("<H", p, 6)[0] or not struct.unpack_from("<H", p, 8)[0]: return None
    return dict(key=ek, name=p[0x40:0x58].decode("utf-16le", "replace").split("\0")[0], species=struct.unpack_from("<H", p, 8)[0], item=struct.unpack_from("<H", p, 0xA)[0], ability=p[0x14], exp=struct.unpack_from("<I", p, 0x10)[0], nature=p[0x1C],
                named=bool(struct.unpack_from("<I", p, 0x74)[0] >> 31), egg=bool(struct.unpack_from("<I", p, 0x74)[0] >> 30 & 1), met=struct.unpack_from("<H", p, 0xDA)[0],
                moves=[m for m in struct.unpack_from("<4H", p, 0x5A) if m], pp=list(p[0x62:0x66]))


def mon(r, so=0x158):
    """One of a team: the stored part, and the running stats after it."""
    m = pk7(r[:232])
    if not m: return None
    s = _xor(r[so:so+0x70], m["key"]); hp = struct.unpack_from("<8H", s, 8)
    return dict(m, level=s[4], hp=hp[0], max_hp=hp[1], stats=dict(zip(("atk", "def", "spe", "spa", "spd"), hp[2:7])))


def party():
    """In the order the game shows: the order lives in a pointer table, the records themselves never move."""
    t = struct.unpack("<7I", rd(PARTY - 0x8C, 28)); out = []
    for q in t[:min(6, t[6])]:
        m = mon(rd(q + 0x40, 0x1E4)) if LO <= q < HI else None
        if m: out.append(m)
    return out


def actors(p=None):
    p = pos() if p is None else p; out = []; pre = 0x40; data = rd(ACTORS - pre, ACTOR_SIZE * 40 + pre)      # what marks a used place in the table stands in front of its coordinates
    for i in range(40):
        o = pre + i * ACTOR_SIZE; f = struct.unpack_from("<3f", data, o)
        if struct.unpack_from("<I", data, o - A.ACTOR_MARK)[0] and all(map(math.isfinite, f)) and 1 < abs(f[0]) < 1e5 and abs(f[1] - p[1]) < 400 and struct.unpack_from("<f", data, o + 0x30)[0] > .01: out.append((i, f))      # people kept hidden for events have scale 0
    return out


def afoot():
    """Do we still stand on the map? In a battle, and while one is coming up, the place reads 0,0,0. Asked before every A pressed out here: in a battle A is FIGHT and
    then the first move (12-23: a Zubat came on the way to somebody, and A was pressed four times into it)."""
    return bool(pos().any()) and bool(pos().any())


EVENT = ("message_opened", "scene_started", "new_area")      # ways a walk ends that are not ours to press A at
BALL = (0x1D, 0x1E)                          # the models of an item lying on the ground: a red ball, and the yellow one of a machine


def items(p=None):
    """What still lies on the ground of this map to be picked up: (id, place). The map keeps an object for each thing standing in it; its flag goes to 0 when taken."""
    if not A.THINGS: return []
    mark, lo, size = A.THINGS; d = rd(lo, size) or b""; mark = struct.pack("<I", mark); out, i, k = [], -1, -1      # k counts every thing on the map, readable or not, so that an id always means the same one
    while (i := d.find(mark, i + 1)) >= 0:
        if i % 4 or i + 0x60 > len(d): continue
        k += 1
        there, x, y, z = struct.unpack_from("<I3f", d, i + 0x10); r = struct.unpack_from("<I", d, i + 0x4C)[0]
        if not 0x31000000 <= r < 0x34800000 or not all(map(math.isfinite, (x, y, z))) or not 1 < abs(x) < 1e6: continue
        c = rd(r, 0x34)
        if not c or struct.unpack_from("<I", c, 0x30)[0] not in BALL or max(abs(a - b) for a, b in zip(struct.unpack_from("<3f", c, 4), (x, y, z))) > 1: continue
        if there == 1: out.append((k, (x, y, z)))
    return out


balls_seen = []


def nearest_things(n=3):
    """The things of this map nearest to us, whatever they are: (model, still there, distance)."""
    try:
        mark, lo, size = A.THINGS; d = rd(lo, size) or b""; mark = struct.pack("<I", mark); p = pos(); out, i = [], -1
        while (i := d.find(mark, i + 1)) >= 0:
            if i % 4 or i + 0x60 > len(d): continue
            there, x, y, z = struct.unpack_from("<I3f", d, i + 0x10); r = struct.unpack_from("<I", d, i + 0x4C)[0]; c = rd(r, 0x34) if 0x31000000 <= r < 0x34800000 else None
            if c and all(map(math.isfinite, (x, z))): out.append((struct.unpack_from("<I", c, 0x30)[0], there, round(math.hypot(x - p[0], z - p[2]))))
        return sorted(out, key=lambda t: t[2])[:n]
    except (TypeError, struct.error): return []


def zone_number():
    d = rd(A.ZONE, 2) if A.ZONE else None; return struct.unpack("<H", d)[0] if d else None


_door_at, _door_miss = [None], [None, 0]


def _door_list(at, zone):
    """The doors in the list this pointer leads to, or None when it is no such list or belongs to a map without this zone."""
    p = struct.unpack("<I", rd(at, 4) or bytes(4))[0]
    if not 0x31000000 <= p < 0x34800000 or p % 4: return None
    magic, n = struct.unpack("<2H", rd(p, 4) or bytes(4))
    if magic != 0x4D45 or not 0 < n <= 16: return None                  # one part for each zone that is drawn together: "EM", how many, where each begins, where the last ends
    o = struct.unpack(f"<{n + 1}I", rd(p + 4, 4 * n + 4) or bytes(4 * n + 4))
    if o[0] != 8 + 4 * n or list(o) != sorted(o) or o[-1] > 0x8000: return None
    d = rd(p, o[-1]) or b""; out, own = [], set()
    for a, b in zip(o, o[1:]):
        m = struct.unpack_from("<I", d, a)[0] if b - a >= 4 and len(d) >= b else 0
        if m > 60 or a + 4 + 0x58 * m > b: own.clear(); break
        for k in range(m):
            r = struct.unpack_from("<I3f4f3I2I2HI3f", d, a + 4 + 0x58 * k)
            if not all(map(math.isfinite, r[1:4] + r[16:19])) or max(map(abs, r[1:4] + r[16:19])) > 1e6: continue
            own.add(r[13]); out.append(dict(id=len(out), to=PLACES.get(str(ZONES[r[14]])) if r[14] < len(ZONES) else None, at=r[1:4], stand=r[16:19], press=r[15] == 1, leads=r[14]))
    return out if zone in own else None


def doors():
    """The ways out of this map, from its own list: dict id, to (the place it leads to), at (the door), stand (the floor before it), press (opened with A;
    the others work by walking in). Empty where the list cannot be found or belongs to another map."""
    if not A.DOORS or not A.ZONE: return []
    zone = zone_number(); near = A.DOORS & ~0xFFFF
    if zone is None: return []
    out = _door_list(_door_at[0] or A.DOORS, zone)
    if out is None and (_door_miss[0] != zone or time.time() - _door_miss[1] > 60):      # not where it stood last: looked for close by, once a minute at most
        _door_miss[:] = zone, time.time(); t = rd(near, 0x4000) or b""; tries = 0
        for i in range(0, len(t) - 3, 4):
            p = struct.unpack_from("<I", t, i)[0]
            if not 0x31000000 <= p < 0x34800000 or p % 4: continue
            tries += 1; out = _door_list(near + i, zone)
            if out is not None: _door_at[0] = near + i; break
            if tries >= 60: break
    return out or []


# ---------------------------------------------------------------- one object that ties it together
_N = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "names.json"), encoding="utf-8")); PLACES, ZONES = _N["met"], _N["zones"]      # zones: the name each zone of Ultra Sun's map shows (music/places.py reads it out of the game)
_first = {}
for _k, _v in PLACES.items(): _first.setdefault(_v.split(" - ")[0], []).append(_v)
_names = re.compile(b"(?:" + b"|".join(re.escape(n.encode("utf-16le")) for n in sorted(_first, key=len, reverse=True)) + b")\0\0")


_zone = [None]                               # the last one read while we stood somewhere


def zone_name():
    """The name of the place we stand in, from the number of the map's zone. In a battle the number is gone (it reads 0, a real place), so the last one read
    in the field stands. None where that number is not known (Sun)."""
    if not A.ZONE: return None
    if pos().any():
        d = rd(A.ZONE, 2); z = struct.unpack("<H", d)[0] if d else 0xFFFF
        if z < len(ZONES): _zone[0] = PLACES.get(str(ZONES[z]))
    return _zone[0]


def banner(wide=False):
    """The name of the place, while the game shows it on arriving. The text is in memory only as long as it is on screen."""
    if A.ZONE or not A.BANNER: return None
    for lo, size in ((A.BANNER,) + (((0x31000000, 0x800000),) if wide else ())):
        d = rd(lo, size) or b""; m = next((m for m in _names.finditer(d) if m.start() % 2 == 0), None)
        if m:
            top = m[0][:-2].decode("utf-16le"); full = [v for v in _first[top] if " - " in v and v.split(" - ", 1)[1].encode("utf-16le") + b"\0\0" in d]
            return full[0] if full else top
    return None


class Game:
    run = True                                 # B held on the way: we run, and a ridden Lapras goes twice as fast; the last steps are walked, to stop where we should
    hold = ()                                  # buttons kept down while walking: B makes a ridden Tauros charge

    @property
    def place(self): return zone_name() or self.seen_place
    @place.setter
    def place(self, name): self.seen_place = name

    def __init__(self): attach(); self.ground = None; self.known = {}; self.key = None; self.foot = None; self.place = None

    def refresh(self):
        self.data = heap(); self.ground = Ground(self.data)
        try: key = tuple((d["at"], d["leads"]) for d in doors())      # a map is known by its doors
        except Exception: key = ()                    # the memory is a help; walking must go on without it
        if key:
            self.known[key] = {**self.known.pop(key, {}), **self.ground.parts}
            for k in list(self.known)[:-3]: del self.known[k]
        self.map = key; return self

    def look(self):
        self.refresh(); p = pos(); m = CAM.get(self.data); text = [t for _, t in lines(self.data)]
        near = []
        for i, f in actors(p):
            q = m is not None and project(m, f)
            if q and 0 < q[0] < 400 and 0 < q[1] < 240: near.append(dict(id=i, px=[round(q[0]), round(q[1])], dist=round(math.hypot(f[0]-p[0], f[2]-p[2]))))
        return dict(pos=p.round().tolist(), can_walk=bool(m is not None and p.any() and not windows(self.data)), text=text, people=sorted(near, key=lambda a: a["dist"]), party=party())

    def follow(self, pts, tmax=40):
        t0 = last_t = time.time(); last = self.foot = seen = pos(); zone = zone_number(); bad = 0; way = pts[1:] or pts
        rest = [sum(math.dist(a[::2], b[::2]) for a, b in zip(way[k:], way[k + 1:])) for k in range(len(way))]      # what is still to walk behind each corner
        for k, w in enumerate(way):
            r = 16 if k >= len(pts) - 2 else 45; prev = None
            while True:
                p = pos()
                if not p.any() and not pos().any(): inp(); return "scene_started"      # a battle or a door has us: no more steering, the stick moves the cursor there
                if p.any() and seen.any() and np.linalg.norm(p - seen) > 150:      # farther than a step between two looks: through a door into a room close by on the map (12-24, Shady House: walked on by the old room's plan, three times)
                    j = p - seen; ahead = (j[0] * self.aim[0] + j[2] * self.aim[1]) / math.hypot(j[0], j[2], 1e-6) > .9 if getattr(self, "aim", None) else False      # the way we were running: a long stride, perhaps over a border
                    if abs(j[1]) > 120 or not ahead and zone_number() != zone: inp(); return "new_area"
                if p.any(): seen = p
                d = math.hypot(w[0]-p[0], w[2]-p[2])
                if d < max(r, min(60, .6 * np.linalg.norm(p - prev)) if prev is not None else 0): break      # a fast game takes longer strides between two looks
                prev = p
                if p.any() and (self.foot is None or np.linalg.norm(p - self.foot) < 900): self.foot = p      # where we last stood before any jump
                m = CAM.read()
                if m is None: inp(); time.sleep(.25); m = CAM.get()
                if m is None: return "message_opened" if windows() else "scene_started"
                if p.any() and self.foot is not None and np.linalg.norm(p - self.foot) > 900: inp(); return "new_area"      # from one look to the next, not over .4 s: running at this speed covers more than that
                dx, dz = (w[0]-p[0]) / d, (w[2]-p[2]) / d; fx, fz = -m[2, 0], -m[2, 2]; n = math.hypot(fx, fz)
                self.aim = (dx, dz); inp(self.hold or (("B",) if self.run and d + rest[k] > 260 else ()), cp=(int((dx*m[0, 0] + dz*m[0, 2]) * 0x9A), int((dx*fx + dz*fz) / n * 0x9A))); time.sleep(.02)
                if time.time() - last_t > .4:
                    self.looks = getattr(self, "looks", 0) + 1; self.place = banner(self.looks % 3 == 0) or self.place
                    bad = bad + 1 if np.linalg.norm(p - last) < 8 else 0; last, last_t = p, time.time()
                    if bad >= 1 and windows(): inp(); return "message_opened"
                    if bad >= 2:
                        inp()
                        for _ in range(8):            # an event freezes us before its first line shows
                            if windows(): return "message_opened"
                            if CAM.read() is None: return "scene_started"
                            time.sleep(.25)
                        return "blocked"
                if time.time() - t0 > tmax: inp(); return "time"
        inp(); time.sleep(.12); return "arrived"

    def go(self, x, z, y=None, skip=None):
        self.refresh(); p = pos(); q = np.array([x, p[1] if y is None else y, z], float); people = [f for i, f in actors(p) if i != skip]
        def way_to(on, *a, **k):
            """Whether it leads there: with no height given, any floor at that spot is meant. The one at our own height may be a leftover (12-24: all but one of the walks that went astray had stood at the goal)."""
            pts, ok = on.path(*a, **k); return pts, ok or bool(y is None and pts and math.hypot(pts[-1][0] - x, pts[-1][2] - z) < CELL)
        mouths = [np.array(d["at"], float) for d in doors() if not d["press"] and math.hypot(d["at"][0] - x, d["at"][2] - z) > (260 if math.hypot(d["at"][0] - p[0], d["at"][2] - p[2]) > 150 else 90) and math.hypot(d["at"][0] - p[0], d["at"][2] - p[2]) < 20000]      # a door one walks into is not to be brushed by on the way to somewhere else (12-23: twice into the Fossil park)
        pts, ok = way_to(self.ground, p, q, people + mouths)
        if mouths and not ok: pts, ok = way_to(self.ground, p, q, people)
        if ok and (old := self._stuck_before(p, q)):      # not into the same unseen thing a second time (12-23, Route 12: ten walks to one spot), as long as there is another way
            more, ok2 = way_to(self.ground, p, q, people + mouths + old)
            if ok2: pts = more
        if not ok and math.hypot(x - p[0], z - p[2]) > 1000 and (g := self.ground.with_memory(self.known.get(self.map, {}), p)):      # no way over the ground that is loaded: try with what we have walked past before
            more, ok2 = way_to(g, p, q, [f for i, f in actors(p) if i != skip], 3500)
            if ok2: pts, ok = more, True
        ground = self.ground
        if not ok and (g := self.ground.this_room()):
            more, ok2 = way_to(g, p, q, people)
            if ok2: pts, ok, ground = more, True, g
        if not ok:                                   # a gap narrower than we like to walk through is still a way (12-23, Route 12)
            more, ok2 = way_to(self.ground, p, q, people, least=.35)
            if ok2: pts, ok = more, True
        if not pts: return dict(outcome="no_floor_here")
        r = self.follow(pts); e = pos(); snags, stuck = [], []
        while r == "blocked" and len(snags) < 5 and not self.hold and e.any() and math.hypot(x - e[0], z - e[2]) > 160:      # something the ground plan does not show: go round the spot. Close to the goal it is the goal itself, or a person, that stops us
            snags.append((e[0] + 70 * self.aim[0], e[1], e[2] + 70 * self.aim[1])); a = self.aim; self._remember_snag(snags[-1])      # every one, also the last: a wall the plan does not show is learned piece by piece (12-24, Ancient Poni Path)
            w = self.follow([e, (e[0] - 90 * a[0], e[1], e[2] - 90 * a[1])], 1); e = pos()      # a step back first: hard against it every way out is blocked too
            if w in EVENT or not e.any(): r = w if w in EVENT else "scene_started"; break
            more, way = way_to(ground, e, q, [f for i, f in actors(e) if i != skip] + snags + self._stuck_before(e, q, 40))
            if not way: more, way = way_to(ground, e, q, [f for i, f in actors(e) if i != skip] + snags)
            if len(more) < 2 or ok and not way: break
            stuck.append(snags[-1]); pts = pts + more; r = self.follow(more); e = pos()
            if r == "blocked" and len(stuck) > 1 and all(math.hypot(e[0] - s[0], e[2] - s[2]) < 200 for s in stuck): break      # twice round and still at the same spot: too narrow, not something to step past
        if r == "blocked" and len(snags) == 5 and e.any() and getattr(self, "aim", None) and math.hypot(x - e[0], z - e[2]) > 160: self._remember_snag((e[0] + 70 * self.aim[0], e[1], e[2] + 70 * self.aim[1]))
        if r == "blocked" and math.hypot(x - e[0], z - e[2]) > 160: self._keep_walk(start=p, goal=q, end=e, way=pts, snags=snags, people=people, doors=mouths, planned=ok)
        return dict(outcome=r if ok or r != "arrived" else "closest_reachable", left=round(math.hypot(x-e[0], z-e[2])), pos=e.round().tolist(), legs=len(pts) - 1)

    def _keep_walk(self, **of):
        """The ground and the course of a walk that failed, for the maintainer to walk again offline: the last eighty, and only where the host has made the folder."""
        try:
            if not os.path.isdir(WALKS): return
            for old in sorted(os.listdir(WALKS))[:-79]: os.remove(os.path.join(WALKS, old))
            np.savez_compressed(os.path.join(WALKS, f"{time.time():.1f}.npz"), floor=self.ground.floor.astype("f4"), kind=self.ground.kind, segs=self.ground.segs.astype("f4"), zone=zone_number(), **{k: np.array(v, float) for k, v in of.items()})
        except Exception: pass                        # never at the cost of the walk

    def _remember_snag(self, at):
        """Where something the plan does not show held us up: kept for ten minutes, for this map and this way of travelling."""
        self.held_up = [h for h in getattr(self, "held_up", []) if time.time() - h[0] < 600][-60:] + [(time.time(), zone_number(), self.run, tuple(at))]

    def _stuck_before(self, p, q, near=90):
        z = zone_number(); return [np.array(a) for t, n, r, a in getattr(self, "held_up", []) if time.time() - t < 600 and n == z and r == self.run and math.hypot(a[0] - p[0], a[2] - p[2]) > near and math.hypot(a[0] - q[0], a[2] - q[2]) > 90]

    def walk_to(self, px, py):
        self.refresh(); m = CAM.get(self.data)
        if m is None: return dict(outcome="cannot_walk_now")
        w = self.ground.ray(m, px, py)
        return dict(outcome="no_floor_at_pixel") if w is None else dict(target=w.round().tolist(), **self.go(w[0], w[2], w[1]))

    def talk(self, i):
        f = dict(actors()).get(i)
        if f is None: return dict(outcome="no_such_person")
        r = self.go(f[0], f[2], f[1], skip=i)
        if r["outcome"] in ("message_opened", "scene_started", "new_area"): return dict(outcome=r["outcome"], text=self.dialog())      # something came up on the way
        seen = time.time()
        for k in range(7):                           # a swimmer or a passer-by has moved on meanwhile: go after where they are now (12-23: five times nobody answered)
            was = f; f = dict(actors()).get(i, f); moving = math.dist(was, f) > 30; p = pos(); d = math.hypot(f[0]-p[0], f[2]-p[2]); now = time.time()
            if k > 1 and not moving: break
            to = np.asarray(f) + (np.asarray(f) - was) / max(now - seen, .2) * min(.6, d / 900) if moving and k else f; seen = now      # a little ahead of someone who swims on
            w = self.follow([p, to], 3 if k == 0 else 1.5) if d > 25 else None
            if w in EVENT: return dict(outcome=w, text=self.dialog())
            if not afoot(): return dict(outcome="scene_started", text=[])
            press("A", .1); t0 = time.time(); t = []
            while not t and time.time() - t0 < (.6 if moving else 1.6): time.sleep(.15); t = self.dialog()
            if t: break
        return dict(outcome="talking" if t else "no_reply", walked=r["outcome"], text=t)

    def pick_up(self, i):
        """Walk up to an item on the ground, turn to it and press A."""
        f = dict(items()).get(i)
        if f is None: return dict(outcome="no_such_item")
        r = self.go(f[0], f[2], f[1])
        if r["outcome"] in ("message_opened", "scene_started", "new_area"): return dict(outcome=r["outcome"])
        for _ in range(3):
            p = pos(); d = math.hypot(f[0]-p[0], f[2]-p[2])
            if d > 400 or d > 130 and r["outcome"] == "closest_reachable": return dict(outcome="closest_reachable" if r["outcome"] == "arrived" else r["outcome"], left=round(d), pos=p.round().tolist())
            w = self.follow([p, f], .7) if d > 5 else None
            if w in EVENT: return dict(outcome=w)
            if not afoot(): return dict(outcome="scene_started")
            press("A", .1); t0 = time.time()
            while time.time() - t0 < 1.5:
                if windows(): return dict(outcome="talking")
                time.sleep(.15)
        return dict(outcome="not_picked_up", left=round(d), pos=pos().round().tolist())

    def enter(self, i):
        """Through a door of doors(): stand before it, face it, walk in or press A."""
        d = next((d for d in doors() if d["id"] == i), None)
        if d is None: return dict(outcome="no_such_door")
        (x, y, z), (sx, sy, sz) = d["at"], d["stand"]; n = math.hypot(x - sx, z - sz) or 1; side = ((z - sz) / n, -(x - sx) / n); home = zone_number()

        def now(old):
            """None while we simply stand before the door."""
            if windows(): return "message_opened"
            q = pos()
            if not q.any(): return "scene_started"               # black: another map, or a battle
            if np.linalg.norm(q - old) > 600 or d["leads"] != home and zone_number() == d["leads"]: return "new_area"
            return "scene_started" if CAM.read() is None and CAM.get() is None else None
        for off in (0, 45, -45):                      # a slanted front lets us slide off to one side: try from the middle, then from either side of it
            r = self.go(sx + off * side[0], sz + off * side[1], sy)
            if r["outcome"] in EVENT or r["outcome"] == "no_floor_here": return r
            if r["left"] > 250: return dict(r, outcome="closest_reachable" if r["outcome"] == "arrived" else r["outcome"])
            p = pos(); w = self.follow([p, (x, p[1], z)], 1.2) if p.any() else None
            if w in EVENT: return dict(outcome=w)
            old = p if p.any() else self.foot; w = now(old)
            if w: return dict(outcome=w)
            for ask in (d["press"], True):            # some openings listed as walk-in want A all the same (the caves of Melemele)
                if ask:
                    if not afoot(): return dict(outcome="scene_started", left=round(math.hypot(x - p[0], z - p[2])), pos=[0, 0, 0])
                    press("A", .1)
                t0 = time.time()
                while time.time() - t0 < (2.5 if ask else 1.5):
                    w = now(old)
                    if w: return dict(outcome=w)
                    time.sleep(.15)
                if ask: break
        return dict(outcome="door_did_not_open", pos=pos().round().tolist())

    def dialog(self):
        w = windows(); return w[0] if w else []

    def advance(self, limit=60):
        """Read on through messages until a choice, a battle or control comes back. Nothing is skipped unread."""
        log, last, quiet, t0 = [], None, 0, time.time()
        while time.time() - t0 < limit:
            b = battle()
            if b and b["menu"]: return dict(outcome="battle", log=log)
            w = windows()
            if not w:
                quiet += 1
                if quiet >= 4 and CAM.get() is not None and pos().any():
                    p = pos(); time.sleep(.5)
                    if not windows() and CAM.read() is not None and np.linalg.norm(pos() - p) < 1: return dict(outcome="can_walk", log=log)
                time.sleep(.3); continue
            quiet = 0
            for _ in range(20):                       # let the line finish typing
                time.sleep(.15); n = windows()
                if n == w: break
                w = n or w
            w = windows(sure=True) or w               # a list may have opened in a new place: seen before A is pressed
            if len(w) > 1: return dict(outcome="choice", question=w[0], options=w[1], log=log)
            if w[0] != last: log.append(" / ".join(w[0])); last = w[0]
            press("A", .1); time.sleep(.35)
        return dict(outcome="time", log=log)

    def choose(self, n):
        for _ in range(n): press("DOWN", .1); time.sleep(.25)
        press("A", .1); time.sleep(.5)

    def move(self, n, wait=45):
        """Use move n (0-3) and wait until the next decision. Returns every battle message and both HP bars."""
        b = battle()
        if not b or not b["menu"]: return dict(outcome="not_your_turn", battle=b)
        if b["menu"] == "command":
            tap(290, 120)
            for _ in range(20):
                time.sleep(.15); b = battle()
                if b and b["menu"] == "moves": break
            else: return dict(outcome="moves_did_not_open", battle=b)
        names = b["moves"]; want = n if isinstance(n, str) else names[n] if n < len(names) else None
        if want not in names: return dict(outcome="no_such_move", moves=names)
        time.sleep(.3); tap(255, 48 + 50 * names.index(want)); time.sleep(.4); log, cur, t0, gone = [], "", time.time(), 0
        while time.time() - t0 < wait:
            b = battle(); m = b and b["message"] or ""
            if not b: gone += 1
            else: gone = 0
            if gone > 5: return dict(outcome="battle_over", asked=want, log=log)
            if m and m != cur:
                if log and (m.startswith(log[-1]) or log[-1].startswith(m)): log[-1] = max(m, log[-1], key=len)
                else: log.append(m)
                cur = m
            if b and b["menu"] and time.time() - t0 > 2: return dict(outcome="your_turn", asked=want, log=[x for x in log if not x.startswith("What will")], battle=b)
            if b and not b["menu"] and m == cur and m.endswith(("!", ".", "?")) and time.time() - t0 > 6: press("B", .06)
            time.sleep(.15)
        return dict(outcome="time", log=log, battle=b)


def tap(x, y):
    inp(touch=(x, y)); time.sleep(.12); inp(); time.sleep(.1)


SEEN, _whole = {0x329D, 0x329E, 0x32AC, 0x32AD}, [0.0]      # the 64 KB pieces windows have stood in (12-23: only ever these), and when everything was last looked through


def windows(data=None, sure=False):
    """Open field message windows, grouped: [message lines] or [message lines, choice lines]. Mostly only the places where they have stood before are read (half a
    megabyte, not sixteen); everything is looked through when it must be sure, and every other second in any case, since a new place may turn up."""
    if data and len(data) > 0x3000000: L = lines(data)
    elif not sure and time.time() - _whole[0] < 2:
        L, k = [], sorted({b + d for b in SEEN for d in (-1, 0, 1)})
        while k:
            n = 1
            while n < len(k) and k[n] == k[0] + n: n += 1
            L += _span(k[0] << 16, (k[0] + n) << 16); k = k[n:]
    else: L = _span(0x32000000, 0x33000000); SEEN.update(a >> 16 for a, _ in L); _whole[0] = time.time()
    L = [(a, t) for a, t in L if 0x32000000 <= a < 0x33000000 and t != "12,345,678"]
    out, prev = [], None
    for a, t in L:
        if prev is None or a - prev > 0x8000: out.append([])
        out[-1].append(t); prev = a
    return out


def _span(lo, hi):
    global LO
    keep = LO; LO = lo
    try: return lines(heap(lo, hi) if (hi - lo) % (1 << 20) == 0 else b"".join(rd(a, 1 << 16) or bytes(1 << 16) for a in range(lo, hi, 1 << 16)))
    finally: LO = keep


def battle():
    """Both sides while a battle is running, else None."""
    data = rd(0x30000000, 0x10000); mons = {}
    for i in range(0, len(data) - 0x18, 4):
        h, z, _, sp, mx, cu = struct.unpack_from("<IIIHHH", data, i)
        if z == 0 and LO <= h < 0x34000000 and 0 < sp <= 807 and 0 < mx <= 999 and cu <= mx: mons.setdefault((sp, mx), cu)
    if not mons: return None
    t = [(a, x) for a, x in _span(0x30300000, 0x30C00000)]; msg = [x for a, x in t if 0x30380000 <= a < 0x30390000]; ui = [x for a, x in t if 0x30B00000 <= a]
    if not any(0x30330000 <= a < 0x30380000 for a, _ in t): return None
    menu = "moves" if any("Move info" in x for x in ui) else "command" if msg and msg[-1].startswith("What will") and msg[-1].endswith("?") else None
    return dict(menu=menu, message=msg[-1] if msg else "", names=[x for a, x in t if 0x30330000 <= a < 0x30360000], mons=[dict(species=k[0], max_hp=k[1], hp=v) for k, v in mons.items()],
                moves=[x for x in ui if "Move info" not in x and len(x) > 1][::-1])
