"""Everything the player owns on one sheet, for thinking the team over: only what the game's own summary screens show."""
import menu, pcbox
import game as G
N = menu.N
TYPES = "Normal Fighting Flying Poison Ground Rock Bug Ghost Steel Fire Water Grass Electric Psychic Ice Dragon Dark Fairy".split()
NATURES = "Hardy Lonely Brave Adamant Naughty Bold Docile Relaxed Impish Lax Timid Hasty Serious Jolly Naive Modest Mild Quiet Bashful Rash Calm Gentle Sassy Careful Quirky".split()
STATS = "Attack Defense Speed Sp.Atk Sp.Def".split()


def need(growth, n):
    """Experience it takes to be level n."""
    c = n ** 3
    if growth == 1: return c * (100 - n) // 50 if n < 50 else c * (150 - n) // 100 if n < 68 else c * ((1911 - 10 * n) // 3) // 500 if n < 98 else c * (160 - n) // 100
    if growth == 2: return c * ((n + 1) // 3 + 24) // 50 if n < 15 else c * (n + 14) // 50 if n < 36 else c * (n // 2 + 32) // 50
    return {0: c, 3: 6 * c // 5 - 15 * n * n + 100 * n - 140, 4: 4 * c // 5, 5: 5 * c // 4}[growth]


def level(m):
    g = N["dex"][m["species"]][1]; return max([1] + [n for n in range(2, 101) if need(g, n) <= m["exp"]])


def line(m, **more):
    a, b, _, _ = N["dex"][m["species"]]; up, down = divmod(m["nature"], 5)
    out = dict(name=m["name"], species=N["species"][m["species"]], types=[TYPES[t] for t in dict.fromkeys((a, b))], level=m.get("level") or level(m), nature=NATURES[m["nature"]] + (f" (+{STATS[up]} -{STATS[down]})" if up != down else ""),
               ability=N["abilities"][m["ability"]], holds=N["items"][m["item"]] if m["item"] else None, moves=[N["moves"][k] for k in m["moves"]])
    if "stats" in m: out.update(hp=f'{m["hp"]}/{m["max_hp"]}', stats={k: v for k, v in m["stats"].items()})
    return dict(out, **more)


def sheet(fallen=lambda m: False):
    return dict(team=[line(m, slot=i + 1, **({"fallen": True} if fallen(m) else {})) for i, m in enumerate(G.party())], boxed=[line(m) for m in pcbox.boxed() if not m["egg"] and not fallen(m)], bag={k: dict(v) for k, v in menu.bag().items() if v})
