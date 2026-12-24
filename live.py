"""The broadcast, from the server: YouTube directly, Twitch along with it (OBS starts and stops both together).
  live.py check            what is on air now, changing nothing
  live.py start            make the broadcast in runs/youtube-id public, start OBS, wait until YouTube is live
  live.py keep             run beside the broadcast: brings OBS and its stream back, keeps a recording
  live.py next             begin a new part now
  live.py stop             end the broadcast
YouTube may keep no recording of a live longer than 12 hours. One link for the whole run matters more (the owner 12-22), so there are no parts unless HOURS
is set; the recording is made here instead (record). State: runs/live.json. Never prints keys."""
import datetime, json, subprocess, sys, time, urllib.request
import vote
from obs import PS, call, pc
from poll import HERE, yt
STATE, ID = HERE / "runs/live.json", HERE / "runs/youtube-id"; SCENE, HOURS = "Gen7 Live", None; FILES, moving = "/mnt/d/Videos/Gen7", None; room = video = None; gpu = {}      # room: GB left on the PC's C drive
OBS = "C:\\Users\\player\\.herta-bb2\\broadcast\\start-obs.ps1"
FAIL = (Exception, SystemExit)          # yt.call answers an HTTP error with SystemExit


def log(*a): print(f"{datetime.datetime.now():%m-%d %H:%M:%S}", *a, flush=True)
def load(): return json.loads(STATE.read_text()) if STATE.exists() else {}
def save(s): t = STATE.with_suffix(".tmp"); t.write_text(json.dumps(s, indent=1)); t.replace(STATE)


def broadcast(key, i): return (yt.call("GET", "liveBroadcasts", dict(part="id,snippet,status,contentDetails", id=i), bearer=key).get("items") or [None])[0]
def life(b): return b["status"]["lifeCycleStatus"] if b else None
def receiving(key, stream): return yt.call("GET", "liveStreams", dict(part="id,status", id=stream), bearer=key)["items"][0]["status"]["streamStatus"]
def transition(key, i, to): return yt.call("POST", "liveBroadcasts/transition", dict(part="id,status", id=i, broadcastStatus=to), bearer=key)


