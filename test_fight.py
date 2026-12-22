"""The battle reader against made-up screens: the pages no run has met yet, with the words the game's own text files use."""
import boot
boot.procs = lambda: None                    # no emulator here
import fight, game as G, ui
clock = [0.0]                                # made-up time: long waits pass at once, and the same way every run
boot.perf = lambda: None; fight.time = type("T", (), dict(time=staticmethod(lambda: clock[0]), sleep=staticmethod(lambda x: clock.__setitem__(0, clock[0] + x))))
P = lambda t, x, y, screen="top", w=90: dict(text=t, x=x, y=y, screen=screen, w=w, h=20, name="", root=0, addr=0)
low = lambda t, x=160, y=100, w=120: P(t, x, y, "bottom", w)
party = [dict(key=1, name="Aria", species=728, hp=35, max_hp=35, level=11, moves=[55], pp=[25]), dict(key=2, name="Volta", species=736, hp=27, max_hp=27, level=8, moves=[11], pp=[30])]
rec = {0: dict(name="Popplio", species=728, hp=35, max_hp=35), 1: dict(name="Grubbin", species=736, hp=27, max_hp=27), 12: dict(name="Gumshoos", species=735, hp=40, max_hp=40), 18: dict(name="Yungoos", species=734, hp=20, max_hp=20)}
fight._records = lambda: rec; G.party = lambda: party; G.windows = lambda *a: []; fight._command_up = lambda l: False; fight._back = lambda: False
SCREEN, PRESSED, TAPPED = [[]], [], []
ui.scan = lambda *a: (clock.__setitem__(0, clock[0] + .03), SCREEN[0])[1]
fight.press = lambda b, h=0: PRESSED.append(b)
ui.tap = lambda x, y: TAPPED.append((x, y))
plates = [P("Gumshoos", 330, 20), P("Yungoos", 120, 40), P("Aria", 60, 170)]
said = lambda t: P(t, 10, 210, w=380)

SCREEN[0] = plates + [low("Yungoos", 80, 60), low("Gumshoos", 240, 60), low("Aria", 80, 150), low("Volta", 240, 150)]      # a page of targets
b = fight.state(); assert b["menu"] == "target", b; assert [f["name"] for f in b["foes"]] == ["Gumshoos", "Yungoos"], b["foes"]; assert [m["name"] for m in b["mine"]] == ["Aria"]
r = fight._resolve("Water Gun", 20); assert r["outcome"] == "choose_target" and r["targets"] == ["Yungoos", "Gumshoos", "Aria", "Volta"], r
fight._resolve("Water Gun", 3.0, target=2); assert TAPPED[0] == (240, 60), TAPPED; TAPPED.clear()
fight._resolve("Water Gun", 3.0, target="Yungoos"); assert TAPPED[0] == (80, 60), TAPPED; TAPPED.clear()
assert "B" not in PRESSED; fight._to_command(.1); assert "B" in PRESSED; PRESSED.clear()                                    # a second move() finds its way out of the page

rec[0]["hp"] = 0                                                                                                        # the first death, in a wild battle
SCREEN[0] = plates[:1] + [said("Aria fainted!"), low("Use Next Pokémon"), low("Run", y=160)]
r = fight._resolve("Water Gun", 20); assert r["outcome"] == "question" and "Use Next Pokémon" in r["text"] and not PRESSED, (r, PRESSED); assert "1" in fight.FELL and "2" not in fight.FELL
SCREEN[0] = plates[:1] + [low("Which Pokémon will you battle with?", 20, 10), low("Aria", 80, 60), low("Volta", 240, 60)]
r = fight._resolve(None, 20); assert r["outcome"] == "choose_next_pokemon" and r["party"][0]["hp"] == 0, r
rec[0]["hp"] = 35

rec[0].update(hp=21, max_hp=42); SCREEN[0] = plates                                                                     # a level gained in the middle of a battle: the blows after it still show
assert [(m["name"], m["hp"], m["max_hp"]) for m in fight.party_hp()] == [("Aria", 21, 42), ("Volta", 27, 27)] and fight.state()["mine"][0]["hp"] == 21, fight.party_hp()
rec[0]["hp"] = 0; fight.FELL.clear(); [fight._watch_fallen(z) for z in [{}] for _ in range(3)]; assert list(fight.FELL) == ["1"]      # and so does a death
rec[0].update(hp=35, max_hp=35); fight.FELL.clear()

for t in (["Add to your party", "Send to a Box"], ["Switch Pokémon", "Keep Battling"], ["Yes", "No"]):
    SCREEN[0] = [low(x, y=80 + 50 * k) for k, x in enumerate(t)]; r = fight._resolve("throw Poké Ball", 20); assert r["outcome"] == "question" and r["text"] == t and not PRESSED, (r, PRESSED)
REFUSAL = [low("No! You can’t catch any Pokémon until you\nfinish the trial!", 20, 20)]
SCREEN[0] = REFUSAL; r = fight._resolve("throw Poké Ball", 20); assert r["outcome"] == "question" and "trial" in r["said"][0], r      # the page will not go: say so
def press(b, h=0): PRESSED.append(b); SCREEN[0] = plates
fight.press = press; fight._command_up = lambda l: SCREEN[0] is plates; SCREEN[0] = REFUSAL
r = fight._resolve("throw Poké Ball", 20); assert r["outcome"] == "not_allowed" and "trial" in r["said"][0], r

fight._command_up = lambda l: False; rec[12]["name"] = rec[18]["name"] = "Popplio"; party[1]["name"] = "Popplio"        # twins, one of ours not even named
SCREEN[0] = [P("Popplio", 330, 20), P("Popplio", 120, 40), low("Popplio", 80, 60), low("Popplio", 240, 60), low("Aria", 80, 150), low("Popplio", 240, 150)]
b = fight.state(); assert b["menu"] == "target" and len(b["foes"]) == 2, b; q = fight._targets(SCREEN[0], b); assert [(i["x"], i["y"]) for i in q] == [(80, 60), (240, 60), (80, 150), (240, 150)], q
rec[6] = dict(rec[12]); party[1]["name"] = "Volta"; SCREEN[0] = [low("Popplio", 240, 60), low("Popplio", 80, 150), low("Aria", 240, 150)]      # a partner's twin of the foe, name plates gone
b = fight.state(); q = fight._targets(SCREEN[0], b); assert b["menu"] == "target" and (q[0]["x"], q[0]["y"]) == (240, 60), q
print("battle pages ok")
