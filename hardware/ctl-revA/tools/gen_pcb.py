"""4-layer board generator for moto_ctl (pattern after WLED-Mobos indoor-revA/tools/gen_pcb.py).

Stackup (JLC04161H-7628): L1 F.Cu parts + signals + GND pour | L2 In1.Cu solid GND |
L3 In2.Cu solid 3V3 | L4 B.Cu wire pads + signals + GND pour. Parts on top only.

usage: gen_pcb.py place   -> placed, unrouted board + route/moto_ctl.dsn
       gen_pcb.py finish  -> import route/moto_ctl.ses, pours, stitching, save
"""
import math
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(__file__))
import design as D  # noqa: E402
import gen_sch  # noqa: E402
from gen_sch import uid  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PCB = os.path.join(ROOT, f"{D.PROJECT}.kicad_pcb")
OX, OY = 100.0, 50.0
mm = pcbnew.FromMM
W = float(os.environ.get("BOARD_W", 28.0))     # 28 x 24 since the 2026-12-04 no-via-in-pad re-route
H = float(os.environ.get("BOARD_H", 24.0))
EDGE = 0.3          # copper-to-edge
PLANES = os.environ.get("PLANES", "GND")   # "GND": In2 is a routing layer, 3V3 poured after routing
GROW = float(os.environ.get("GROW", 0.12))   # extra courtyard growth for routing room (each side)
U2_RING = float(os.environ.get("U2_RING", 0.6))   # extra keep-clear around U2 for pin fan-out vias

# ------------------------------------------------------------------ fixed placements (x, y, rot)
UX, UY = W / 2 + 1.0, H / 2 - 1.0
_P1 = (UX - 2.48, UY - 1.75)                     # U2 pin 1 (LNA_IN)
_JX = _P1[0] - 2.92                              # antenna connector column
MANUAL = {
    "U2": (UX, UY, 0),
    "J1": (_JX, _P1[1] - 3.25, 180),             # IPEX, signal pad facing down
    "C18": (_JX + 0.27, _P1[1] - 1.05, 0),       # shunt, antenna side (pin 1 on the RF line)
    "L4": (_P1[0] - 1.77, _P1[1], 180),          # series 2.7 nH
    "C17": (_P1[0] - 0.82, _P1[1] - 0.27, 90),   # shunt, chip side
}
KEEP = [(_JX - 0.35, _P1[1] - 2.5, _P1[0] - 0.4, _P1[1] + 0.35)]   # RF corridor (board mm)
# Parts pulled towards a specific pad instead of their nets' centroid (decoupling etc.)
HINT = {
    "C9": ("U2", "31"), "C10": ("U2", "32"), "C11": ("U2", "11"), "C12": ("U2", "17"),
    "C7": ("U2", "2"), "C8": ("U2", "3"), "C13": ("U2", "18"), "C14": ("U2", "7"), "R6": ("U2", "7"),
    "C5": ("L1", "2"), "C6": ("U2", "17"), "C3": ("U1", "5"), "C4": ("U1", "1"), "R4": ("U1", "3"),
    "R5": ("U1", "3"), "Y1": ("U2", "29"), "L3": ("U2", "30"), "C15": ("Y1", "1"), "C16": ("Y1", "3"),
    "R33": ("U2", "14"), "R22": ("U2", "6"), "C28": ("U2", "6"), "C1": ("D1", "1"),
}
# Order: big parts first, then by HINT, then the rest (most-connected first).
PLACE_FIRST = ["Y1", "L3", "C15", "C16", "C9", "C10", "C12", "C13", "C11", "L2", "C7", "C8", "C14", "R6",
               "U1", "L1", "C5", "C6", "C3", "C4", "D1", "D2", "Q1", "Q2", "U4", "U5", "D5", "C2", "FB1"]

