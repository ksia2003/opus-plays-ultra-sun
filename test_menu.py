"""Using an item in the field, against a made-up bag: the first touch is missed, and the next page's question holds the button's own words."""
import boot
boot.procs = lambda: None                    # no emulator here
import menu, ui, game as G
clock = [0.0]; sleep = lambda x: clock.__setitem__(0, clock[0] + x)
menu.time = type("T", (), dict(time=staticmethod(lambda: clock[0]), sleep=staticmethod(sleep)))
low = lambda t, x, y: dict(text=t, x=x, y=y, screen="bottom", w=100, h=20, name="", root=0, addr=0)
def run(misses, deaf):
    st = dict(page="menu", hp=22, taps=[], a=0); clock[0] = 0.0
    def look():
        sleep(.02)
        if st["page"] == "menu": return [low("What do you want to do with\nthe Potion?", 6, 24), low("Use this item", 295, 139), low("Give to Pokémon", 295, 167)]
        if st["page"] == "who": return [low("Which Pokémon do you\nwant to use this item on?", 317, 4), low("Aria", 40, 12)]
        if st["page"] == "said": return [low("Aria’s HP was restored", 20, 20)]
        return []
    def tap(x, y):
        st["taps"].append((x, y))
        if st["page"] == "menu" and len(st["taps"]) > misses and y == 139: st["page"] = "who"
    def press(b, h=0):
        if b != "A": return
        if st["page"] == "who":
            st["a"] += 1
            if st["a"] > deaf: st.update(page="said", hp=37)
        elif st["page"] == "said": st["page"] = "field"
    menu.look = ui.scan = look; ui.tap = tap; menu.press = press; menu._open_item = lambda n: (True, None); menu.close_all = lambda: True
    menu.in_field = lambda: st["page"] == "field"; menu.bag = lambda: dict(medicine=[("Potion", 5)])
    G.party = lambda: [dict(name="Aria", hp=st["hp"], level=12, pp=[1], moves=[1])]
    return menu.use_item("Potion", 1), st
for misses in (0, 1, 2):
    for deaf in (0, 1, 2):
        r, st = run(misses, deaf); assert r["outcome"] == "used" and all(t == (295, 139) for t in st["taps"]) and len(st["taps"]) == misses + 1, (misses, deaf, r, st)
print("bag ok")
