"""Silkscreen clean-up for a finished board: designators in clear space, with leader lines.

usage: silk_refs.py board.kicad_pcb [--max-radius MM] [--keep-hidden REF,REF]

1. Footprint silk graphics that touch a pad (or its 0.15 mm silk clearance) are moved to the Fab
   layer of the same side: the outline stays in the assembly drawing, but no ink lands on copper.
2. Every visible-or-hidden designator is checked. A designator that is clean where it is stays put.
   Otherwise it searches outward (on its own side) for free space: off pads, off other parts'
   courtyards, off other text, inside the board.
3. If the new spot is not touching its part, a silk leader line is routed (A* on a 0.1 mm grid,
   8 directions) from the text to the part's courtyard edge, walking around pads, other parts'
   courtyards, text and earlier leaders. The path is simplified to straight / 45-degree runs.
The board is saved in place.
"""
import heapq
import math
import sys

import pcbnew

mm = pcbnew.FromMM
TO = pcbnew.ToMM
CLR_PAD = 0.15        # silk to exposed copper
CLR_TXT = 0.12        # text to other text / leaders
GRID = 0.1            # leader routing grid (mm)
LEADER_W = 0.121      # leader line width (mm); the odd 0.001 marks our leaders so a re-run removes them
ADJACENT = 0.6        # text closer than this to its courtyard needs no leader (mm)

args = sys.argv[1:]
path = args[0]
max_r = float(args[args.index("--max-radius") + 1]) if "--max-radius" in args else 22.0
keep_hidden = set(args[args.index("--keep-hidden") + 1].split(",")) if "--keep-hidden" in args else set()

board = pcbnew.LoadBoard(path)
edge = board.GetBoardEdgesBoundingBox()
EX0, EY0, EX1, EY1 = (TO(edge.GetLeft()) + 0.5, TO(edge.GetTop()) + 0.5,
                      TO(edge.GetRight()) - 0.5, TO(edge.GetBottom()) - 0.5)
# idempotent: drop leaders (and their end dots) from a previous run, and zero-length tracks
for d in list(board.Drawings()):
    if isinstance(d, pcbnew.PCB_SHAPE) and d.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS) and \
            (d.GetWidth() == pcbnew.FromMM(0.121) or (d.GetShape() == pcbnew.SHAPE_T_CIRCLE and d.GetWidth() == pcbnew.FromMM(0.05))):
        board.Delete(d)
for t in list(board.GetTracks()):
    if t.GetClass() == "PCB_TRACK" and t.GetStart() == t.GetEnd():
        board.Delete(t)


def rect(b, g=0.0):
    return (TO(b.GetLeft()) - g, TO(b.GetTop()) - g, TO(b.GetRight()) + g, TO(b.GetBottom()) + g)


def hit(a, b):
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


def seg_rect_hit(x0, y0, x1, y1, w, r):
    """Thick segment vs rectangle (conservative: sample along the segment)."""
    n = max(2, int(math.hypot(x1 - x0, y1 - y0) / 0.05))
    h = w / 2
    for i in range(n + 1):
        t = i / n
        x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        if r[0] - h <= x <= r[2] + h and r[1] - h <= y <= r[3] + h:
            return True
    return False


fps = list(board.GetFootprints())
SIDES = {False: (pcbnew.F_Cu, pcbnew.F_SilkS, pcbnew.F_Fab, pcbnew.F_CrtYd),
         True: (pcbnew.B_Cu, pcbnew.B_SilkS, pcbnew.B_Fab, pcbnew.B_CrtYd)}


def pads_on(side_flipped):
    cu = SIDES[side_flipped][0]
    out = []
    for f in fps:
        for pd in f.Pads():
            if pd.IsOnLayer(cu):
                out.append(rect(pd.GetBoundingBox(), CLR_PAD))
    return out


PADS = {s: pads_on(s) for s in (False, True)}

# ---- 1. footprint silk graphics over pads -> Fab layer (exact shape collision)
import os

CLR = mm(CLR_PAD)