# ------------------------------------------------------------------ wire pads around the bottom edges
# Each edge lists nets in order (looking at the TOP of the board; bottom pads mirror nothing,
# coordinates are board coordinates). Pads are 1.6 x 2.6, long axis perpendicular to the edge.
EDGES = {
    "bottom": ["VBAT", "GND", "BRAKE_IN", "NEUT_IN", "L_IN", "R_IN", "GND", "ENCA_IN", "ENCB_IN"],
    "right": ["GAR_A", "GAR_B", "DASH_A", "DASH_B"],
    "top": ["MRX", "MTX", "WRX", "WTX", "GND"],
    "left": ["AUX1_IN", "AUX2_IN", "AUX3_IN", "ENCSW_IN"],
}
PITCH = 2.54
PAD_L = 2.6


def P(x, y):
    return pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))


def load_fp(fpid):
    lib, name = fpid.split(":")
    fp = pcbnew.FootprintLoad(os.path.join(ROOT, f"{lib}.pretty"), name)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp


def setup_rules(board):
    ds = board.GetDesignSettings()
    ds.SetCopperLayerCount(4)
    board.SetCopperLayerCount(4)
    r = D.JLC_RULES
    ds.m_MinClearance = mm(r["clearance"])
    ds.m_TrackMinWidth = mm(r["track"])
    ds.m_ViasMinSize = mm(r["via"])
    ds.m_MinThroughDrill = mm(r["drill"])
    ds.m_CopperEdgeClearance = mm(r["edge"])
    ds.m_HoleToHoleMin = mm(r["hole_to_hole"])
    ds.m_HoleClearance = mm(r["hole_clearance"])
    ds.m_MinResolvedSpokes = 1
    ds.m_MinSilkTextHeight = mm(0.6)
    ds.m_SilkClearance = mm(0.0)
    ns = ds.m_NetSettings
    dflt = ns.GetDefaultNetclass()
    dflt.SetTrackWidth(mm(0.15))
    dflt.SetClearance(mm(0.12))
    dflt.SetViaDiameter(mm(0.45))
    dflt.SetViaDrill(mm(0.2))
    for name, width, clr, nets in D.NETCLASSES:
        nc = pcbnew.NETCLASS(name)
        nc.SetTrackWidth(mm(width))
        nc.SetClearance(mm(clr))
        nc.SetViaDiameter(mm(0.45))                      # one via size everywhere (all nets < 0.5 A)
        nc.SetViaDrill(mm(0.2))
        ns.SetNetclass(name, nc)
        for n in nets:
            ns.SetNetclassPatternAssignment(D.pcb_net(n), name)
    ns.RecomputeEffectiveNetclasses()


def crt(fp, grow=0.0):
    b = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
    g = mm(grow)
    return (b.GetLeft() - g, b.GetTop() - g, b.GetRight() + g, b.GetBottom() + g)


def overlap(a, b):
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


def inside_board(c):
    return (c[0] >= mm(OX + EDGE) and c[1] >= mm(OY + EDGE) and c[2] <= mm(OX + W - EDGE)
            and c[3] <= mm(OY + H - EDGE))


def wire_pad_slots():
    """[(net, x, y, rot)] for every wire pad, centred on each edge."""
    out = []
    inset = EDGE + PAD_L / 2 + 0.05
    for edge, nets in EDGES.items():
        n = len(nets)
        if edge in ("top", "bottom"):
            span = (n - 1) * PITCH
            x0 = W / 2 - span / 2
            y = inset if edge == "top" else H - inset
            for i, net in enumerate(nets):
                out.append((net, x0 + i * PITCH, y, 0))
        else:
            span = (n - 1) * PITCH
            y0 = H / 2 - span / 2
            x = inset if edge == "left" else W - inset
            for i, net in enumerate(nets):
                out.append((net, x, y0 + i * PITCH, 90))
    return out


