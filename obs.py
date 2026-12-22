"""OBS from the server: call([("GetSceneList", {}), ...]) runs the requests on the PC in order and returns the replies."""
import json, subprocess, uuid
PS = "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"; T = "/mnt/c/Users/player/poke3ds/t"


def pc(*args, data=None, seconds=60): return subprocess.run(["pc-run", *args], input=data, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=seconds).stdout


def call(requests):
    name = f"_obs-{uuid.uuid4().hex[:8]}.json"
    pc("tee", f"{T}/{name}", data=json.dumps([dict(type=r[0], data=r[1] if len(r) > 1 else {}, save=r[2] if len(r) > 2 else None) for r in requests], ensure_ascii=False))
    out = pc(PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "C:\\Users\\player\\poke3ds\\t\\obs.ps1", "-Requests", "C:\\Users\\player\\poke3ds\\t\\" + name, data="", seconds=130); pc("rm", "-f", f"{T}/{name}", data="")
    rows = [json.loads(x) for x in out.splitlines() if x.startswith("{")]
    if len(rows) != sum(r[0] != "Sleep" for r in requests): raise RuntimeError(out[-1500:] or "no answer from OBS")
    return [r["reply"] for r in rows]