def own_pad_hits(fp, it, cu):
    sh = it.GetEffectiveShape(it.GetLayer())
    return any(pd.IsOnLayer(cu) and sh.Collide(pd.GetEffectiveShape(cu), CLR) for pd in fp.Pads())


def silk_items(fp, silk):
    return [it for it in fp.GraphicalItems() if it.GetLayer() == silk and not isinstance(it, pcbnew.PCB_TEXT)]


# 1a. library: footprint-intrinsic overlaps (silk over its own pads), so board and library stay identical
libdir = os.path.dirname(os.path.abspath(path))
io = pcbnew.PCB_IO_MGR.PluginFind(pcbnew.PCB_IO_MGR.KICAD_SEXP)
lib_fixed = 0
done = set()
for f in fps:
    fid = f.GetFPID()
    key = (fid.GetLibNickname().wx_str(), fid.GetLibItemName().wx_str())
    pretty = os.path.join(libdir, f"{key[0]}.pretty")
    if key in done or not os.path.exists(os.path.join(pretty, f"{key[1]}.kicad_mod")):
        continue
    done.add(key)
    lf = pcbnew.FootprintLoad(pretty, key[1])
    n = 0
    for it in silk_items(lf, pcbnew.F_SilkS):
        if own_pad_hits(lf, it, pcbnew.F_Cu):
            it.SetLayer(pcbnew.F_Fab)
            n += 1
    if n:
        io.FootprintSave(pretty, lf)
        lib_fixed += n

# 1b. board instances: the same intrinsic fix, plus overlaps with OTHER parts' pads
moved = 0
other_pads = {s: [] for s in (False, True)}
for f in fps:
    for pd in f.Pads():
        for s_, (cu, *_r) in SIDES.items():
            if pd.IsOnLayer(cu):
                other_pads[s_].append((f.GetReference(), pd, cu))
for f in fps:
    flipped = f.IsFlipped()
    cu, silk, fab, _ = SIDES[flipped]
    for it in silk_items(f, silk):
        sh = it.GetEffectiveShape(silk)
        bad = own_pad_hits(f, it, cu)
        if not bad:
            bb = rect(it.GetBoundingBox(), CLR_PAD + 0.1)
            for r, pd, pcu in other_pads[flipped]:
                if r != f.GetReference() and hit(bb, rect(pd.GetBoundingBox())) and \
                        sh.Collide(pd.GetEffectiveShape(pcu), CLR):
                    bad = True
                    break
        if bad:
            it.SetLayer(fab)
            moved += 1


# ---- obstacles per side
def court(f):
    c = f.GetCourtyard(SIDES[f.IsFlipped()][3])
    if c.OutlineCount():
        return rect(c.BBox(), 0.05)
    return rect(f.GetBoundingBox(False, False), 0.05)


COURT = {f.GetReference(): court(f) for f in fps}
TEXTS = {False: [], True: []}
SILKSEG = {False: [], True: []}
for d in board.Drawings():
    if d.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS):
        s = d.GetLayer() == pcbnew.B_SilkS
        if isinstance(d, pcbnew.PCB_TEXT):
            TEXTS[s].append(rect(d.GetBoundingBox(), CLR_TXT))
        else:
            TEXTS[s].append(rect(d.GetBoundingBox(), CLR_TXT))
for f in fps:
    s = f.IsFlipped()
    for it in f.GraphicalItems():
        if it.GetLayer() == SIDES[s][1] and not isinstance(it, pcbnew.PCB_TEXT):
            SILKSEG[s].append(rect(it.GetBoundingBox(), CLR_TXT))


def text_rect(ref):
    return rect(ref.GetBoundingBox(), 0.0)


def clean(r, side, me):
    if r[0] < EX0 or r[1] < EY0 or r[2] > EX1 or r[3] > EY1:
        return False
    rr = (r[0] - CLR_TXT, r[1] - CLR_TXT, r[2] + CLR_TXT, r[3] + CLR_TXT)
    if any(hit(rr, p) for p in PADS[side]):
        return False
    if any(hit(r, t) for t in TEXTS[side]):
        return False
    if any(hit(r, s) for s in SILKSEG[side]):
        return False
    for f in fps:
        if f.GetReference() != me and f.IsFlipped() == side and hit(r, COURT[f.GetReference()]):
            return False
    return True


