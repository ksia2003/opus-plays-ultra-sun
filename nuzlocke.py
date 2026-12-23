"""Nuzlocke rules, kept by the harness: what has fallen stays fallen, one catch a place, every catch named.
Pure bookkeeping: it is told what the game shows and answers whether a command may go ahead. The host asks it before acting."""
import json, os

TRIALS = {"Verdant Cavern": "Normalium Z", "Brooklet Hill - Totem’s Den": "Waterium Z", "Wela Volcano Park - Totem’s Den": "Firium Z", "Lush Jungle": "Grassium Z", "Hokulani Observatory": "Electrium Z", "Thrifty Megamart": "Ghostium Z"}      # the game allows no catch there until the trial is passed, and each trial ends with its crystal
REVIVE = {"Revive", "Max Revive", "Revival Herb", "Sacred Ash", "Max Honey"}


class Rules:
    def __init__(self, file):
        self.file = file
        try: d = json.load(open(file, encoding="utf-8"))
        except (OSError, ValueError): d = {}
        self.dead, self.places, self.owned, self.battle = d.get("dead", {}), d.get("places", {}), d.get("owned", {}), None; self.armed = d.get("armed", False)      # has ever had a ball
        self.shut = d.get("shut", {})      # places where the game refused a ball, with the Z-Crystals owned then

    def save(self):
        with open(self.file + ".new", "w", encoding="utf-8") as f: json.dump(dict(dead=self.dead, places=self.places, owned=self.owned, armed=self.armed, shut=self.shut), f, ensure_ascii=False)
        os.replace(self.file + ".new", self.file)

    # -------------------------------------------------- what the game shows
    def see_party(self, party, where=None):
        """Call after everything that can hurt or heal. A Pokemon is known by its own constant, not by its name or slot. Returns the newly fallen."""
        new = []
        for m in party:
            k = str(m["key"]); self.owned[k] = dict(name=m["name"], species=m["species"])
            if m["hp"] == 0 and k not in self.dead: self.dead[k] = dict(name=m["name"], species=m["species"], level=m["level"], where=where); new.append(self.dead[k])
        for p in self.places.values():
            if p["end"] != "caught" and p["key"] in self.owned: p["end"] = "caught"      # also when the battle was closed before the catch had been put anywhere (a full team is asked first)
        if new or party: self.save()
        return new

    @staticmethod
    def trial_on(place, items): return any(str(place).startswith(p) and z not in items for p, z in TRIALS.items())

    def closed_at(self, place, items):
        """No catch is allowed here now: a trial known beforehand, or one the game showed by refusing a ball, until another crystal is owned (each trial ends with one)."""
        return self.trial_on(place, items) or self.shut.get(str(place)) == sorted(items)

    def refused(self, items):
        """The game let no ball be thrown at the one that could have been caught: it was never this place's chance, and nor are the next ones while the trial lasts."""
        b = self.battle; p = b and self.places.get(str(b["place"]))
        if not p or p["key"] != b["key"] or p["end"] != "open": return False
        del self.places[str(b["place"])]; self.shut[str(b["place"])] = sorted(items); b.update(may=False, why="trial"); self.save(); return True

    def meet(self, place, species, key, balls, number=None, closed=False):
        """A wild battle began. The first Pokemon met in a place is the one that may be caught there; a species already owned does not use the place up,
        and nothing counts before the first ball is in the bag. From then on every place counts, balls left or not: coming without any is the player's own
        doing, and must not be a way to look around for free. closed: the game itself allows no catch now (a trial is on, or this is a totem), so nobody met here
        is the first of the place. Returns whether this one may be caught."""
        self.battle = dict(place=place, key=str(key), may=False)
        if not place: self.battle.update(may=None); return None      # the place could not be read: do not guess, let it pass and say so
        self.armed = self.armed or bool(balls); p = self.places.get(str(place))
        if p: self.battle["may"] = p["key"] == str(key) and p["end"] == "open"
        elif closed: self.battle["why"] = "trial"
        elif not self.armed: pass
        elif any(o["species"] in (species, number) for o in self.owned.values()): self.battle["why"] = "already own one"
        else: self.places[str(place)] = dict(species=species, key=str(key), end="open"); self.battle.update(may=True, new=True); self.save()
        return self.battle["may"]

    def see_boxed(self, boxed):
        """A catch that went straight to a box is ours too."""
        for m in boxed: self.owned.setdefault(str(m["key"]), dict(name=m["name"], species=m["species"]))
        for p in self.places.values():
            if p["key"] in self.owned: p["end"] = "caught"
        self.save()

    def moved(self, key, place):
        """The catch written under a wrong place goes to the right one. True when something had to be moved."""
        was = next((k for k, p in self.places.items() if p["key"] == str(key)), None)
        if was is None or was == place: return False
        self.places[place] = self.places.pop(was); self.save(); return True

    def caught(self, place, species, key):
        """Written down whatever was known when the battle began: a catch always uses its place."""
        if place and str(place) not in self.places and all(p["key"] != str(key) for p in self.places.values()): self.places[str(place)] = dict(species=species, key=str(key), end="caught"); self.save()

    def called(self, key):
        """An ally the wild one called in is never the first of its place."""
        if self.battle: self.battle["ally"] = str(key)

    def mistaken(self):
        """It was a trainer's all along: the place is as open as before."""
        b, self.battle = self.battle, None
        if b and b.get("new") and self.places.get(str(b["place"]), {}).get("end") == "open": del self.places[str(b["place"])]; self.save()

    def over(self, caught):
        p = self.battle and self.places.get(str(self.battle["place"]))
        if p and p["key"] == self.battle["key"] and p["end"] == "open": p["end"] = "caught" if caught else "gone"; self.save()
        self.battle = None

    # -------------------------------------------------- may this command go ahead? None, or the reason why not
    def switch(self, m): return f"{m['name']} has fallen and is out of this run" if str(m["key"]) in self.dead else None
    def item(self, name, m=None): return f"{name} would bring back the fallen; not in this run" if name in REVIVE else self.switch(m) if m else None

    def ball(self):
        if not self.battle or self.battle["may"] in (True, None): return None
        if self.battle.get("why") == "trial": return "the game lets nobody be caught during a trial, nor a totem ever; this battle does not use up the place"
        return "you already own this species, so it does not count as this place's catch and may not be caught" if self.battle.get("why") else "only the first Pokemon met in each place may be caught, and this is not it"

    def heal(self, party): f = [m["name"] for m in party if str(m["key"]) in self.dead]; return "put the fallen in a PC box first: " + ", ".join(f) if f else None
    def alive(self, mons): return [m for m in mons if str(m["key"]) not in self.dead]

    def lost(self, party, boxed):
        """None while the team stands; "whiteout" when only boxed ones are left; "over" when nobody is."""
        return None if self.alive(party) or not self.dead else "whiteout" if self.alive(boxed) else "over"
