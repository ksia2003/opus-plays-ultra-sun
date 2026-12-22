"""play.py <tracks folder> [volume 0-1] : plays the track the game is on at its true speed, into the virtual cable.
The game itself runs with silent stand-ins (prepare.py); the number each one carries shows up in the game's streaming buffer."""
import collections, json, os, re, struct, sys, threading, time
import numpy as np, sounddevice as sd
sys.path.insert(0, r"C:\Users\player\poke3ds\t"); import boot
from addr import A

RATE, DIR, VOL = 48000, sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else .6
T = {t["n"]: t for t in json.load(open(os.path.join(DIR, "tracks.json"))) if not t["error"]}
SPAN = list(A.MUSIC)                       # where the stream blocks were seen (Sun); searched again when it falls silent
FRAME = re.compile(rb"\x00[\x00\x01\x10\x11]{6}[\x02\x12\x00\x10\x01\x11]")


def number(b):
    v = [x for c in b[1:8] for x in (c >> 4, c & 15)]
    return sum(k << i for i, k in enumerate(v[:12])) if v[12:] == [1, 0] and max(v) < 2 else 0


def seen(lo, size):
    """Track numbers in the buffer, by how much of it they fill."""
    d = boot.rd(lo, size) or b""; c = collections.Counter()
    for o in range(0, len(d) - 8, 0x400):
        for s in (0, 0x100, 0x140):
            b = d[o + s:o + s + 24]
            if len(b) == 24 and b[:8] == b[8:16] == b[16:24] and FRAME.match(b): n = number(b); c[n] += n in T
    return +c


class Deck:
    """One track, resampled once, looping where the game loops it."""
    def __init__(self, n):
        t = self.t = T[n]; a = np.fromfile(os.path.join(DIR, f"{n}.pcm"), dtype="<i2").reshape(-1, 2).astype("f4") / 32768; k = RATE / t["rate"]
        x = np.arange(int(len(a) * k)) / k; self.a = np.stack([np.interp(x, np.arange(len(a)), a[:, c]) for c in (0, 1)], 1).astype("f4")
        self.start, self.end = int(t["start"] * k), min(len(self.a), int((t["end"] or len(a)) * k)); self.at, self.gain, self.to = 0, 0., 1.

    def take(self, n):
        out = np.zeros((n, 2), "f4"); i = 0
        while i < n and self.at < self.end:
            m = min(n - i, self.end - self.at); out[i:i + m] = self.a[self.at:self.at + m]; i += m; self.at += m
            if self.at >= self.end and self.t["loop"]: self.at = self.start
        g = np.clip(self.gain + np.sign(self.to - self.gain) * np.arange(1, n + 1) / (RATE * .35), min(self.gain, self.to), max(self.gain, self.to)); self.gain = float(g[-1]); return out * g[:, None]

    @property
    def over(self): return self.at >= self.end or self.gain <= 0 and self.to == 0


decks, lock, left = [], threading.Lock(), {}            # left: where each looping track was when something else cut in, and when


def leave(n):
    """The track gives way. It may be back in a moment: after an item's fanfare, or a battle."""
    with lock:
        for d in decks:
            if d.t["n"] == n and d.to: left[n] = d.at, time.time()
            d.to = 0.


def enter(n, after=0):
    """A track begins, or goes on from where it was within the last five minutes."""
    at, when = left.pop(n, (0, 0)); back = T[n]["loop"] and (after and not T[after]["loop"] or not re.search("_vs|_win", T[n]["name"])) and time.time() - when < 300      # a battle always opens with its theme; after a mere fanfare everything goes on
    with lock:
        d = next((d for d in decks if d.t["n"] == n), None) if back else None
        if d: d.to = 1.; return "goes on"
    d = Deck(n); d.at = at if back and at < d.end else 0
    with lock: decks.append(d)
    return "goes on" if d.at else "begins"


def feed(out, n, _t, _s):
    with lock:
        out[:] = sum((d.take(n) for d in decks), np.zeros((n, 2), "f4")) * VOL; decks[:] = [d for d in decks if not d.over]


def main():
    dev = next(i for i, x in enumerate(sd.query_devices()) if "CABLE Input" in x["name"] and x["max_output_channels"] >= 2 and "WASAPI" in sd.query_hostapis(x["hostapi"])["name"])
    now, blank, began, gone = 0, 0, 0, False; print("to", sd.query_devices(dev)["name"], flush=True)
    with sd.OutputStream(RATE, device=dev, channels=2, dtype="float32", callback=feed, latency="high"):
        while True:
            time.sleep(.3); c = seen(*SPAN)
            if not c:
                blank += 1
                if not boot.perf(): gone = True; blank = 9; time.sleep(2)            # no game at the moment
                elif gone or blank > 100:             # it is back, or nothing was found for long: begin afresh, with the addresses of the game that runs now
                    if gone: time.sleep(4)
                    print("starting over:", "the game came back" if gone else "nothing heard", flush=True); os.execv(sys.executable, [sys.executable, "-u", *(f'"{x}"' for x in sys.argv)])
                if blank % 10 == 0:                # moved? look through the game's heap for a buffer of ours
                    for a in range(0x32000000, 0x34800000, 1 << 20):
                        if sum(seen(a, 1 << 20).values()) > 6: SPAN[:] = [a, 1 << 20]; print("buffer at", hex(a), flush=True); break
                if blank > 8 and now: leave(now); now = 0
                continue
            blank = 0; n = c.most_common(1)[0][0]
            jingle = now and not T[now]["loop"] and time.time() - began < min(6, len(decks[-1].a) / RATE if decks else 0)      # at this speed the game cuts its fanfares off: let them ring out
            if n == now or jingle: continue
            leave(now); how = enter(n, now)
            now, began = n, time.time(); print(time.strftime("%H:%M:%S"), T[n]["name"], how, dict(c), flush=True)


if __name__ == "__main__": main()