def gap(r, c):
    dx = max(c[0] - r[2], r[0] - c[2], 0.0)
    dy = max(c[1] - r[3], r[1] - c[3], 0.0)
    return math.hypot(dx, dy)


# ---- leader routing
def route(side, me, a_rect, target, relax=False):
    """A* from the edge of a_rect to the courtyard rect 'target'. Returns list of (x, y) mm or None."""
    x0 = min(a_rect[0], target[0]) - 8.0
    y0 = min(a_rect[1], target[1]) - 8.0
    x1 = max(a_rect[2], target[2]) + 8.0
    y1 = max(a_rect[3], target[3]) + 8.0
    x0, y0, x1, y1 = max(x0, EX0), max(y0, EY0), min(x1, EX1), min(y1, EY1)
    nx, ny = int((x1 - x0) / GRID) + 1, int((y1 - y0) / GRID) + 1
    h = LEADER_W / 2 + 0.08
    blocks = [(p[0] - h, p[1] - h, p[2] + h, p[3] + h) for p in PADS[side]]
    blocks += [(t[0] - h, t[1] - h, t[2] + h, t[3] + h) for t in TEXTS[side]]
    blocks += [(q[0] - h, q[1] - h, q[2] + h, q[3] + h) for q in SILKSEG_LIVE[side]]
    if not relax:
        for f in fps:
            if f.GetReference() != me and f.IsFlipped() == side:
                c = COURT[f.GetReference()]
                blocks.append((c[0] - h, c[1] - h, c[2] + h, c[3] + h))
    blocks = [b for b in blocks if not (b[2] < x0 or b[0] > x1 or b[3] < y0 or b[1] > y1)]
    blocked = bytearray(nx * ny)
    for b in blocks:
        i0, i1 = max(0, int((b[0] - x0) / GRID)), min(nx - 1, int((b[2] - x0) / GRID) + 1)
        j0, j1 = max(0, int((b[1] - y0) / GRID)), min(ny - 1, int((b[3] - y0) / GRID) + 1)
        for j in range(j0, j1 + 1):
            blocked[j * nx + i0: j * nx + i1 + 1] = b"\x01" * (i1 - i0 + 1)

    def inside(r, x, y, g=0.0):
        return r[0] - g <= x <= r[2] + g and r[1] - g <= y <= r[3] + g
    starts, goal = [], set()
    for j in range(ny):
        for i in range(nx):
            x, y = x0 + i * GRID, y0 + j * GRID
            if inside(a_rect, x, y, 0.15) and not inside(a_rect, x, y, -0.0):
                if not blocked[j * nx + i]:
                    starts.append((i, j))
            if inside(target, x, y, 0.05) and not inside(target, x, y, -0.25):
                goal.add((i, j))
                blocked[j * nx + i] = 0
    if not starts or not goal:
        return None
    tx, ty = (target[0] + target[2]) / 2, (target[1] + target[3]) / 2
    def hcost(i, j):
        return math.hypot(x0 + i * GRID - tx, y0 + j * GRID - ty) * 0.5
    openq = [(hcost(*s), 0.0, s, None) for s in starts]
    heapq.heapify(openq)
    came, seen = {}, set()
    moves = [(1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)]
    end = None
    while openq:
        _, g, cur, prev = heapq.heappop(openq)
        if cur in seen:
            continue
        seen.add(cur)
        came[cur] = prev
        if cur in goal:
            end = cur
            break
        for di, dj, c in moves:
            ni, nj = cur[0] + di, cur[1] + dj
            if 0 <= ni < nx and 0 <= nj < ny and (ni, nj) not in seen and not blocked[nj * nx + ni]:
                turn = 0.0
                if prev is not None and (cur[0] - prev[0], cur[1] - prev[1]) != (di, dj):
                    turn = 0.6            # prefer few bends
                ng = g + c + turn
                heapq.heappush(openq, (ng + hcost(ni, nj), ng, (ni, nj), cur))
        if len(seen) > 400000:
            break
    if end is None:
        return None
    pts = []
    n = end
    while n is not None:
        pts.append((x0 + n[0] * GRID, y0 + n[1] * GRID))
        n = came[n]
    pts.reverse()
    simp = [pts[0]]                       # merge collinear runs
    for k in range(1, len(pts) - 1):
        a, b, c = simp[-1], pts[k], pts[k + 1]
        d1 = (round((b[0] - a[0]) / GRID), round((b[1] - a[1]) / GRID))
        d2 = (round((c[0] - b[0]) / GRID), round((c[1] - b[1]) / GRID))
        n1 = (d1[0] and d1[0] // abs(d1[0]), d1[1] and d1[1] // abs(d1[1]))
        n2 = (d2[0] and d2[0] // abs(d2[0]), d2[1] and d2[1] // abs(d2[1]))
        if n1 != n2:
            simp.append(b)
    simp.append(pts[-1])
    return simp


def draw(side, pts):
    layer = SIDES[side][1]
    for a, b in zip(pts, pts[1:]):
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(pcbnew.VECTOR2I(mm(a[0]), mm(a[1])))
        s.SetEnd(pcbnew.VECTOR2I(mm(b[0]), mm(b[1])))
        s.SetLayer(layer)
        s.SetWidth(mm(LEADER_W))
        board.Add(s)
        n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / 0.2))
        for k in range(n + 1):
            x, y = a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n
            TEXTS[side].append((x - CLR_TXT, y - CLR_TXT, x + CLR_TXT, y + CLR_TXT))
    # small dot at the part end so the leader reads as a pointer
    c = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_CIRCLE)
    c.SetCenter(pcbnew.VECTOR2I(mm(pts[-1][0]), mm(pts[-1][1])))
    c.SetEnd(pcbnew.VECTOR2I(mm(pts[-1][0] + 0.12), mm(pts[-1][1])))
    c.SetFilled(True)
    c.SetWidth(mm(0.05))
    c.SetLayer(layer)
    board.Add(c)


