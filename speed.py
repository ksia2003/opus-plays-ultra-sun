"""speed.py slot... : loads each save state in turn and prints speed and where a frame's time goes."""
import sys, time, struct; sys.path.insert(0, r"C:\Users\player\poke3ds\t"); from boot import rq, perf
import time
for s in sys.argv[1:]:
    ok = struct.unpack("<I", rq(10, struct.pack("<2I", int(s), 0), to=20, tries=1) or b"\0" * 4)[0]; time.sleep(3.5); perf(); r = []
    for _ in range(3): time.sleep(1.2); r.append(perf())
    p = [sum(x[i] for x in r) / 3 for i in range(9)]; print(f"slot {s} accepted={ok} speed {100*p[8]:.0f}%  frame {1000*p[2]:.1f}ms = svc {1000*p[3]:.1f} ipc {1000*p[4]:.1f} gpu {1000*p[5]:.1f} swap {1000*p[6]:.1f} rest {1000*p[7]:.1f}", flush=True)
