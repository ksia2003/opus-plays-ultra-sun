"""Everything written on either screen, with where it is, whether it is really showing, and a way to press it."""
import re, struct
from boot import time
import numpy as np
from boot import inp, press, rd

LO, HI = 0x30000000, 0x31800000          # full-screen UI; field windows live higher (FIELD)
FIELD = (0x31800000, 0x33000000)
PLACE = re.compile(r"^[０-９あ\n：\s]+$")


between = [None]                          # called between the pieces of a long look, so that a line that comes and goes meanwhile is still heard


PAGES = {0x303, 0x30F, 0x310, 0x311, 0x319, 0x329, 0x32A}      # the megabytes words, and what they hang on, have been found in; grows by itself
_whole, NOTHING = {}, bytes(1 << 20)      # when each stretch was last read whole


def dump(lo, hi, pages=None):
    """Memory from lo to hi. With pages only those megabytes are fetched and the rest is left blank."""
    out = []
    for a in range(lo, hi, 1 << 20):
        if pages is not None and a >> 20 not in pages: out.append(NOTHING); continue
        out.append(rd(a, 1 << 20) or NOTHING)
        if between[0]: between[0]()
    return b"".join(out)


def text_at(b, s, most=600):
    """The string at s. In-line control codes (0x10, count of following units, the units) are skipped by length:
    their values can be zero, so cutting at the first zero would lose the rest of the line."""
    out, e = [], min(len(b) - 1, s + most)
    while s < e:
        c = b[s] | b[s + 1] << 8; s += 2
        if not c: break
        if c == 0x10: s += 2 + 2 * (b[s] | b[s + 1] << 8) if s < e else 0; continue
        out.append(chr(c))
    return "".join(out)


def scan(ranges=((LO, 0x33000000),), sure=False):
    """Visible text: dicts text, x, y (pixels of its screen, centre of the pane), screen, name. Reading all of it takes more than half a second, and two thirds of
    every command went into that (12-23). So mostly only the megabytes that ever held words are read; all of it when it must be sure, and every other second anyway."""
    out = []
    for lo, hi in ranges:
        quick = not sure and time.time() - _whole.get((lo, hi), -9) < 2; b = dump(lo, hi, PAGES if quick else None)
        if not quick: _whole[(lo, hi)] = time.time()
        u = np.frombuffer(b, dtype="<u4"); hits = []
        for a in range(lo, hi, 1 << 20):
            if quick and a >> 20 not in PAGES: continue
            k = (a - lo) >> 2; v = u[k:k + (1 << 18)]; hits.append(k + np.where(v == np.arange(len(v), dtype=np.uint32) * 4 + a + 0x140)[0])
        for i in np.concatenate(hits) if hits else ():
            a = int(i) * 4; base = a - 0xA4
            if base < 0 or not 0x100000 <= struct.unpack_from("<I", b, base)[0] < 0x1000000: continue
            t = text_at(b, a + 0x140).strip()
            if not t or PLACE.match(t): continue
            p, seen, root, alpha = base, True, None, b[a - 0x5F + 1]; way = {(lo + base) >> 20, (lo + a + 0x140 + 600) >> 20}      # the words may run on into the next megabyte
            for _ in range(16):
                if not 0 <= p < len(b) - 0x80: break
                f = b[p + 0x44]; seen &= bool(f & 1) and b[p + 0x45] != 0; root = p; way |= {(lo + p) >> 20, (lo + p + 0x80) >> 20}; q = struct.unpack_from("<I", b, p + 0xC)[0]
                if not q: break
                p = q - lo
            if not seen or root is None or b[base + 0x44] & 0x10: continue
            w, h = struct.unpack_from("<2f", b, root + 0x3C); x = struct.unpack_from("<f", b, a - 0x50)[0]; y = struct.unpack_from("<f", b, a - 0x40)[0]
            bottom = w < 380; pw, ph = struct.unpack_from("<2f", b, base + 0x3C)
            px, py = (160 if bottom else 200) + x, 120 - y
            if not (0 <= px < (320 if bottom else 400) and -5 <= py < 245): continue
            PAGES.update(way)
            out.append(dict(text=t, x=round(px), y=round(py), screen="bottom" if bottom else "top", w=round(pw), h=round(ph), name=b[a-0x24:a-0xC].split(b"\0")[0].decode("latin1"), root=lo + root, addr=lo + a))
    return out


class Near:
    """Re-reads only the stretch of memory where the last full look found text; looks at everything again when that goes blank, and at every third call
    all the same: a question can come up outside the stretch while other words stay inside it."""
    def __init__(self, ranges): self.ranges, self.span, self.n = ranges, None, 0

    def __call__(self):
        self.n += 1
        if self.span and self.n % 3:
            s = scan((self.span,))
            if s: return s
        s = scan(self.ranges, sure=sum(hi - lo for lo, hi in self.ranges) <= 1 << 23)      # a small stretch whole; a large one is read whole every other second (scan), and before every press
        if s:
            lo = min(min(i["root"], i["addr"]) for i in s) - 0x80000; hi = max(i["addr"] for i in s) + 0x80000
            r = next(r for r in self.ranges if r[0] <= s[0]["addr"] < r[1]); self.span = (max(r[0], lo) & ~0xFFFFF, min(r[1], (hi | 0xFFFFF) + 1))
        return s


def tap(x, y):
    inp(touch=(int(x), int(y))); time.sleep(.12); inp(); time.sleep(.12)


def find(text, items=None, screen="bottom"):
    items = scan() if items is None else items
    c = [i for i in items if i["screen"] == screen and i["text"].replace("\n", " ") == text]
    return c or [i for i in items if i["screen"] == screen and text.lower() in i["text"].lower()]


def settle(prev=None, tmax=4):
    """Wait for the UI text to stop changing; returns it."""
    t0 = time.time(); last = None
    while time.time() - t0 < tmax:
        s = scan(); k = [(i["text"], i["x"], i["y"]) for i in s]
        if k == last and k != prev: return s
        last = k; time.sleep(.15)
    return s
