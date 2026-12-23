"""What the player's code may do: the game commands, plain Python, and a few harmless modules. No files, network, processes or
Python internals, so that nothing written by others (chat, game text) can be turned against the PC through the player.
Allow-lists only. This keeps honest code in and casual tricks out; it is not a wall against a determined expert."""
import ast, builtins, json, math, random, re
from types import SimpleNamespace

SAFE = """abs all any bool chr dict divmod enumerate filter float frozenset int isinstance iter len list map max min next ord print range repr reversed
round set slice sorted str sum tuple zip True False None Exception ArithmeticError AssertionError AttributeError IndexError KeyError LookupError NameError
RuntimeError StopIteration TypeError ValueError ZeroDivisionError""".split()
INNER = re.compile(r"^(_|gi_|cr_|ag_|f_|tb_|co_|func_|im_)|^(format|format_map|mro|with_traceback)$")
NOT = (ast.ClassDef, ast.AsyncFunctionDef, ast.Await, ast.AsyncFor, ast.AsyncWith)


class NotAllowed(Exception): pass


def _pick(module, names): return SimpleNamespace(**{n: getattr(module, n) for n in names.split()})


def modules(clock):
    return dict(math=SimpleNamespace(**{n: getattr(math, n) for n in dir(math) if n[0] != "_"}), json=_pick(json, "dumps loads"), random=_pick(random, "random randint choice shuffle uniform sample"),
                re=_pick(re, "search match fullmatch findall finditer sub split escape compile I IGNORECASE S DOTALL M MULTILINE"), time=SimpleNamespace(time=clock.time, sleep=clock.sleep, monotonic=clock.time))


def builtins_for(mods):
    def load(name, *_a, **_k):
        if name not in mods: raise NotAllowed(f"import {name} is not available; there are only {', '.join(mods)} and the game commands")
        return mods[name]
    return dict({n: getattr(builtins, n) for n in SAFE}, __import__=load)


def check(code):
    """Parsed code, or NotAllowed naming what is not available. A syntax error passes through as itself."""
    tree = ast.parse(code, "<code>")
    for n in ast.walk(tree):
        if isinstance(n, NOT): raise NotAllowed(f"line {n.lineno}: {type(n).__name__} is not available")
        for name in ([n.attr] if isinstance(n, ast.Attribute) else [n.id] if isinstance(n, ast.Name) else [n.name, n.asname or ""] if isinstance(n, ast.alias) else [n.name] if isinstance(n, (ast.FunctionDef, ast.ExceptHandler)) and n.name
                     else [n.arg] if isinstance(n, (ast.arg, ast.keyword)) and n.arg else n.names if isinstance(n, (ast.Global, ast.Nonlocal)) else []):
            if name == "_" and not isinstance(n, ast.Attribute): continue
            if name == "__defaults__" and isinstance(n, ast.Attribute): continue      # what a function of the player takes when nothing is given
            if name in ("__doc__", "__name__") and isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Load): continue      # the words that describe a command, and what it is called: plain text, to be read only
            if name.startswith("__") or isinstance(n, ast.Attribute) and INNER.search(name): raise NotAllowed(f"line {getattr(n, 'lineno', '?')}: {name} is not available")
        if isinstance(n, ast.MatchClass): raise NotAllowed(f"line {n.lineno}: class patterns are not available")
    return tree
