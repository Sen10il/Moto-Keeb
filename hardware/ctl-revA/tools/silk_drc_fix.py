"""Final silk pass driven by KiCad's own DRC: for every silk_overlap pair of (footprint silk graphic,
board text), move that footprint graphic to the Fab layer (the board label wins: it tells the
installer which wire goes where). usage: silk_drc_fix.py board.kicad_pcb drc.rpt"""
import re
import sys

import pcbnew

board = pcbnew.LoadBoard(sys.argv[1])
rpt = open(sys.argv[2]).read()
pairs = re.findall(r"\[silk_overlap\][^\n]*\n[^\n]*\n\s+@\(([\d.]+) mm, ([\d.]+) mm\): (.*?)\n\s+@\(([\d.]+) mm, ([\d.]+) mm\): (.*?)\n", rpt)
moved = 0
for x1, y1, a, x2, y2, b in pairs:
    items = [(float(x1), float(y1), a), (float(x2), float(y2), b)]
    if not any("PCB text" in t for _, _, t in items):
        continue
    for x, y, t in items:
        m = re.match(r"(Segment|Arc|Circle|Rectangle|Polygon) of (\S+) on ([FB])\.Silkscreen", t)
        if not m:
            continue
        ref, side = m.group(2), m.group(3)
        f = board.FindFootprintByReference(ref)
        silk, fab = (pcbnew.F_SilkS, pcbnew.F_Fab) if side == "F" else (pcbnew.B_SilkS, pcbnew.B_Fab)
        p = pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))
        for it in f.GraphicalItems():
            if it.GetLayer() == silk and not isinstance(it, pcbnew.PCB_TEXT) and it.HitTest(p, pcbnew.FromMM(0.05)):
                it.SetLayer(fab)
                moved += 1
pcbnew.SaveBoard(sys.argv[1], board)
print("footprint silk under board labels moved to Fab:", moved)
