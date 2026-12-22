"""Lists (or extracts) files of a decrypted 3DS cartridge image's RomFS.  romls.py rom [needle] [outdir]"""
import struct, sys, os
f = open(sys.argv[1], "rb"); rd = lambda o, n: (f.seek(o), f.read(n))[1]; u = lambda b, o=0: struct.unpack_from("<I", b, o)[0]
ncch = u(rd(0x120, 4)) * 0x200; h = rd(ncch, 0x200); assert h[0x100:0x104] == b"NCCH", h[0x100:0x104]
rom = ncch + u(h, 0x1B0) * 0x200; iv = rd(rom, 0x60); assert iv[:4] == b"IVFC", iv[:4]
size = lambda k: struct.unpack_from("<Q", iv, 0x14 + 0x18 * k)[0]; blk = 1 << u(iv, 0x4C); l3 = rom + ((0x60 + u(iv, 8) + blk - 1) // blk) * blk      # level 3 follows the master hash
H = rd(l3, 0x28); _, dho, dhl, dmo, dml, fho, fhl, fmo, fml, fdo = struct.unpack("<10I", H); D, F = rd(l3 + dmo, dml), rd(l3 + fmo, fml); out = []
def walk(o, path):
    _, sib, child, file, _, nl = struct.unpack_from("<6I", D, o); name = D[o + 24:o + 24 + nl].decode("utf-16le"); p = path + name + "/" if name else "/"
    while file != 0xFFFFFFFF:
        _, fs, fo, fz, _, nl = struct.unpack_from("<IIQQII", F, file); out.append((p + F[file + 32:file + 32 + nl].decode("utf-16le"), l3 + fdo + fo, fz)); file = fs
    while child != 0xFFFFFFFF: walk(child, p); child = u(D, child + 4)
walk(0, ""); need = sys.argv[2] if len(sys.argv) > 2 else ""
for p, o, z in out:
    if need in p:
        print(z, p)
        if len(sys.argv) > 3: os.makedirs(sys.argv[3], exist_ok=True); open(os.path.join(sys.argv[3], p.strip("/").replace("/", "__")), "wb").write(rd(o, z))