SILKSEG_LIVE = {False: [], True: []}
for f in fps:
    s_ = f.IsFlipped()
    for it in f.GraphicalItems():
        if it.GetLayer() == SIDES[s_][1] and not isinstance(it, pcbnew.PCB_TEXT):
            SILKSEG_LIVE[s_].append(rect(it.GetBoundingBox(), 0.05))

# ---- 2. board-level silk text (pad labels, titles) off copper: nudge within 3 mm
nudged, stuck = 0, []
for d in list(board.Drawings()):
    if not isinstance(d, pcbnew.PCB_TEXT) or d.GetLayer() not in (pcbnew.F_SilkS, pcbnew.B_SilkS):
        continue
    side = d.GetLayer() == pcbnew.B_SilkS
    r0 = rect(d.GetBoundingBox())
    mine = rect(d.GetBoundingBox(), CLR_TXT)
    others = [t for t in TEXTS[side] if t != mine]
    def ok(r):
        if r[0] < EX0 or r[1] < EY0 or r[2] > EX1 or r[3] > EY1:
            return False
        rr = (r[0] - CLR_TXT, r[1] - CLR_TXT, r[2] + CLR_TXT, r[3] + CLR_TXT)
        return not (any(hit(rr, p) for p in PADS[side]) or any(hit(r, t) for t in others)
                    or any(hit(r, q) for q in SILKSEG_LIVE[side]))
    if ok(r0):
        continue
    p0 = d.GetPosition()
    best = None
    reach = 50 if len(d.GetText()) <= 4 else 200      # pad labels stay within 5 mm; titles may travel 20 mm
    size0, th0, ang0 = d.GetTextSize(), d.GetTextThickness(), d.GetTextAngleDegrees()
    for size, ang in ((None, ang0), (None, ang0 + 90)):
        if size:
            d.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
            d.SetTextThickness(mm(0.1))
        d.SetTextAngleDegrees(ang)
        d.SetPosition(p0)
        r0 = rect(d.GetBoundingBox())
        for k in range(0, reach + 1):
            for dx, dy in [(0, 0)] if k == 0 else [(0, -1), (0, 1), (-1, 0), (1, 0), (-1, -1), (1, -1), (-1, 1), (1, 1)]:
                sx, sy = dx * 0.1 * k, dy * 0.1 * k
                r = (r0[0] + sx, r0[1] + sy, r0[2] + sx, r0[3] + sy)
                if ok(r):
                    best = (sx, sy)
                    break
            if best:
                break
        if best:
            break
    if not best:                                       # give up: restore the original look
        d.SetTextSize(size0)
        d.SetTextThickness(th0)
        d.SetTextAngleDegrees(ang0)
        d.SetPosition(p0)
    TEXTS[side].remove(mine) if mine in TEXTS[side] else None
    if best:
        d.SetPosition(pcbnew.VECTOR2I(p0.x + mm(best[0]), p0.y + mm(best[1])))
        nudged += 1
    else:
        stuck.append(d)
    TEXTS[side].append(rect(d.GetBoundingBox(), CLR_TXT))


