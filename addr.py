"""Where each game keeps things. Everything that differs between games lives here and nowhere else; the running game picks its own row."""
from types import SimpleNamespace as Row
import os
from boot import procs

SUN = Row(name="Pokemon Sun", POS=0x30382544, PARTY=0x34195E10, ACTORS=0x34199198, ACTOR_SIZE=0x4C4, ACTOR_MARK=0x1C, BAG=0x330D5934, MONEY=0x330D8FC0, BOX=0x330D9838, CURRENT_BOX=0x330D982F, SIDES=0x30009750, FOE=0x32A69CBC,
          BANNER=None, ZONE=None, THINGS=None, DOORS=None, POCKETS=dict(medicine=(0xB48, 64), items=(0, 430), tms=(0x998, 108), berries=(0xC48, 72), key=(0x6B8, 184), z=(0xD68, 30)), SAVED_AT=0xE08, LABELS=None, TAB_Y=10, BALL_Y=70, MUSIC=(0x32FF0000, 0x20000))
# party, boxes, battle records from Citra-Tracker-v2 and NuzlockeTracker; bag and money follow from how much longer the save blocks are than Sun's (PKHeX SaveBlockAccessor7)
ULTRA_SUN = Row(name="Pokemon Ultra Sun", POS=0x303A55A8, PARTY=0x33F7FA44, ACTORS=0x33F82E68, ACTOR_SIZE=0x4D8, ACTOR_MARK=0xC, BAG=0x33011934, MONEY=0x33015210, BOX=0x33015AB0, CURRENT_BOX=0x33015AA7, SIDES=0x30009750, FOE=0x33F7FA44 - 30000000 + 7011648, BANNER=(0x31200000, 0x100000), ZONE=0x303B74B8, THINGS=(0x7B2848, 0x30380000, 0x100000), DOORS=0x300008B4, POCKETS=dict(medicine=(0xB74, 60), items=(0, 427), tms=(0x9C4, 108), berries=(0xC64, 67), key=(0x6AC, 198), z=(0xD70, 35), rotom=(0xDFC, 11)), SAVED_AT=0xE50, TAB_Y=228, BALL_Y=62, LABELS=dict(pokemon="POKÉMON", bag="BAG", save="SAVE"), MUSIC=(0x32F00000, 0x200000))
GAMES = {0x0004000000164800: SUN, 0x00040000001B5000: ULTRA_SUN}


def _running():
    for _, title, _ in procs() or []:
        if int(title, 16) in GAMES: return GAMES[int(title, 16)]
    return GAMES[int(os.environ.get("GEN7_TITLE", "0x0004000000164800"), 16)]


A = _running()
