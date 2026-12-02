"""Generate the schematic from design.py (copied from WLED-Mobos indoor-revA; regions/title now in design.py).

Connectivity style: every pin gets a 2.54 mm wire stub ending in a net label or a power
symbol (GND / +5V / VBUS).  Unused pins get no-connect flags.
"""
import copy
import math
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(__file__))
import design as D  # noqa: E402
from sexpr import Sym, dump, find, find1, parse  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SYMDIR = os.environ.get("KICAD9_SYMBOL_DIR", os.path.expanduser("~/eda/root/usr/share/kicad/symbols"))
NO, YES = Sym("no"), Sym("yes")
NS = uuid.UUID("8e2b6f40-3c1d-4a7e-b0f2-5a9c3d7e1b22")
STUB = 2.54


def uid(*key):
    return str(uuid.uuid5(NS, "/".join(map(str, key))))


ROOT_UUID = uid("root-sheet")

# ------------------------------------------------------------------ library access
_libs = {}


def load_lib(lib):
    if lib not in _libs:
        path = (os.path.join(ROOT, f"{D.PROJECT}.kicad_sym") if lib == D.PROJECT
                else os.path.join(SYMDIR, f"{lib}.kicad_sym"))
        tree = parse(open(path).read())
        _libs[lib] = {s[1]: s for s in find(tree, "symbol")}
    return _libs[lib]


def flat_symbol(lib_id):
    """Return the library symbol as embedded in a schematic (derived symbols flattened)."""
    lib, name = lib_id.split(":")
    syms = load_lib(lib)
    node = copy.deepcopy(syms[name])
    ext = find1(node, "extends")
    if ext:
        parent = copy.deepcopy(syms[ext[1]])
        props = find(node, "property")
        out = [Sym("symbol"), name]
        for item in parent[2:]:
            if isinstance(item, list) and item[0] == "property":
                continue
            if isinstance(item, list) and item[0] == "symbol":
                item[1] = item[1].replace(ext[1], name, 1)
            out.append(item)
        # properties go right after the flags, before the unit sub-symbols
        idx = next(i for i, x in enumerate(out) if isinstance(x, list) and x[0] == "symbol")
        node = out[:idx] + props + out[idx:]
    node[1] = lib_id
    return node


def lib_pins(sym):
    pins = []
    for sub in find(sym, "symbol"):
        unit, style = map(int, sub[1].rsplit("_", 2)[-2:])
        if unit not in (0, 1) or style not in (0, 1):
            continue
        for p in find(sub, "pin"):
            at = find1(p, "at")
            pins.append(dict(type=str(p[1]), x=float(at[1]), y=float(at[2]), a=float(at[3]),
                             length=float(find1(p, "length")[1]),
                             name=find1(p, "name")[1], number=find1(p, "number")[1]))
    return pins


# ------------------------------------------------------------------ geometry
def rot(x, y, r):
    """Rotate a library (y-up) vector CCW by r degrees."""
    c, s = round(math.cos(math.radians(r))), round(math.sin(math.radians(r)))
    return x * c - y * s, x * s + y * c


def to_sheet(X, Y, r, x, y):
    xr, yr = rot(x, y, r)
    return round(X + xr, 4), round(Y - yr, 4)


def out_dir(pin_angle, r):
    """Screen-space unit vector pointing away from the symbol body."""
    dx, dy = rot(math.cos(math.radians(pin_angle + 180)), math.sin(math.radians(pin_angle + 180)), r)
    return round(dx), round(-dy)


def rot_for(body_lib, d):
    for r in (0, 90, 180, 270):
        bx, by = rot(*body_lib, r)
        if (round(bx), round(-by)) == d:
            return r
    raise ValueError(d)


LABEL_ANGLE = {(1, 0): 0, (-1, 0): 180, (0, -1): 90, (0, 1): 270}
LABEL_JUST = {0: ["left", "bottom"], 180: ["right", "bottom"], 90: ["left", "bottom"], 270: ["right", "bottom"]}
POWER_BODY = {"power:GND": (0, -1), "power:+5V": (0, 1), "power:+3V3": (0, 1), "power:VBUS": (0, 1),
              "power:PWR_FLAG": (0, 1)}


# ------------------------------------------------------------------ item builders
def effects(size=1.27, justify=None, hide=False, bold=False):
    f = ["font", ["size", size, size]]
    if bold:
        f.append(["bold", YES])
    e = ["effects", f]
    if justify:
        e.append(["justify", *map(Sym, justify)])
    if hide:
        e.append(["hide", YES])
    return e


