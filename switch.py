"""switch.py : from one YouTube broadcast to the next on the same stream, without stopping OBS. The next one waits in runs/next.json."""
from live import *
key = yt.token(); n = json.loads((HERE / "runs/next.json").read_text()); s = load(); old = broadcast(key, n["old"])
if life(broadcast(key, n["id"])) != "live": transition(key, n["id"], "live")
for _ in range(24):
    if life(broadcast(key, n["id"])) == "live": break
    time.sleep(2.5)
else: raise SystemExit("the next one did not go live; the old one goes on")
s.update(id=n["id"], part=1, title=broadcast(key, n["id"])["snippet"]["title"], started=time.time()); save(s); ID.write_text(n["id"]); log("live: https://www.youtube.com/watch?v=" + n["id"])
if life(old) == "live": transition(key, n["old"], "complete"); log("closed", n["old"])
v = yt.call("GET", "videos", dict(part="snippet", id=n["old"]), bearer=key)["items"][0]["snippet"]; v["title"] = "Rehearsal: " + v["title"][:85]
yt.call("PUT", "videos", dict(part="snippet"), dict(id=n["old"], snippet={k: v[k] for k in ("title", "description", "categoryId", "tags", "defaultLanguage") if k in v}), bearer=key); log("renamed the rehearsal")
