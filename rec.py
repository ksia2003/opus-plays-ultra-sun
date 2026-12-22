"""rec.py name seconds : records what the virtual cable carries (the emulator's sound) into run/<name>.wav"""
import sys, wave, numpy as np, sounddevice as sd
d = [i for i, x in enumerate(sd.query_devices()) if "CABLE Output" in x["name"] and x["max_input_channels"] >= 2]; r = int(sd.query_devices(d[0])["default_samplerate"])
a = sd.rec(int(r * float(sys.argv[2])), r, 2, dtype="int16", device=d[0], blocking=True); f = rf"C:\Users\player\poke3ds\run\{sys.argv[1]}.wav"
with wave.open(f, "wb") as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(r); w.writeframes(a.tobytes())
print(sys.argv[1], r, "Hz loudness", round(float(np.sqrt((a.astype(float) ** 2).mean()))), "peak", int(np.abs(a.astype(int)).max()))