def wire(p1, p2, key):
    return ["wire", ["pts", ["xy", *p1], ["xy", *p2]], ["stroke", ["width", 0], ["type", Sym("default")]],
            ["uuid", uid("wire", key)]]


def label(net, p, d, key):
    a = LABEL_ANGLE[d]
    return ["label", net, ["at", p[0], p[1], a], ["fields_autoplaced", YES],
            ["effects", ["font", ["size", 1.27, 1.27]], ["justify", *map(Sym, LABEL_JUST[a])]],
            ["uuid", uid("label", key)]]


def text(s, x, y, size=1.27, bold=False, key=None):
    return ["text", s, ["exclude_from_sim", NO], ["at", x, y, 0],
            effects(size, ["left", "bottom"], bold=bold), ["uuid", uid("text", key or s)]]


class Sheet:
    def __init__(self):
        self.items = []
        self.lib_symbols = {}
        self.pwr_n = 0

    def use(self, lib_id):
        if lib_id not in self.lib_symbols:
            self.lib_symbols[lib_id] = flat_symbol(lib_id)
        return self.lib_symbols[lib_id]

    def place(self, lib_id, ref, value, X, Y, r, fields=None, field_pos=None, in_bom=True):
        """field_pos: {name: (x, y, justify)} absolute; text is always drawn horizontal."""
        sym = self.use(lib_id)
        props = []
        lib_props = {p[1]: p for p in find(sym, "property")}
        vals = {"Reference": ref, "Value": value, "Footprint": "", "Datasheet": "~", "Description": ""}
        for k in ("Footprint", "Datasheet", "Description"):
            if k in lib_props:
                vals[k] = lib_props[k][2]
        vals.update(fields or {})
        tangle = 90 if r in (90, 270) else 0      # field angle is relative to the symbol
        for k, v in vals.items():
            lp = lib_props.get(k)
            hide = k not in ("Reference", "Value") or ref.startswith("#")
            if k == "Value" and ref.startswith("#PWR"):
                hide = False
            if field_pos and k in field_pos:
                x, y, just = field_pos[k]
                eff = effects(justify=just if tangle == 0 else None, hide=hide)
            elif lp is not None:
                at = find1(lp, "at")
                x, y = to_sheet(X, Y, r, float(at[1]), float(at[2]))
                e = find1(lp, "effects")
                j = find1(e, "justify")
                eff = effects(justify=[str(t) for t in j[1:]] if (j and r == 0) else None, hide=hide)
            else:
                x, y, eff = X, Y, effects(hide=True)
            props.append(["property", k, v, ["at", x, y, tangle], eff])
        pins = lib_pins(sym)
        node = ["symbol", ["lib_id", lib_id], ["at", X, Y, r], ["unit", 1], ["exclude_from_sim", NO],
                ["in_bom", NO if (ref.startswith("#") or not in_bom) else find1(sym, "in_bom")[1]],
                ["on_board", NO if ref.startswith("#") else find1(sym, "on_board")[1]],
                ["dnp", NO], ["uuid", uid("sym", ref)], *props]
        for num in sorted({p["number"] for p in pins}):
            node.append(["pin", num, ["uuid", uid("pin", ref, num)]])
        node.append(["instances", ["project", D.PROJECT,
                                   ["path", "/" + ROOT_UUID, ["reference", ref], ["unit", 1]]]])
        self.items.append(node)
        return pins

    def power(self, net, p, body_dir):
        """Power symbol whose body points along body_dir (screen vector)."""
        lib_id = D.POWER_SYMBOLS[net]
        self.pwr_n += 1
        r = rot_for(POWER_BODY[lib_id], body_dir)
        sym = self.use(lib_id)
        vprop = next(x for x in find(sym, "property") if x[1] == "Value")
        at = find1(vprop, "at")
        vx, vy = to_sheet(p[0], p[1], r, float(at[1]), float(at[2]))
        self.place(lib_id, "#PWR%03d" % self.pwr_n, net, p[0], p[1], r, field_pos={"Value": (vx, vy, None)})

    def junction(self, p):
        self.items.append(["junction", ["at", *p], ["diameter", 0], ["color", 0, 0, 0, 0],
                           ["uuid", uid("junction", *p)]])


