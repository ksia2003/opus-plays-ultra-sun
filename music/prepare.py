"""prepare.py rom out moddir : for every streamed track of a decrypted 3DS Pokemon cartridge image
  out/<n>.pcm + tracks.json   the music itself (16-bit stereo), with rate and loop points
  moddir/<same path>          a silent stand-in that carries the track's number, so that the game keeps its cries and effects
                              while the player beside it (play.py) supplies the music at its true speed
Runs in WSL (needs ffmpeg)."""
import json, os, struct, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
rom, out, mod = sys.argv[1:4]; g = {}; argv, sys.argv = sys.argv, ["x", rom, "nothing-matches"]
exec(compile(open(os.path.join(os.path.dirname(os.path.abspath(argv[0])), "romls.py")).read(), "romls", "exec"), g); f = g["f"]
u32 = lambda d, o: struct.unpack_from("<I", d, o)[0]
MARK = 0xA0                                        # sixteen nibbles of 0/1 per frame: far below hearing, and unlike any real music


def frame(n):
    """One 8-byte ADPCM frame, scale 1, holding the track number twice in the low bits of its samples."""
    bits = [(n >> k) & 1 for k in range(12)] + [1, 0]; return bytes([0] + [bits[i] << 4 | bits[i + 1] for i in range(0, 14, 2)])


def one(job):
    n, (p, o, z) = job
    with open(rom, "rb") as r: r.seek(o); d = r.read(z)
    if d[:4] != b"CSTM": return None
    info = d.find(b"INFO", 0x40); s = info + 8 + u32(d, info + 12)       # stream info
    codec, loop, ch = d[s], d[s + 1], d[s + 2]; rate, start, end = struct.unpack_from("<3I", d, s + 4); data = d.find(b"DATA", info) + 0x20
    quiet = bytearray(d); body = len(d) - data; quiet[data:] = (frame(n) * (body // 8 + 1))[:body]
    q = os.path.join(mod, p.strip("/")); os.makedirs(os.path.dirname(q), exist_ok=True); open(q, "wb").write(quiet)
    t = os.path.join(out, f"{n}.bcstm"); open(t, "wb").write(d); pcm = os.path.join(out, f"{n}.pcm")
    e = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", t, "-map", "0:a:0", "-ac", "2", "-f", "s16le", pcm], capture_output=True, text=True).stderr; os.remove(t)
    return dict(n=n, name=os.path.basename(p).split(".")[0], rate=rate, loop=bool(loop), start=start, end=end, channels=ch, codec=codec, error=e[-120:] if not os.path.exists(pcm) else "")


os.makedirs(out, exist_ok=True); jobs = list(enumerate([x for x in g["out"] if x[0].endswith(".bcstm")], 1))
with ThreadPoolExecutor(3) as ex: rows = [r for r in ex.map(one, jobs) if r]
json.dump(rows, open(os.path.join(out, "tracks.json"), "w")); print(len(rows), "tracks", sum(bool(r["error"]) for r in rows), "failed", [r for r in rows if r["name"] in ("bgm_nj_r01", "bgm_nj_vs_trainer", "me_nj_item")])
