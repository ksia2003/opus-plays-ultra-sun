"""python3 test_guard.py : tricks that must fail, ordinary code that must pass, and every piece of code the player has really written."""
import glob, json, re, time, guard
mods = guard.modules(time)


def run(code):
    ns = {"__builtins__": guard.builtins_for(mods), "__name__": "player", "go": lambda *a: dict(outcome="arrived"), **mods}
    exec(compile(guard.check(code), "<code>", "exec"), ns); return ns


BAD = ["go.__doc__ = 1", "go.__name__ = 'x'", "del go.__name__", "go.__name__.__class__", "__name__", "f'{go.__name__.__class__}'", "go.__doc__.__class__", "def f():\n  global __builtins__\n  __builtins__ = 1", "def f():\n  global __import__", "import os", "import subprocess as s", "from os import system", "__import__('os')", "open('x')", "eval('1')", "exec('1')", "compile('1','','eval')", "getattr(go,'x')", "globals()", "vars()", "type(go)", "object", "input()", "breakpoint()", "exit()",
       "().__class__", "go.__globals__", "go.__closure__", "'{0.__class__}'.format(go)", "'{x.__class__}'.format_map({'x':1})", "(x for x in [1]).gi_frame", "json.codecs", "re._parser", "re.enum", "random._os", "math.__loader__", "json.__dict__", "time._real",
       "try:\n  1/0\nexcept Exception as e:\n  e.__traceback__", "class A: pass", "def f(): pass\nf.__code__", "f=lambda:0\nf.__globals__", "print(__builtins__)", "__builtins__['print']", "x=1\nmatch x:\n  case int(real=r): pass", "[].__reduce__()", "import json.codecs", "str.mro()", "def __x(): pass",
       "async def f(): pass", "help()", "memoryview(b'')", "setattr(go,'a',1)", "print.__self__"]
GOOD = ["def f(): pass\nassert f.__name__ == 'f'", "def f(a, b=1): return b\nf.__defaults__ = (2,)\nassert f(0) == 2", "print(go.__doc__)", "n = 1\ndef f():\n  global n\n  n = 2\nf(); assert n == 2", "for _ in range(3): r = go(1,2)\nprint(r['outcome'])", "import math\nprint(math.hypot(3,4))", "from math import sqrt\nprint(sqrt(4))", "import time\ntime.sleep(0)", "try:\n  1/0\nexcept ZeroDivisionError as e:\n  print(e)", "def walk(p):\n  return [go(*q) for q in p]\nwalk([(1,2)])",
        "print(f\"{1.5:.1f} {'a'!r}\")", "import re\nprint(re.findall('a','aa'))", "x={'a':1}; print(sorted(x.items(), key=lambda kv: -kv[1]), any(v for v in x.values()))", "s='A,b'.lower().split(','); print(' '.join(s), json.dumps(s))"]
fail = []
for c in BAD:
    try: run(c); fail.append(("got through", c))
    except (guard.NotAllowed, NameError, AttributeError): pass
for c in GOOD:
    try: run(c)
    except Exception as e: fail.append(("refused", c, repr(e)))
n = 0
for f in glob.glob("runs/*/calls.jsonl"):
    for line in open(f):
        m = re.search(r"^```python[ \t]*\n(.*?)^```", json.loads(line).get("reply") or "", re.S | re.M)
        if m:
            n += 1
            try: guard.check(m[1])
            except Exception as e: fail.append(("real code refused", f, repr(e)))
print(len(BAD), "tricks,", len(GOOD), "ordinary,", n, "real pieces:", "all as they should be" if not fail else fail); raise SystemExit(bool(fail))