def tw(s, size=1.27):
    return len(s) * size * 0.85


def field_layout(X, Y, r, pts, ref, value, core=None):
    """Reference/Value positions for small parts, from the pin geometry. Parts with 3..8 pins put
    both fields under the lowest thing they draw (pin, stub, label or power symbol): never on a pin."""
    if core is not None and 3 <= len(pts) <= 8:
        return {"Reference": (X, Y + core[3] + 1.9, None), "Value": (X, Y + core[3] + 4.2, None)}
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    if len(pts) == 2 and abs(xs[0] - xs[1]) > abs(ys[0] - ys[1]):       # horizontal 2-pin
        return {"Reference": (X, Y - 3.6, None), "Value": (X, Y + 3.6, None)}
    if len(pts) == 2:                                                   # vertical 2-pin
        if r in (90, 270):        # rotated symbol: only centred text is predictable
            return {"Reference": (X + 2.8 + tw(ref) / 2, Y - 0.9, None),
                    "Value": (X + 2.8 + tw(value) / 2, Y + 1.6, None)}
        return {"Reference": (X + 2.8, Y - 0.9, ["left"]), "Value": (X + 2.8, Y + 1.6, ["left"])}
    if r in (90, 270):                                                  # rotated multi-pin (Q1)
        return {"Reference": (max(xs) + 4.0, min(ys) + 1.0, None),
                "Value": (X, max(ys) + 4.0, None)}
    return None


# A2 sheet block regions (x1, y1, x2, y2)
REGIONS = D.SCH_REGIONS


def label_w(net):
    return len(net) * 1.27 * 0.82 + 2.0


SMALL_STUB = 5.08          # small parts: room for pin numbers and power arrows beside the body


def stub_len(sh, p, num, r=0):
    """Pin stub length. Small parts get 3.81 mm. On ICs, power-symbol pins are pushed out past the
    widest net label on that side so the power symbol never lands on a neighbouring pin's label."""
    if num in p["stub"]:
        return p["stub"][num]
    lp = lib_pins(sh.use(p["sym"]))
    nums = {q["number"] for q in lp}
    if len(nums) == 2:              # value text is centred under the body: keep power symbols beyond it
        reach = max(abs(q["x"]) for q in lp)
        need = tw(p["value"]) / 2 + 2.5 - reach
        return max(SMALL_STUB, math.ceil(need / 1.27) * 1.27)
    if len(nums) <= 4:
        return SMALL_STUB
    net = p["pins"].get(num)
    if net not in D.POWER_SYMBOLS:
        return STUB
    me = next(q for q in lp if q["number"] == num)
    side = out_dir(me["a"], r)
    widest = max([label_w(p["pins"][q["number"]]) for q in lp
                  if out_dir(q["a"], r) == side and p["pins"].get(q["number"]) not in (None, *D.POWER_SYMBOLS)]
                 or [0.0])
    return math.ceil((STUB + widest + 1.27) / 1.27) * 1.27


def footprint_box(sh, p, r):
    """Extent of a symbol + stubs + labels/power symbols + its field text, relative to its origin."""
    x0, y0, x1, y1 = core_box(sh, p, r)
    n = len({q["number"] for q in lib_pins(sh.use(p["sym"]))})
    if 3 <= n <= 8:                       # fields sit under everything (see field_layout)
        w = max(tw(p["ref"]), tw(p["value"])) / 2 + 1.0
        return min(x0, -w), y0, max(x1, w), y1 + 6.0
    return x0, y0, x1, y1


def core_box(sh, p, r):
    """Extent of a symbol + stubs + labels/power symbols, relative to its origin."""
    lp = lib_pins(sh.use(p["sym"]))
    xs, ys = [0.0], [0.0]
    for q in lp:
        pt = to_sheet(0, 0, r, q["x"], q["y"])
        d = out_dir(q["a"], r)
        net = p["pins"].get(q["number"])
        stub = stub_len(sh, p, q["number"], r)
        e = (pt[0] + d[0] * stub, pt[1] + d[1] * stub)
        xs += [pt[0], e[0]]
        ys += [pt[1], e[1]]
        if net is None:
            continue
        if net in D.POWER_SYMBOLS:
            ys += [e[1] - 4.5, e[1] + 4.5]
            xs += [e[0] - 2.0, e[0] + 2.0]
        else:
            w = label_w(net)
            if d[0]:
                xs.append(e[0] + d[0] * w)
                ys += [e[1] - 1.5, e[1] + 0.5]
            else:
                ys.append(e[1] + d[1] * w)
    two = len({q["number"] for q in lp}) == 2
    if two:
        ys += [-5.2, 5.2]
        xs += [-tw(p["value"]) / 2 - 1.0, tw(p["value"]) / 2 + 1.0]
    else:
        ys += [min(ys) - 3.0, max(ys) + 3.0]
        pass
    return min(xs), min(ys), max(xs), max(ys)


