"""places.py rom : which place name every zone of the map shows, as {zone: number of the name}. Runs in WSL beside romls.py."""
import json, os, struct, sys
rom = sys.argv[1]; g = {}; here = os.path.dirname(os.path.abspath(sys.argv[0])); want = [int(x) for x in sys.argv[2:]]; sys.argv = ["x", rom, "nothing-matches"]
exec(compile(open(os.path.join(here, "romls.py")).read(), "romls", "exec"), g); f = g["f"]
def garc(path):
    off, size = next((o, z) for p, o, z in g["out"] if p == path); f.seek(off); d = f.read(size); hs = struct.unpack_from("<I", d, 4)[0]; fatb = hs + struct.unpack_from("<I", d, hs + 4)[0]
    data = struct.unpack_from("<I", d, 0x10)[0]; n = struct.unpack_from("<I", d, fatb + 8)[0]; o = fatb + 12; r = []
    for _ in range(n):
        bits = struct.unpack_from("<I", d, o)[0]; o += 4
        for b in range(32):
            if bits >> b & 1: s, e, z = struct.unpack_from("<3I", d, o); o += 12; r.append(d[data + s:data + s + z])
    return r
def lz11(b):
    """Nintendo's LZ11."""
    n = int.from_bytes(b[1:4], "little"); i = 4; out = bytearray()
    while len(out) < n:
        flags = b[i]; i += 1
        for k in range(7, -1, -1):
            if len(out) >= n: break
            if not flags >> k & 1: out.append(b[i]); i += 1; continue
            t = b[i] >> 4
            if t == 0: l = ((b[i] & 15) << 4 | b[i + 1] >> 4) + 0x11; d = (b[i + 1] & 15) << 8 | b[i + 2]; i += 3
            elif t == 1: l = ((b[i] & 15) << 12 | b[i + 1] << 4 | b[i + 2] >> 4) + 0x111; d = (b[i + 2] & 15) << 8 | b[i + 3]; i += 4
            else: l = t + 1; d = (b[i] & 15) << 8 | b[i + 1]; i += 2
            for _ in range(l): out.append(out[-d - 1])
    return bytes(out)
z = lz11(garc("/a/0/7/7")[0]); ROW = 0x54; assert len(z) % ROW == 0
if want:
    for w in want: print(w, z[w * ROW:w * ROW + ROW].hex(" ", 4))
else: print(json.dumps({k: struct.unpack_from("<I", z, k * ROW + 0x1C)[0] for k in range(len(z) // ROW)}))
