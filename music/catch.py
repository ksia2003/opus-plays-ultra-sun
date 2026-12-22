"""catch.py rom moddir : a species table in which everything but legendaries and Ultra Beasts has the best catch rate (255).
Only that byte of each row changes. Runs in WSL beside romls.py; works for Sun/Moon and Ultra Sun/Ultra Moon."""
import os, struct, sys
rom, mod = sys.argv[1:3]; g = {}; here = os.path.dirname(os.path.abspath(sys.argv[0])); sys.argv = ["x", rom, "nothing-matches"]
exec(compile(open(os.path.join(here, "romls.py")).read(), "romls", "exec"), g); f = g["f"]; ROW = 0x54
SPECIAL = {144, 145, 146, 150, 151, 243, 244, 245, 249, 250, 251, *range(377, 387), *range(480, 495), *range(638, 650), *range(716, 722), 772, 773, *range(785, 808)}
BULBA = bytes([45, 49, 49, 45, 65, 65, 11, 3])
path, off, size = next((p, o, z) for p, o, z in g["out"] if p == "/a/0/1/7"); f.seek(off); d = bytearray(f.read(size)); old = bytes(d); assert d[:4] == b"CRAG"
hs = struct.unpack_from("<I", d, 4)[0]; fatb = hs + struct.unpack_from("<I", d, hs + 4)[0]; assert d[fatb:fatb + 4] == b"BTAF", d[fatb:fatb + 4]
data = struct.unpack_from("<I", d, 0x10)[0]; n = struct.unpack_from("<I", d, fatb + 8)[0]; o = fatb + 12; files = []
for _ in range(n):
    bits = struct.unpack_from("<I", d, o)[0]; o += 4
    for b in range(32):
        if bits >> b & 1: s, e, z = struct.unpack_from("<3I", d, o); o += 12; files.append((data + s, z))
rows = [(i, a) for i, (a, z) in enumerate(files) if z == ROW]; big = [(a, z) for a, z in files if z > 100 * ROW]
assert d[files[1][0]:files[1][0] + 8] == BULBA and len(big) == 1 and d[big[0][0] + ROW:big[0][0] + ROW + 8] == BULBA
rows += [(i, big[0][0] + ROW * i) for i in range(big[0][1] // ROW)]; done = kept = 0
for i, a in rows:
    if i == 0 or i in SPECIAL or i > 807 and d[a + 8] <= 3: kept += 1; continue
    d[a + 8] = 255; done += 1
diff = [k for k in range(size) if d[k] != old[k]]; ok = {a + 8 for _, a in rows}; assert set(diff) <= ok, "touched something else"
q = os.path.join(mod, path.strip("/")); os.makedirs(os.path.dirname(q), exist_ok=True); open(q, "wb").write(d)
tot = big[0][0]; print(f"{done} rows set, {kept} left alone, {len(diff)} bytes changed;", {k: (old[tot + ROW * k + 8], d[tot + ROW * k + 8]) for k in (1, 25, 143, 150, 731, 785, 793)})