def choose_rot(sh, p):
    if not p["sym"].startswith(("Device:", "Jumper:")):
        return 0
    lp = lib_pins(sh.use(p["sym"]))
    if len({q["number"] for q in lp}) == 2:
        pts = [to_sheet(0, 0, 0, q["x"], q["y"]) for q in lp]
        return 90 if abs(pts[0][0] - pts[1][0]) < 0.1 else 0
    return 0


def snap(v, g=2.54):
    return round(v / g) * g


def layout(sh):
    """Flow-place each block's parts inside its region; returns {ref: (X, Y, rot)}."""
    pos = {}
    for blk, (x1, y1, x2, y2) in REGIONS.items():
        ps = [p for p in D.parts if p["block"] == blk]
        if not ps:
            continue
        nnotes = len(D.NOTES.get(blk, []))
        big = sorted([p for p in ps if len({q["number"] for q in lib_pins(sh.use(p["sym"]))}) > 2],
                     key=lambda p: (p["ref"][0], int("".join(c for c in p["ref"] if c.isdigit()) or 0)))
        small = sorted([p for p in ps if p not in big],
                       key=lambda p: (p["ref"].rstrip("0123456789"), int("".join(c for c in p["ref"] if c.isdigit()) or 0)))
        cx, cy, row_h = x1 + 4, y1 + 12 + nnotes * 2.8, 0
        for group in (big, small):
            for p in group:
                r = choose_rot(sh, p)
                bx1, by1, bx2, by2 = footprint_box(sh, p, r)
                w, h = bx2 - bx1, by2 - by1
                if cx + w > x2 - 3 and cx > x1 + 4:
                    cx, cy, row_h = x1 + 4, cy + row_h + 2.54, 0
                X, Y = snap(cx - bx1), snap(cy - by1)
                pos[p["ref"]] = (X, Y, r)
                cx = X + bx2 + 3.81
                row_h = max(row_h, Y + by2 - cy)
            if group is big and big:
                cx, cy, row_h = x1 + 4, cy + row_h + 3.81, 0
        if cy + row_h > y2:
            print(f"WARNING: block {blk} overflows its region by {cy + row_h - y2:.1f} mm")
    return pos