# ---- 3. designators
stats = {"kept": 0, "moved": 0, "leader": 0, "hidden": 0}
HIDDEN = []
order = sorted(fps, key=lambda f: -(COURT[f.GetReference()][2] - COURT[f.GetReference()][0]) *
               (COURT[f.GetReference()][3] - COURT[f.GetReference()][1]))   # big parts first
for f in order:
    me, side, ref = f.GetReference(), f.IsFlipped(), f.Reference()
    if me in keep_hidden or not me or me.startswith("#"):
        continue
    if not ref.IsVisible() and ref.GetText() == "":
        continue
    ref.SetVisible(True)
    ref.SetLayer(SIDES[side][1])
    c = COURT[me]
    if clean(text_rect(ref), side, me) and gap(text_rect(ref), c) <= ADJACENT:
        TEXTS[side].append(text_rect(ref))
        stats["kept"] += 1
        continue
    w = text_rect(ref)[2] - text_rect(ref)[0]
    hh = text_rect(ref)[3] - text_rect(ref)[1]
    cx, cy = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2
    cands = []
    step = 0.25
    rmax = int(max_r / step)
    for i in range(-rmax, rmax + 1):
        for j in range(-rmax, rmax + 1):
            x, y = cx + i * step, cy + j * step
            r = (x - w / 2, y - hh / 2, x + w / 2, y + hh / 2)
            g = gap(r, c)
            if g <= max_r:
                cands.append((g, abs(i) + abs(j), x, y, r))
    cands.sort()
    placed = False
    tried_routes = 0
    for g, _, x, y, r in cands:
        if hit(r, c) or not clean(r, side, me):
            continue
        ref.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
        rr = text_rect(ref)
        if g <= ADJACENT:
            TEXTS[side].append(rr)
            stats["moved"] += 1
            placed = True
            break
        tried_routes += 1
        pts = route(side, me, rr, c)
        if pts:
            TEXTS[side].append(rr)
            draw(side, pts)
            stats["leader"] += 1
            placed = True
            break
        if tried_routes > 150:
            break
    if not placed:
        ref.SetVisible(False)
        stats["hidden"] += 1
        HIDDEN.append(f)

# ---- 3b. second pass: text still in clear space, but the leader may cross other parts' bodies
relaxed = []
for f in HIDDEN:
    me, side, ref = f.GetReference(), f.IsFlipped(), f.Reference()
    c = COURT[me]
    ref.SetVisible(True)
    w = text_rect(ref)[2] - text_rect(ref)[0]
    hh = text_rect(ref)[3] - text_rect(ref)[1]
    cx, cy = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2
    cands = sorted((gap((cx + i * 0.25 - w / 2, cy + j * 0.25 - hh / 2, cx + i * 0.25 + w / 2, cy + j * 0.25 + hh / 2), c),
                    cx + i * 0.25, cy + j * 0.25) for i in range(-60, 61) for j in range(-60, 61))
    ok_ = False
    tries = 0
    for g, x, y in cands:
        r = (x - w / 2, y - hh / 2, x + w / 2, y + hh / 2)
        if g < 0.2 or hit(r, c) or not clean(r, side, me):
            continue
        ref.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
        pts = route(side, me, text_rect(ref), c, relax=True)
        tries += 1
        if pts:
            TEXTS[side].append(text_rect(ref))
            draw(side, pts)
            relaxed.append(me)
            ok_ = True
            break
        if tries > 60:
            break
    if not ok_:
        ref.SetVisible(False)
