import os, tempfile
from nuzlocke import Rules
f = os.path.join(tempfile.mkdtemp(), "nuz.json"); r = Rules(f); mon = lambda k, hp, name="Ember", sp="Litten", lv=9: dict(key=k, hp=hp, name=name, species=sp, level=lv)
A, B = mon(1, 20), mon(2, 0, "Tiki", "Pikipek")
assert r.see_party([A]) == [] and r.lost([A], []) is None
assert r.see_party([A, B], "Route 1")[0]["name"] == "Tiki" and r.see_party([A, B]) == []                  # falls once
healed = dict(B, hp=15, name="Renamed"); assert "fallen" in r.switch(healed) and r.switch(A) is None          # a rest or a new name does not bring it back
assert r.item("Revive", B) and r.item("Potion", healed) and r.item("Potion", A) is None and "Renamed" in r.heal([A, healed]) and r.heal([A]) is None
assert r.meet(8, "Yungoos", 50, balls=0) is False and "8" not in r.places                                    # nothing counts before there are balls
assert r.meet(8, "Pikipek", 51, 5) is False and "already own" in r.ball() and "8" not in r.places            # a double does not use the place up
assert r.meet(8, "Grubbin", 52, 5) is True and r.ball() is None; r.over(caught=False)
assert r.meet(8, "Grubbin", 52, 5) is False and r.ball(); r.over(False)                                      # its one chance is gone
assert r.meet(8, "Wingull", 53, 5) is False and "first" in r.ball(); r.over(False)
assert r.meet(24, "Wingull", 54, 5) is True; r.over(caught=True); assert r.places["24"]["end"] == "caught" and r.meet(24, "Abra", 55, 5) is False; r.over(False)
assert r.meet(0, "Abra", 56, 5) is None and r.ball() is None                                                 # unknown place: not judged
assert r.meet(30, "Zubat", 60, balls=0) is True and r.places["30"]["end"] == "open"; r.over(False); assert r.meet(30, "Abra", 61, 5) is False; r.over(False)      # running dry is no excuse
T = "Verdant Cavern - Trial Site"; assert Rules.trial_on(T, set()) and not Rules.trial_on(T, {"Normalium Z"}) and not Rules.trial_on("Brooklet Hill", set()) and not Rules.trial_on(None, set())
assert r.meet(T, "Rattata", 70, 5, closed=True) is False and T not in r.places and "trial" in r.ball(); r.over(False)      # the game itself allows no catch: the place stays open
assert r.meet(T, "Rattata", 71, 5) is True and r.ball() is None; r.over(True); r.see_boxed([mon(71, 9, "Pip", "Rattata")]); assert r.meet(40, "Rattata", 72, 5) is False; r.over(False)      # one sent to a box is owned
assert r.meet(41, "Diglett", 80, 5) is True; r.over(caught=False); assert r.places["41"]["end"] == "gone"; r.see_party([mon(80, 21, "Goldie", "Diglett")]); assert r.places["41"]["end"] == "caught"      # full team: it was put away only after the battle
P = "Brooklet Hill"; assert not r.closed_at(P, {"Normalium Z"}) and r.meet(P, "Wishiwashi", 90, 5) is True and r.refused({"Normalium Z"}) and P not in r.places and "trial" in r.ball(); r.over(False); assert P not in r.places      # a trial nobody told us of: the ball is refused
assert Rules(f).closed_at(P, {"Normalium Z"}) and r.meet(P, "Dewpider", 91, 5, closed=r.closed_at(P, {"Normalium Z"})) is False and P not in r.places and not r.refused(set()); r.over(False)      # remembered over a restart, for the next ones too
assert not r.closed_at(P, {"Normalium Z", "Waterium Z"}) and r.meet(P, "Dewpider", 92, 5) is True and r.ball() is None; r.over(True)      # the crystal ends it
assert r.meet(P, "Magikarp", 93, 5) is False and not r.refused(set()); r.over(False)                          # a used place is not given back
s = Rules(f); assert "2" in s.dead and s.places["24"]["end"] == "caught" and s.switch(B)                     # survives a restart
assert s.lost([B], [A]) == "whiteout" and s.lost([B], []) == "over" and s.lost([A, B], []) is None
print("nuzlocke rules ok")
q = Rules(os.path.join(tempfile.mkdtemp(), "n.json")); q.caught("Route 8", "Wimpod", 7); assert q.places["Route 8"] == dict(species="Wimpod", key="7", end="caught") and q.meet("Route 8", "Fletchling", 8, 5) is False; q.over(False)      # caught before anybody had seen what kind of battle it was
q.caught("Route 9", "Wimpod", 7); q.caught("Route 8", "Abra", 9); assert "Route 9" not in q.places and q.places["Route 8"]["key"] == "7"; q.caught(None, "Abra", 10); assert len(q.places) == 1
print("late catches ok")