def autoplace(board, fps, todo):
    placed = [(mm(OX + a), mm(OY + b), mm(OX + c), mm(OY + d)) for a, b, c, d in KEEP]
    for v in board.GetTracks():              # pre-routed vias: no part may land on one (no via in pad)
        if v.GetClass() == "PCB_VIA":
            bb = v.GetBoundingBox()
            g = mm(0.1)
            placed.append((bb.GetLeft() - g, bb.GetTop() - g, bb.GetRight() + g, bb.GetBottom() + g))
    for f in fps.values():
        if f.GetReference() not in todo and not f.IsFlipped():
            # U2 (0.5 mm QFN) gets a fan-out ring: with no vias allowed in or touching pads, every pin
            # needs room to step out to a via (2026-12-04 re-route; pcb-design-check gate 1)
            placed.append(crt(f, GROW + (U2_RING if f.GetReference() == "U2" else 0)))
    netpos = {}
    for f in fps.values():
        if f.GetReference() in todo:
            continue
        for pd in f.Pads():
            netpos.setdefault(pd.GetNetname(), []).append(pd.GetPosition())
    skip = {"GND", "3V3"}

    def target(f):
        ref = f.GetReference()
        if ref in HINT:
            r, pin = HINT[ref]
            return next(pd for pd in fps[r].Pads() if pd.GetNumber() == pin).GetPosition()
        pts = []
        for pd in f.Pads():
            n = pd.GetNetname()
            if n and n.lstrip("/") not in skip and n in netpos:
                pts += netpos[n]
        if not pts:
            return P(W / 2, H / 2)
        return pcbnew.VECTOR2I(int(sum(p.x for p in pts) / len(pts)), int(sum(p.y for p in pts) / len(pts)))

    order = [r for r in PLACE_FIRST if r in todo] + [r for r in todo if r in HINT and r not in PLACE_FIRST]
    rest = [r for r in todo if r not in order]
    order += sorted(rest, key=lambda r: -sum(1 for pd in fps[r].Pads() if pd.GetNetname() in netpos))
    for ref in order:
        f = fps[ref]
        t = target(f)
        best = None
        step = 0.2
        for rr in range(0, 140):
            ring = []
            for i in range(-rr, rr + 1):
                for j in ((-rr, rr) if abs(i) != rr else range(-rr, rr + 1)):
                    ring.append((t.x + mm(i * step), t.y + mm(j * step)))
            ring.sort(key=lambda q: (q[0] - t.x) ** 2 + (q[1] - t.y) ** 2)
            for (px, py) in ring:
                for rot in (0, 90, 180, 270):
                    f.SetOrientationDegrees(rot)
                    f.SetPosition(pcbnew.VECTOR2I(int(px), int(py)))
                    c = crt(f, GROW)
                    if not inside_board(crt(f)) or any(overlap(c, o) for o in placed):
                        continue
                    # score: wire length of this part's pads to their already-placed nets
                    score = 0.0
                    for pd in f.Pads():
                        n = pd.GetNetname()
                        if n in netpos and n.lstrip("/") not in skip:
                            q = pd.GetPosition()
                            score += min(math.hypot(q.x - p.x, q.y - p.y) for p in netpos[n])
                    if best is None or score < best[3] - 1:
                        best = (px, py, rot, score)
                if best and rr > 2:
                    break
            if best and rr > 2:
                break
        if not best:
            raise SystemExit(f"auto-place failed for {ref} (board {W} x {H})")
        f.SetOrientationDegrees(best[2])
        f.SetPosition(pcbnew.VECTOR2I(int(best[0]), int(best[1])))
        placed.append(crt(f, GROW))
        for pd in f.Pads():
            netpos.setdefault(pd.GetNetname(), []).append(pd.GetPosition())


def seg(board, net, a, b, w, layer=pcbnew.F_Cu):
    t = pcbnew.PCB_TRACK(board)
    t.SetStart(P(*a))
    t.SetEnd(P(*b))
    t.SetWidth(mm(w))
    t.SetLayer(layer)
    t.SetNet(board.FindNet(net))
    t.SetLocked(True)
    board.Add(t)


def via(board, net, x, y, d=0.45, drill=0.2):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(P(x, y))
    v.SetWidth(mm(d))
    v.SetDrill(mm(drill))
    v.SetNet(board.FindNet(net))
    v.SetLocked(True)
    board.Add(v)


def pad_xy(fps, ref, num):
    p = next(pd for pd in fps[ref].Pads() if pd.GetNumber() == num).GetPosition()
    return (round(pcbnew.ToMM(p.x) - OX, 4), round(pcbnew.ToMM(p.y) - OY, 4))


