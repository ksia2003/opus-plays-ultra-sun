"""Builds, shows and photographs the OBS scene of the 3DS broadcast.  scene.py build | shot NAME | air | list"""
import subprocess, sys
from obs import call
SCENE, GAME, PAGE, CHAT, SOUND = "Gen7 Live", "Gen7 Game", "Gen7 Overlay", "BB2 Chat C", "BB2 Audio W"      # chat and cable input are shared with the BB2 scenes
# the chat floats over the game, half transparent, and every message leaves after 40 seconds
FADE = "body { background: transparent !important; } #log { opacity: .85; } #log > div { animation: chat-gone 1s ease 40s forwards !important; } #log, #log * { text-align: left !important; justify-content: flex-start !important; align-items: flex-start !important; align-self: flex-start !important; margin-left: 0 !important; margin-right: auto !important; } @keyframes chat-gone { to { opacity: 0; visibility: hidden; } }"
FLAT = dict(boundsType="OBS_BOUNDS_NONE", scaleX=1, scaleY=1, cropLeft=0, cropTop=0, cropRight=0, cropBottom=0, alignment=5)


def build():
    air, scenes, inputs = call([("GetCurrentProgramScene",), ("GetSceneList",), ("GetInputList",)])
    if air.get("currentProgramSceneName") == SCENE and call([("GetStreamStatus",)])[0]["outputActive"]: raise SystemExit("this scene is on air")
    q = [] if SCENE in [s["sceneName"] for s in scenes["scenes"]] else [("CreateScene", dict(sceneName=SCENE))]
    have = [i["inputName"] for i in inputs["inputs"]]
    want = {GAME: ("game_capture", dict(capture_mode="window", window="x:x:azahar.exe", priority=2, capture_cursor=False)),
            PAGE: ("browser_source", dict(is_local_file=True, local_file="C:\\Users\\player\\poke3ds\\overlay\\index.html", width=1920, height=1080, fps=30, shutdown=False, reroute_audio=False, css=""))}
    if q: call(q)
    here = [i["sourceName"] for i in call([("GetSceneItemList", dict(sceneName=SCENE))])[0]["sceneItems"]]; q = []
    for name in (GAME, PAGE, CHAT, SOUND):
        kind, settings = want.get(name, (None, None))
        if name not in have: q.append(("CreateInput", dict(sceneName=SCENE, inputName=name, inputKind=kind, inputSettings=settings, sceneItemEnabled=True)))
        else:
            if settings: q.append(("SetInputSettings", dict(inputName=name, inputSettings=settings, overlay=True)))
            if name not in here: q.append(("CreateSceneItem", dict(sceneName=SCENE, sourceName=name, sceneItemEnabled=True)))
    for r in call(q): assert not (r and "error" in r), r
    ids = {i["sourceName"]: i["sceneItemId"] for i in call([("GetSceneItemList", dict(sceneName=SCENE))])[0]["sceneItems"]}; q = []
    for k, (name, x, y) in enumerate(((GAME, 0, 0), (PAGE, 0, 0), (CHAT, 1014, 85), (SOUND, 0, 0))):
        q += [("SetSceneItemIndex", dict(sceneName=SCENE, sceneItemId=ids[name], sceneItemIndex=k))]
        if name != SOUND: q += [("SetSceneItemTransform", dict(sceneName=SCENE, sceneItemId=ids[name], sceneItemTransform=dict(FLAT, positionX=x, positionY=y, **(dict(cropTop=620 - 230, scaleX=1.5, scaleY=1.5) if name == CHAT else {}))))]
    q += [("SetInputSettings", dict(inputName=CHAT, inputSettings=dict(css=FADE), overlay=True))]
    q += [("PressInputPropertiesButton", dict(inputName=PAGE, propertyName="refreshnocache"))]
    for r in call(q): assert not (r and "error" in r), r


def shot(name="scene"):
    path = "C:\\Users\\player\\poke3ds\\run\\" + name + ".png"; call([("GetSourceScreenshot", dict(sourceName=SCENE, imageFormat="png", imageWidth=1920, imageHeight=1080), path)])
    open(f"/tmp/{name}.png" if len(sys.argv) < 4 else sys.argv[3], "wb").write(subprocess.run(["pc-run", "cat", f"/mnt/c/Users/player/poke3ds/run/{name}.png"], stdin=subprocess.DEVNULL, capture_output=True).stdout)


def listing():
    for i in call([("GetSceneItemList", dict(sceneName=SCENE))])[0]["sceneItems"]: t = i["sceneItemTransform"]; print(i["sourceName"], i["sceneItemEnabled"], [round(t[k]) for k in ("positionX", "positionY", "width", "height", "sourceWidth", "sourceHeight")])


if __name__ == "__main__":
    a = sys.argv[1]
    if a == "build": build(); listing()
    elif a == "shot": shot(*sys.argv[2:3])
    elif a == "air": call([("SetCurrentProgramScene", dict(sceneName=SCENE))])
    elif a == "list": listing()