def build():
    sh = Sheet()
    for blk, (x1, y1, x2, y2) in REGIONS.items():
        title = D.BLOCKS[blk]
        sh.items.append(["rectangle", ["start", x1, y1], ["end", x2, y2],
                         ["stroke", ["width", 0.25], ["type", Sym("dash")]], ["fill", ["type", Sym("none")]],
                         ["uuid", uid("block", title)]])
        sh.items.append(text(title, x1 + 2.54, y1 + 5.08, 2.0, True, key=title))
        for i, line in enumerate(D.NOTES.get(blk, [])):
            sh.items.append(text(line, x1 + 2.54, y1 + 9.4 + i * 2.8, 1.5, key=title + str(i)))
    pos = layout(sh)

    groups, allpts = [], {}
    for p in D.parts:
        X, Y, r = pos[p["ref"]]
        fields = {"Footprint": p["fp"]}
        if p["lcsc"]:
            fields["LCSC"] = p["lcsc"]
        if p["mpn"]:
            fields["MPN"] = p["mpn"]
        lp = lib_pins(sh.use(p["sym"]))
        pts = sorted({to_sheet(X, Y, r, q["x"], q["y"]) for q in lp})
        fpos = field_layout(X, Y, r, pts, p["ref"], p["value"], core_box(sh, p, r)) if lp else None
        pins = sh.place(p["sym"], p["ref"], p["value"], X, Y, r, fields, fpos, in_bom=p["bom"])
        missing = set(p["pins"]) - {q["number"] for q in pins}
        if missing:
            raise SystemExit(f"{p['ref']}: pins {missing} not in symbol {p['sym']}")
        points = {}
        for q in pins:
            points.setdefault(to_sheet(X, Y, r, q["x"], q["y"]), []).append(q)
        for pt, qs in points.items():
            nets = {p["pins"].get(q["number"]) for q in qs}
            if nets == {None}:
                if "*" in p["nc"] or all(q["number"] in p["nc"] for q in qs):
                    sh.items.append(["no_connect", ["at", *pt], ["uuid", uid("nc", p["ref"], qs[0]["number"])]])
                    continue
                raise SystemExit(f"{p['ref']} pin {[q['number'] for q in qs]} has no net and is not NC")
            if len(nets) != 1 or None in nets:
                raise SystemExit(f"{p['ref']} stacked pins disagree: {nets}")
            groups.append(dict(ref=p["ref"], nums=[q["number"] for q in qs], pt=pt, net=nets.pop(),
                               d=out_dir(qs[0]["a"], r), stub=stub_len(sh, p, qs[0]["number"], r)))
            allpts.setdefault(p["ref"], set()).add(pt)

    pwr = []
    for g in groups:
        d, pt = g["d"], g["pt"]
        end = (round(pt[0] + d[0] * g["stub"], 4), round(pt[1] + d[1] * g["stub"], 4))
        key = f"{g['ref']}.{g['nums'][0]}"
        sh.items.append(wire(pt, end, key))
        n = int(round(g["stub"] / 1.27))
        for k in range(1, n + 1):
            allpts[g["ref"]].add((round(pt[0] + d[0] * 1.27 * k, 4), round(pt[1] + d[1] * 1.27 * k, 4)))
        if g["net"] in D.POWER_SYMBOLS:
            pwr.append(dict(g, end=end))
        else:
            sh.items.append(label(g["net"], end, d, key))

    natural = {"GND": (0, 1)}
    runs = {}
    for g in pwr:
        if g["d"][1] == 0:
            runs.setdefault((g["ref"], g["net"], g["end"][0]), []).append(g)
        else:
            body = g["d"] if not (g["net"] == "GND" and g["d"] == (0, -1)) else (0, -1)
            sh.power(g["net"], g["end"], body)
    for (ref, net, x), gs in runs.items():
        gs.sort(key=lambda g: g["end"][1])
        chunks, cur = [], [gs[0]]
        for g in gs[1:]:
            y0, y1 = cur[-1]["end"][1], g["end"][1]
            if any(px == x and y0 < py < y1 for px, py in allpts[ref]):
                chunks.append(cur)
                cur = [g]
            else:
                cur.append(g)
        chunks.append(cur)
        for c in chunks:
            if len(c) > 1:
                for g0, g1 in zip(c, c[1:]):
                    sh.items.append(wire(g0["end"], g1["end"], f"pwrrun{ref}{net}{g0['end']}"))
                for g in c[1:-1]:
                    sh.junction(g["end"])
            body = natural.get(net, (0, -1))
            anchor = c[-1]["end"] if body == (0, 1) else c[0]["end"]
            sh.power(net, anchor, body)

    mx1, my1, mx2, my2 = REGIONS[D.FLAG_REGION]
    for i, (ref, net) in enumerate(D.flags):
        x, y = snap(mx1 + 10 + i * 20.32), snap(my2 - 15)
        sh.place("power:PWR_FLAG", ref, "PWR_FLAG", x, y, 0)
        end = (round(x + 5.08, 4), y)
        sh.items.append(wire((x, y), end, ref))
        sh.power(net, end, (0, 1) if net == "GND" else (0, -1))

    tb = ["title_block", ["title", D.TITLE], ["date", D.DATE],
          ["rev", D.REV], ["company", ""],
          ["comment", 1, D.SUBTITLE],
          ["comment", 2, "Generated by tools/gen_sch.py from tools/design.py"]]
    sch = ["kicad_sch", ["version", 20250114], ["generator", "eeschema"], ["generator_version", "9.0"],
           ["uuid", ROOT_UUID], ["paper", "A2"], tb,
           ["lib_symbols", *sh.lib_symbols.values()], *sh.items,
           ["sheet_instances", ["path", "/", ["page", "1"]]], ["embedded_fonts", NO]]
    with open(os.path.join(ROOT, f"{D.PROJECT}.kicad_sch"), "w") as f:
        f.write(dump(sch) + "\n")
    return pos


if __name__ == "__main__":
    build()
    print(f"schematic written: {len(D.parts)} parts")