def pre_route(board, fps):
    """RF line (50 ohm CPWG on L1 over the L2 plane), shunt-cap GND vias, U2 exposed-pad vias."""
    j = pad_xy(fps, "J1", "1")
    c18, l4a, l4b = pad_xy(fps, "C18", "1"), pad_xy(fps, "L4", "2"), pad_xy(fps, "L4", "1")
    c17, u = pad_xy(fps, "C17", "1"), pad_xy(fps, "U2", "1")
    w = 0.33
    corner = (j[0], u[1] - 0.35)
    seg(board, "/RF_ANT", j, c18, w)
    seg(board, "/RF_ANT", c18, corner, w)
    seg(board, "/RF_ANT", corner, (j[0] + 0.35, u[1]), w)
    seg(board, "/RF_ANT", (j[0] + 0.35, u[1]), l4a, w)
    seg(board, "/LNA_IN", l4b, c17, w)
    seg(board, "/LNA_IN", c17, (u[0] - 0.4, u[1]), w)
    seg(board, "/LNA_IN", (u[0] - 0.4, u[1]), u, 0.25)             # neck down into the 0.28 mm QFN pad
    for ref in ("C18", "C17"):                                       # shunt caps straight to the plane
        g = pad_xy(fps, ref, "2")
        dx, dy = (0.6, 0) if ref == "C18" else (0, -0.6)        # via clear of the 0201 pad (no via in pad)
        seg(board, "GND", g, (g[0] + dx, g[1] + dy), 0.25)
        via(board, "GND", g[0] + dx, g[1] + dy)
    for n, side in (("2", 1), ("3", -1)):                            # connector ground lugs: vias just
        g = pad_xy(fps, "J1", n)                                     # outside each lug's outer edge
        x = g[0] + side * 0.9
        for dy in (-0.45, 0.45):
            seg(board, "GND", (g[0], g[1] + dy), (x, g[1] + dy), 0.3)
            via(board, "GND", x, g[1] + dy)
    ux, uy = pad_xy(fps, "U2", "33")
    for dx, dy in ((0, 0), (-0.9, -0.9), (0.9, -0.9), (-0.9, 0.9), (0.9, 0.9)):
        via(board, "GND", ux + dx, uy + dy)


def outline(board):
    R = 0.8
    k = R * (1 - 0.70710678)
    for a, b in [((R, 0), (W - R, 0)), ((W, R), (W, H - R)), ((W - R, H), (R, H)), ((0, H - R), (0, R))]:
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(P(*a))
        s.SetEnd(P(*b))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(mm(0.05))
        board.Add(s)
    for (cx, cy), (mx, my) in [((R, R), (k, k)), ((W - R, R), (W - k, k)), ((W - R, H - R), (W - k, H - k)),
                               ((R, H - R), (k, H - k))]:
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_ARC)
        s.SetArcGeometry(P(cx - R if cx < W / 2 else cx + R, cy), P(mx, my), P(cx, cy - R if cy < H / 2 else cy + R))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(mm(0.05))
        board.Add(s)


def zone(board, net, layer, prio=0, pts=None, clearance=0.15, name=None):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(board.FindNet(net))
    pts = pts or [(0, 0), (W, 0), (W, H), (0, H)]
    ol = z.Outline()
    ol.NewOutline()
    for x, y in pts:
        ol.Append(mm(OX + x), mm(OY + y))
    z.SetAssignedPriority(prio)
    z.SetLocalClearance(mm(clearance))
    z.SetMinThickness(mm(0.15))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if layer in (pcbnew.In1_Cu, pcbnew.In2_Cu)
                       else pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(mm(0.2))
    z.SetThermalReliefSpokeWidth(mm(0.25))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    if name:
        z.SetZoneName(name)
    board.Add(z)
    return z


