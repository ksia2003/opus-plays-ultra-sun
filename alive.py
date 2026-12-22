"""alive.py : is the game really running? Prints ALIVE when frames go by, DEAD when the emulator answers nothing or stands still. Runs on the PC."""
import sys, time; sys.path.insert(0, r"C:\Users\player\poke3ds\t"); import boot
n = 0
for _ in range(4):
    p = boot.perf(); n += bool(p and p[0] > 0); time.sleep(.6)
print("ALIVE" if n >= 2 else "DEAD")