stats["hidden"] -= len(relaxed)
stats["leader_over_parts"] = len(relaxed)
print("leaders crossing other parts' bodies:", relaxed)
print("still hidden:", [f.GetReference() for f in HIDDEN if f.GetReference() not in relaxed])

# ---- 4. pad labels that could not be nudged: move to clear space + leader to the nearest pad
label_leaders, label_left = 0, []
for d in stuck:
    side = d.GetLayer() == pcbnew.B_SilkS
    cu = SIDES[side][0]
    p0 = d.GetPosition()
    best_pd = min(((f.GetReference(), pd) for f in fps for pd in f.Pads() if pd.IsOnLayer(cu)),
                  key=lambda t: (t[1].GetPosition().x - p0.x) ** 2 + (t[1].GetPosition().y - p0.y) ** 2)
    owner, pd = best_pd
    tgt = rect(pd.GetBoundingBox(), 0.4)
    mine = rect(d.GetBoundingBox(), CLR_TXT)
    if mine in TEXTS[side]:
        TEXTS[side].remove(mine)
    w = TO(d.GetBoundingBox().GetWidth())
    hh = TO(d.GetBoundingBox().GetHeight())
    cx, cy = (tgt[0] + tgt[2]) / 2, (tgt[1] + tgt[3]) / 2
    cands = sorted(((gap((cx + i * 0.25 - w / 2, cy + j * 0.25 - hh / 2, cx + i * 0.25 + w / 2, cy + j * 0.25 + hh / 2), tgt),
                     cx + i * 0.25, cy + j * 0.25) for i in range(-40, 41) for j in range(-40, 41)))
    done_ = False
    for g, x, y in cands[:4000]:
        r = (x - w / 2, y - hh / 2, x + w / 2, y + hh / 2)
        if hit(r, tgt) or not clean(r, side, owner):
            continue
        d.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
        rr = rect(d.GetBoundingBox())
        pts = route(side, owner, rr, tgt) or route(side, owner, rr, tgt, relax=True)
        if pts:
            TEXTS[side].append(rect(d.GetBoundingBox(), CLR_TXT))
            draw(side, pts)
            label_leaders += 1
            done_ = True
            break
    if not done_:
        d.SetPosition(p0)
        TEXTS[side].append(mine)
        r = rect(d.GetBoundingBox())
        rr = (r[0] - CLR_TXT, r[1] - CLR_TXT, r[2] + CLR_TXT, r[3] + CLR_TXT)
        bare = [(p[0] + CLR_PAD, p[1] + CLR_PAD, p[2] - CLR_PAD, p[3] - CLR_PAD) for p in PADS[side]]
        if not any(hit(r, p) for p in bare):             # not on copper itself: the label wins
            for f in fps:
                if f.IsFlipped() != side:
                    continue
                for it in f.GraphicalItems():
                    if it.GetLayer() == SIDES[side][1] and not isinstance(it, pcbnew.PCB_TEXT) \
                            and hit(rect(it.GetBoundingBox(), CLR_PAD + 0.05), r):
                        it.SetLayer(SIDES[side][2])
            label_left.append(d.GetText() + " (kept; outlines under it moved to Fab)")
        else:
            label_left.append(d.GetText())
print("pad labels given leaders:", label_leaders, "unplaced:", label_left)

pcbnew.SaveBoard(path, board)
print(f"library silk items moved to Fab: {lib_fixed}; board silk items moved to Fab: {moved}; "
      f"board texts nudged: {nudged}, needing leaders: {[t.GetText() for t in stuck]}; designators {stats}")
