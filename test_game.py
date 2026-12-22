"""People and items on the map, read from a made-up memory laid out like Ultra Sun's."""
import os, struct
os.environ["GEN7_TITLE"] = "0x00040000001B5000"
import boot
boot.procs = lambda: None                    # no emulator here
import game as G
A = G.A; mem = {}
def put(a, fmt, *v):
    for k, b in enumerate(struct.pack("<" + fmt, *v)): mem[a + k] = b
G.rd = lambda a, n: bytes(mem.get(a + k, 0) for k in range(n))
def person(i, x, y, z, there=1, shown=1.0): b = A.ACTORS + i * A.ACTOR_SIZE; put(b - 0xC, "I", 0x308B0000 * there); put(b, "3f", x, y, z); put(b + 0x30, "f", shown)
person(0, 3858, 4, 2839); person(4, 2383, 4, 2479); person(5, 3780, 49, 1611); person(6, 3602, 4, 3017, shown=0); person(7, 500, 4, 500, there=0); person(8, 1889, 900, 1595)
assert [i for i, _ in G.actors((2000, 4, 2000))] == [0, 4, 5], G.actors((2000, 4, 2000))      # not the hidden one, the empty place, or another floor

A.THINGS = (0x7B2848, 0x30380000, 0x1000)
def thing(n, x, z, there=1, model=G.BALL, rec=True):
    a, r = 0x30380100 + 0x100 * n, 0x31A80000 + 0x40 * n; put(a, "I", 0x7B2848); put(a + 0x10, "I3f", there, x, 0, z); put(a + 0x4C, "I", r)
    if rec: put(r + 4, "3f", x, 0, z); put(r + 0x30, "I", model)
thing(0, 100, 200, model=0x65); thing(1, 300, 400, rec=False); thing(2, 500, 600, there=0); thing(3, 700, 800)
assert G.items() == [(3, (700.0, 0.0, 800.0))], G.items()      # not a door, one that cannot be read, or one already taken; the id counts them all
print("map ok")
