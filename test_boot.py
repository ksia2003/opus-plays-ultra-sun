"""The frame meter against a made-up emulator that answers only its question."""
import json, os, socket, struct, tempfile, threading, time
import boot
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.bind(("127.0.0.1", 0)); boot.A = s.getsockname(); asked = []
def emulator():
    while True:
        d, a = s.recvfrom(100); v, k, t, n = struct.unpack_from("<4I", d); asked.append(t)
        s.sendto(struct.pack("<4I", v, k - 1, t, 80) + bytes(80), a); s.sendto(struct.pack("<4I", v, k, t, 80) + struct.pack("<10d", 177.4, 87, 0, 0, 0, 0, 0, 0, 2.96, 0), a)      # a late answer first
threading.Thread(target=emulator, daemon=True).start(); f = os.path.join(tempfile.mkdtemp(), "fps.json"); end = []
t = threading.Thread(target=boot.meter, args=(f, .02, lambda: bool(end))); t.start()
for _ in range(100):
    time.sleep(.02)
    if os.path.exists(f): break
d = json.load(open(f)); assert d["fps"] == 177 and abs(d["at"] - time.time()) < 3, d
end.append(1); t.join(); n = len(asked); assert boot.perf()[8] == 2.96 and len(asked) == n      # nobody asks a second time
boot.latest[0] -= 10; assert boot.perf()[0] == 177.4 and len(asked) == n + 1                    # the meter has gone quiet: ask for ourselves
print("meter ok")