def obs_up():
    """OBS running with our scene on; starts it when it is gone. Right after it closed a start can fail, so it is tried again."""
    for n in range(4):
        out = pc(PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", OBS, data="")
        if "already running" in out: break
        log("OBS was down; start:", out.strip()[-80:] or "failed"); time.sleep(4)
    for n in range(20):
        try: now = call([("GetCurrentProgramScene",)])[0].get("currentProgramSceneName"); break
        except (RuntimeError, ValueError, KeyError): time.sleep(2)
    else: raise RuntimeError("OBS gives no answer")
    if now != SCENE: call([("SetCurrentProgramScene", dict(sceneName=SCENE))]); log("scene set to", SCENE)


def sending(): return call([("GetStreamStatus",)])[0]


def send(on):
    if sending()["outputActive"] != on: call([("StartStream" if on else "StopStream",)])
    for _ in range(12):
        time.sleep(2)
        if sending()["outputActive"] == on: return True
    log("OBS stream did not", "start" if on else "stop"); return False


def music():
    """The music player is a program of its own; it is started again if it has died."""
    pc(PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "C:\\Users\\player\\poke3ds\\t\\prio.ps1", data="")      # other work on this PC once slowed the game to a quarter of its speed
    n = pc(PS, "-NoProfile", "-Command", "@(Get-CimInstance Win32_Process | ? { $_.Name -eq 'python.exe' -and $_.CommandLine -like '*music\\play.py*' }).Count", data="").strip()
    if n == "0": log("the music player was gone;", pc(PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "C:\\Users\\player\\poke3ds\\music\\music.ps1", "C:\\Users\\player\\poke3ds\\music\\ultra", data="").strip())


def record():
    """The whole broadcast is kept: an hour a file on the PC, moved to the owner's Drive and only then deleted here. Never in the way of the stream."""
    global moving, room, video, gpu
    c = pc("bash", "-c", "df --output=avail -BG /mnt/c | tail -1", data="").strip().rstrip("G"); room = int(c) if c.isdigit() else None; g = pc("/mnt/c/Windows/System32/nvidia-smi.exe", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits", data="").strip().split(","); video = round(int(g[0]) / int(g[1]), 2) if len(g) == 2 and g[0].strip().isdigit() else None      # the emulator's backups go there
    gpu = {k: int(v) for k, v in (x.strip().split("=") for x in pc(PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", r"C:\Users\player\poke3ds\t\gpu.ps1", data="").splitlines() if x.count("=") == 1)}      # by program: a game on the PC is not the emulator's doing
    seen = sorted(int(x) for x in pc("bash", "-c", "for k in 1 2 3 4 5 6 7; do grep -o '\"fps\": [0-9]*' /mnt/c/Users/player/poke3ds/overlay/data/fps.json; sleep 1.2; done", data="").replace('"fps":', "").split() if x.isdigit())
    if seen: (HERE / "runs/fps.json").write_text(json.dumps(dict(at=time.time(), median=seen[len(seen) // 2], low=seen[0])))
    free = int(pc("bash", "-c", "df --output=avail -BG /mnt/d | tail -1", data="").strip().rstrip("G") or 0); on = call([("GetRecordStatus",)])[0]["outputActive"]
    if free < 20 and on: call([("StopRecord",)]); log("only", free, "GB left on D: recording stopped, the stream goes on")
    if free >= 25 and not on: call([("StartRecord",)]); log("recording;", free, "GB free")
    if moving is None or moving.poll() is not None:
        if moving is not None and moving.returncode: log("moving recordings failed:", moving.returncode, (HERE / "runs/move.log").read_text()[-200:])
        # one file at a time, and patient: Google turns rclone's shared key away now and then, and four files side by side each began again from nothing when the time was up (12-24)
        moving = subprocess.Popen(["pc-run", "bash", "-lc", f"mkdir -p '{FILES}'; flock -n /tmp/gen7-move.lock timeout 5400 rclone --config ~/.config/rclone/drive.conf move '{FILES}' 'drive:Gen7-UltraSun-recordings' --min-age 5m --bwlimit 2M --transfers 1 --low-level-retries 100 --drive-chunk-size 64M --log-level DEBUG --log-file /tmp/gen7-move.log"], stdin=subprocess.DEVNULL, stdout=open(HERE / "runs/move.log", "w"), stderr=subprocess.STDOUT)


def go_live(key, i, stream):
    """Live as soon as the picture arrives: YouTube is told to, since a page that waits in public must not start on its own."""
    for n in range(36):
        time.sleep(5)
        try:
            x = life(broadcast(key, i))
            if x == "live": return True
            if n >= 1 and x in ("ready", "created") and receiving(key, stream) == "active": transition(key, i, "live")
        except FAIL as e: log("waiting:", str(e)[:200])
    log(i, "is", x, "after three minutes"); return False


def start():
    key = yt.token(); i = ID.read_text().strip(); b = broadcast(key, i)
    if life(b) == "complete": raise SystemExit(f"{i} is already over; make a new one with next")
    stream = (HERE / "runs/stream-id").read_text().strip(); yt.call("POST", "liveBroadcasts/bind", dict(part="id,contentDetails", id=i, streamId=stream), bearer=key)
    b["status"]["privacyStatus"] = "public"
    yt.call("PUT", "liveBroadcasts", dict(part="id,status"), dict(id=i, status={k: b["status"][k] for k in ("privacyStatus", "selfDeclaredMadeForKids") if k in b["status"]}), bearer=key)
    obs_up(); send(True); ok = go_live(key, i, stream)
    save(dict(id=i, part=1, title=b["snippet"]["title"], description=b["snippet"].get("description", ""), stream=stream, started=time.time(), wanted=True)); log("live" if ok else "NOT live", f"https://www.youtube.com/watch?v={i}")


def next_part():
    s = load(); key = yt.token(); part = s["part"] + 1; old = broadcast(key, s["id"]); new = broadcast(key, s["pending"]) if s.get("pending") else None
    if life(new) not in ("created", "ready", "live"):
        at = (datetime.datetime.now(datetime.UTC) + datetime.timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        new = yt.call("POST", "liveBroadcasts", dict(part="id,snippet,status,contentDetails"), dict(snippet=dict(title=f"{s['title']} (Part {part})", description=s["description"], scheduledStartTime=at), status=dict(privacyStatus=old["status"]["privacyStatus"] if old else "public", selfDeclaredMadeForKids=False),
                      contentDetails=dict(enableAutoStart=True, enableAutoStop=False, monitorStream=dict(enableMonitorStream=False))), bearer=key); s["pending"] = new["id"]; save(s)
    if life(new) != "live":
        yt.call("POST", "liveBroadcasts/bind", dict(part="id,contentDetails", id=new["id"], streamId=s["stream"]), bearer=key)
        if life(old) == "live": send(False); transition(key, s["id"], "complete")
        send(True)
        if not go_live(key, new["id"], s["stream"]): return False
    s.pop("pending"); s.update(id=new["id"], part=part, started=time.time()); save(s); ID.write_text(new["id"]); log("part", part, f"https://www.youtube.com/watch?v={new['id']}"); return True


def keep(every=20):
    """A part is changed at most three times an hour, a stream that YouTube does not receive restarted at most every 15 minutes: each costs viewers half a minute."""
    deaf = turn = stuck = mute = 0; restarted = tried = killed = gone = 0; last = frames = None; log("keeping")

    def part(name, f):                               # each check for itself: one that fails must not keep the others from being made
        try: return f()
        except FAIL as e: log(f"{name}:", type(e).__name__, str(e)[:200]); return None

    def stream():
        nonlocal frames, stuck
        obs_up(); o = sending(); stuck = stuck + 1 if o["outputActive"] and o["outputTotalFrames"] == frames else 0; frames = o["outputTotalFrames"]
        if not o["outputActive"]: log("the stream had stopped; starting it"); send(True)
        return o

    def youtube():
        nonlocal deaf, restarted, tried
        r = receiving(yt.token(), s["stream"]); deaf = 0 if r == "active" else deaf + 1
        if deaf >= 3 and time.time() - restarted > 900: log("YouTube receives nothing (", r, "); starting the stream again"); send(False); send(True); restarted = time.time(); deaf = 0
        if HOURS and time.time() - s["started"] > HOURS * 3600 and time.time() - tried > 1200: tried = time.time(); next_part()
        return r

    def twitch():
        """Twitch only starts together with the main stream. Its end is noted; the main stream is not broken for it unless it has been away for long."""
        nonlocal gone, restarted
        q = json.dumps(dict(query=f'{{user(login:"{vote.CHANNEL}"){{stream{{type}}}}}}')).encode()
        if json.load(urllib.request.urlopen(urllib.request.Request("https://gql.twitch.tv/gql", q, {"Client-Id": "kimne78kx3ncx6brgo4mv6wki5h1ko"}), timeout=8))["data"]["user"]["stream"]: gone = 0; return
        gone += 1
        if gone == 3: log("Twitch has been off for three looks")
        if gone >= 10 and time.time() - restarted > 3600: log("Twitch stays off: starting the stream again, YouTube loses half a minute"); send(False); send(True); restarted = time.time(); gone = 0
    while True:
        s = load(); turn += 1
        if s.get("wanted"):
            o = part("obs", stream)
            if o is None: time.sleep(3); o = part("obs again", stream)
            mute = mute + 1 if o is None else 0      # no answer from OBS while the PC itself answers
            if (mute >= 5 or stuck >= 4) and time.time() - killed > 1200 and part("pc", lambda: pc("echo", "here", data="").strip()) == "here":
                log("OBS is there but does nothing; it is closed and started again"); part("close", lambda: pc(PS, "-NoProfile", "-Command", "Stop-Process -Name obs64 -Force", data="")); killed = time.time(); mute = stuck = 0; time.sleep(4); continue
            if turn % 3 == 0:                        # YouTube is asked once a minute: its questions are counted
                r = part("youtube", youtube); now = (r, bool(o and o["outputActive"]))
                if now != last: log("youtube", r, "| obs sending", now[1], "| skipped frames", o and o["outputSkippedFrames"], "of", o and o["outputTotalFrames"]); last = now
                part("music", music); part("twitch", twitch)
                (HERE / "runs/pulse.json").write_text(json.dumps(dict(at=time.time(), youtube=r, sending=now[1], skipped=o and o["outputSkippedFrames"], frames=o and o["outputTotalFrames"], c_free=room, video=video, gpu=gpu)))
            if turn % 15 == 0 or turn == 3: part("recording", record)
        time.sleep(every)


def check():
    key = yt.token(); i = ID.read_text().strip(); b = broadcast(key, i); s = load(); o = sending()
    print("youtube", i, life(b), b["status"]["privacyStatus"], b["snippet"]["title"], "| receives:", receiving(key, b["contentDetails"]["boundStreamId"])); print("obs", o); print("state", {k: v for k, v in s.items() if k not in ("description", "stream")})


def stop():
    s = load(); s["wanted"] = False; save(s); send(False); key = yt.token()
    if life(broadcast(key, s["id"])) == "live": transition(key, s["id"], "complete")
    log("ended")


if __name__ == "__main__": dict(check=check, start=start, keep=keep, next=next_part, stop=stop)[sys.argv[1]]()