def silk(board):
    def txt(s, x, y, size, layer, mirror=False, angle=0):
        t = pcbnew.PCB_TEXT(board)
        t.SetText(s)
        t.SetPosition(P(x, y))
        t.SetLayer(layer)
        t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
        t.SetTextThickness(mm(0.12))
        t.SetMirrored(mirror)
        t.SetTextAngleDegrees(angle)
        board.Add(t)
    for net, x, y, rot in wire_pad_slots():
        lab = D.WIRE_LABEL.get(net, net)
        dx, dy = (0, 0)
        if rot == 0:
            dy = -(PAD_L / 2 + 0.6) if y > H / 2 else (PAD_L / 2 + 0.6)
        else:
            dx = -(PAD_L / 2 + 0.9) if x > W / 2 else (PAD_L / 2 + 0.9)
        txt(lab, x + dx, y + dy, 0.8, pcbnew.B_SilkS, mirror=True)
    txt("moto-keeb ctl A", UX + 2.0, UY + 1.0, 0.8, pcbnew.B_SilkS, mirror=True)
    for i, n in enumerate(D.TESTPADS):                 # test-pad legends (3V3 GND EN / BOOT D- D+)
        lab = {"L_S": "BT", "USB_DM": "D-", "USB_DP": "D+", "GND": "G"}.get(n, n)
        txt(lab, UX - 6.0 + 1.6 * (i % 3) - 1.6, UY + 4.5 + 1.6 * (i // 3) - 0.8 + (-1.05 if i < 3 else 1.05),
            0.6, pcbnew.B_SilkS, mirror=True)


def place():
    board = pcbnew.NewBoard(PCB)
    setup_rules(board)
    nets = {}

    def net(n):
        if n not in nets:
            nets[n] = pcbnew.NETINFO_ITEM(board, n)
            board.Add(nets[n])
        return nets[n]

    for p in D.parts:              # KiCad names unconnected pins' nets like this
        if not p["nc"]:
            continue
        for q in gen_sch.lib_pins(gen_sch.flat_symbol(p["sym"])):
            if q["number"] not in p["pins"]:
                nm = q["name"].replace("/", "{slash}")
                p["pins"][q["number"]] = ("!" + (f"unconnected-({p['ref']}-{nm}-Pad{q['number']})" if nm != "~"
                                                 else f"unconnected-({p['ref']}-Pad{q['number']})"))
    slots = {}
    for net_, x, y, rot in wire_pad_slots():
        slots.setdefault(net_, []).append((x, y, rot))
    fps = {}
    for p in D.parts:
        fp = load_fp(p["fp"])
        fp.SetReference(p["ref"])
        fp.SetValue(p["value"])
        board.Add(fp)
        fp.SetPath(pcbnew.KIID_PATH("/" + uid("sym", p["ref"])))
        fp.SetSheetfile(f"{D.PROJECT}.kicad_sch")
        fp.SetSheetname("/")
        for k, v in (("LCSC", p["lcsc"]), ("MPN", p["mpn"])):
            if v:
                fp.SetField(k, v)
                fp.GetFieldByName(k).SetVisible(False)
        padnums = {pd.GetNumber() for pd in fp.Pads() if pd.GetNumber()}
        for pd in fp.Pads():
            n = p["pins"].get(pd.GetNumber())
            if n:
                pd.SetNet(net(n[1:] if n.startswith("!") else D.pcb_net(n)))
        unknown = {k for k in p["pins"] if not p["pins"][k].startswith("!")} - padnums
        if unknown:
            raise SystemExit(f"{p['ref']}: pins {unknown} have no pad in {p['fp']}")
        fp.Reference().SetVisible(False)
        fps[p["ref"]] = fp
        if p["ref"].startswith("W"):
            x, y, r = slots[p["pins"]["1"]].pop(0)
            fp.SetPosition(P(x, y))
            fp.SetOrientationDegrees(r)
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_TOP_BOTTOM)
        elif p["ref"] in MANUAL:
            x, y, r = MANUAL[p["ref"]]
            fp.SetPosition(P(x, y))
            fp.SetOrientationDegrees(r)
    # test pads: a row in the middle of the bottom side (pogo / solder points)
    tps = [p["ref"] for p in D.parts if p["ref"].startswith("TP")]
    for i, ref in enumerate(tps):
        cx, cy = UX - 6.0, UY + 4.5                    # 2 x 3 grid, clear of U2's exposed-pad vias
        fps[ref].SetPosition(P(cx + 1.6 * (i % 3) - 1.6, cy + 1.6 * (i // 3) - 0.8))
        fps[ref].Flip(fps[ref].GetPosition(), pcbnew.FLIP_DIRECTION_TOP_BOTTOM)
    todo = [r for r in fps if not fps[r].IsFlipped() and r not in MANUAL]
    pre_route(board, fps)
    autoplace(board, fps, todo)
    outline(board)
    zone(board, "GND", pcbnew.In1_Cu, name="GND_L2")
    if PLANES == "GND+3V3":
        zone(board, "3V3", pcbnew.In2_Cu, name="3V3_L3")
    silk(board)
    board.GetDesignSettings().SetAuxOrigin(P(0, H))
    pcbnew.SaveBoard(PCB, board)
    os.makedirs(os.path.join(ROOT, "route"), exist_ok=True)
    board = pcbnew.LoadBoard(PCB)
    fill(board)
    pcbnew.SaveBoard(PCB, board)
    if not pcbnew.ExportSpecctraDSN(board, os.path.join(ROOT, "route", f"{D.PROJECT}.dsn")):
        raise SystemExit("DSN export failed")
    print(f"placed {len(fps)} parts ({len(todo)} auto) on {W} x {H} mm")


def fill(board):
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())


def stitch(board, pitch=1.6):
    """GND stitching vias on a grid wherever top and bottom GND pours both exist and nothing else is near."""
    gnd = board.FindNet("GND")
    items = []
    for t in board.GetTracks():
        items.append(t)
    pads = [pd for f in board.GetFootprints() for pd in f.Pads()]
    zones = {z.GetLayer(): z for z in board.Zones() if z.GetNetname() == "GND"}
    zt, zb = zones.get(pcbnew.F_Cu), zones.get(pcbnew.B_Cu)
    n = 0
    r = 0.225
    y = 0.8
    while y < H - 0.8:
        x = 0.8
        while x < W - 0.8:
            p = P(x, y)
            ok = zt is not None and zb is not None
            if ok:
                ok = zt.HitTestFilledArea(pcbnew.F_Cu, p, mm(r + 0.15)) and zb.HitTestFilledArea(pcbnew.B_Cu, p, mm(r + 0.15))
            if ok:
                for pd in pads:                       # no via in or touching any pad, GND pads included
                    if pd.HitTest(p, mm(r + (0.3 if pd.GetNetname() != "GND" else 0.15))):
                        ok = False
                        break
            if ok:
                for t in items:
                    near = mm(0.75) if isinstance(t, pcbnew.PCB_VIA) else mm(r + 0.3)
                    if (t.GetNetname() != "GND" or isinstance(t, pcbnew.PCB_VIA)) and t.HitTest(p, near):
                        ok = False
                        break
            if ok:
                v = pcbnew.PCB_VIA(board)
                v.SetPosition(p)
                v.SetWidth(mm(0.45))
                v.SetDrill(mm(0.2))
                v.SetNet(gnd)
                board.Add(v)
                items.append(v)
                n += 1
            x += pitch
        y += pitch
    return n


def finish():
    board = pcbnew.LoadBoard(PCB)
    ses = os.path.join(ROOT, "route", f"{D.PROJECT}.ses")
    if not pcbnew.ImportSpecctraSES(board, ses):
        raise SystemExit("SES import failed")
    if PLANES != "GND+3V3":
        zone(board, "3V3", pcbnew.In2_Cu, name="3V3_L3", clearance=0.15)
    zone(board, "GND", pcbnew.F_Cu, name="GND_L1", clearance=0.15)
    zone(board, "GND", pcbnew.B_Cu, name="GND_L4", clearance=0.15)
    fill(board)
    n = stitch(board)
    fill(board)
    pcbnew.SaveBoard(PCB, board)
    print(f"routed board saved, {n} stitching vias")


if __name__ == "__main__":
    {"place": place, "finish": finish}[sys.argv[1]]()
