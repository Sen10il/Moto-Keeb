"""Compare KiCad's exported netlist with design.py connectivity."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import design as D
from sexpr import parse, find, find1
tree = parse(open(sys.argv[1]).read())
got = {}
for n in find(find1(tree, "nets"), "net"):
    name = find1(n, "name")[1].lstrip("/")
    nodes = {(find1(x, "ref")[1], find1(x, "pin")[1]) for x in find(n, "node")}
    nodes = {x for x in nodes if not x[0].startswith("#")}
    if nodes and not name.startswith("unconnected-"):
        got[name] = nodes
want = {}
for p in D.parts:
    for pin, net in p["pins"].items():
        want.setdefault(net, set()).add((p["ref"], pin))
ok = True
for net in sorted(set(want) | set(got)):
    if want.get(net) != got.get(net):
        ok = False
        print("MISMATCH", net, "want-only", sorted(want.get(net, set()) - got.get(net, set())),
              "got-only", sorted(got.get(net, set()) - want.get(net, set())))
print("netlist matches design" if ok else "NETLIST DIFFERS", f"({len(got)} nets)")
