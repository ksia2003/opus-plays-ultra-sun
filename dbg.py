"""dbg.py file.py : run a diagnosis inside the PC host and print what it says."""
import sys; from player import host
print(host(dict(op="debug", code=open(sys.argv[1]).read()), 40, tries=1).get("printed"))
