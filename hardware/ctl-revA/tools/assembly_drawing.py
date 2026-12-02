"""Assembly drawing for a board too dense for silkscreen designators: every top-side part's
courtyard outline with its designator printed small at its centre (Fab layer only, nothing is
added to the real board). usage: assembly_drawing.py board.kicad_pcb out.pdf"""
import os
import subprocess
import sys
import tempfile

import pcbnew

src, out = sys.argv[1], sys.argv[2]
b = pcbnew.LoadBoard(src)
for f in b.GetFootprints():
    r = f.Reference()
    if f.IsFlipped():
        r.SetVisible(False)
        continue
    r.SetLayer(pcbnew.F_Fab)
    r.SetVisible(True)
    c = f.GetCourtyard(pcbnew.F_CrtYd).BBox() if f.GetCourtyard(pcbnew.F_CrtYd).OutlineCount() else f.GetBoundingBox()
    size = max(0.25, min(0.6, pcbnew.ToMM(min(c.GetWidth(), c.GetHeight())) * 0.45))
    r.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(size), pcbnew.FromMM(size)))
    r.SetTextThickness(pcbnew.FromMM(size * 0.13))
    r.SetPosition(c.GetCenter())
    r.SetTextAngleDegrees(90 if c.GetHeight() > c.GetWidth() * 1.4 else 0)
    f.Value().SetVisible(False)
    for it in f.GraphicalItems():               # EasyEDA footprints carry their own Fab texts: hide them
        if isinstance(it, pcbnew.PCB_TEXT) and it.GetLayer() in (pcbnew.F_Fab, pcbnew.F_SilkS):
            it.SetLayer(pcbnew.User_9)        # not plotted
tmp = os.path.join(tempfile.mkdtemp(), os.path.basename(src))
for ext in (".kicad_pro",):
    p = os.path.splitext(src)[0] + ext
    if os.path.exists(p):
        open(os.path.splitext(tmp)[0] + ext, "w").write(open(p).read())
pcbnew.SaveBoard(tmp, b)
subprocess.run(["kicad-cli", "pcb", "export", "pdf", "--mode-single", "-l", "F.Fab,F.Courtyard,Edge.Cuts",
                "--black-and-white", "-o", out, tmp], check=True, stdout=subprocess.DEVNULL)
print("assembly drawing ->", out)
