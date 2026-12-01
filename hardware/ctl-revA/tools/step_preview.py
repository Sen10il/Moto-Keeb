"""Render a shaded isometric PNG of a STEP assembly, using the colours stored in the STEP (OCP + matplotlib).
Based on WLED-Mobos indoor-v2/tools/step_preview.py; kicad-cli render can't load part models in the
user-space KiCad (its 3D plugins are looked up in the system path), so the picture comes from the STEP.
usage: step_preview.py in.step out.png [azimuth_deg elevation_deg]
(run with ~/stepvenv/bin/python after `. ~/eda/env.sh; unset PYTHONPATH`)"""
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.collections import PolyCollection  # noqa: E402
from OCP.BRep import BRep_Tool  # noqa: E402
from OCP.BRepMesh import BRepMesh_IncrementalMesh  # noqa: E402
from OCP.IFSelect import IFSelect_RetDone  # noqa: E402
from OCP.Quantity import Quantity_Color  # noqa: E402
from OCP.STEPCAFControl import STEPCAFControl_Reader  # noqa: E402
from OCP.TCollection import TCollection_ExtendedString  # noqa: E402
from OCP.OCP.collections import Sequence_TDF_Label as TDF_LabelSequence  # noqa: E402  (OCP 8 naming)
from OCP.TDocStd import TDocStd_Document  # noqa: E402
from OCP.TopAbs import TopAbs_FACE  # noqa: E402
from OCP.TopExp import TopExp_Explorer  # noqa: E402
from OCP.TopLoc import TopLoc_Location  # noqa: E402
from OCP.TopoDS import TopoDS  # noqa: E402
from OCP.XCAFDoc import XCAFDoc_ColorSurf, XCAFDoc_ColorGen, XCAFDoc_DocumentTool  # noqa: E402

src, out = sys.argv[1], sys.argv[2]
az_d, el_d = (float(sys.argv[3]), float(sys.argv[4])) if len(sys.argv) > 4 else (-35.0, 38.0)

doc = TDocStd_Document(TCollection_ExtendedString("doc"))
rd = STEPCAFControl_Reader()
rd.SetColorMode(True)
assert rd.ReadFile(src) == IFSelect_RetDone
rd.Transfer(doc)
st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
ct = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())


def color_of(shape, fallback):
    c = Quantity_Color()
    for kind in (XCAFDoc_ColorSurf, XCAFDoc_ColorGen):
        ok = ct.GetColor(shape, kind, c) if not hasattr(shape, "Tag") else ct.GetColor_s(shape, kind, c)
        if ok:
            return (c.Red(), c.Green(), c.Blue())
    return fallback


tris, cols = [], []


IC = (0.13, 0.13, 0.14)            # sentinel from guess_colour for package bodies
BODY_GREY = (0.36, 0.36, 0.38)
SILVER = (0.80, 0.80, 0.82)


def solid_colours(shape):
    """For packaged parts: largest solid = moulded body (grey), the rest = leads/tabs (silver)."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from OCP.TopAbs import TopAbs_SOLID
    sols = []
    ex = TopExp_Explorer(shape, TopAbs_SOLID)
    while ex.More():
        s_ = ex.Current()
        b = Bnd_Box()
        BRepBndLib.Add_s(s_, b, False)
        m, M = b.CornerMin(), b.CornerMax()
        sols.append((s_, (M.X() - m.X()) * (M.Y() - m.Y()) * (M.Z() - m.Z())))
        ex.Next()
    if len(sols) < 2:
        return None
    big = max(v for _, v in sols)
    return [(s_, BODY_GREY if v == big else SILVER) for s_, v in sols]


def mesh(shape, loc, base):
    """Triangulate the prototype shape (so face colours resolve), then place it with loc."""
    if base == IC:
        parts = solid_colours(shape)
        if parts:
            for s_, rgb in parts:
                mesh(s_, loc, rgb)
            return
        base = BODY_GREY
    BRepMesh_IncrementalMesh(shape, 0.05, False, 0.4, True)
    T0 = loc.Transformation()
    base = color_of(shape, base)
    ex = TopExp_Explorer(shape, TopAbs_FACE)
    while ex.More():
        f = TopoDS.Face(ex.Current())
        rgb = color_of(f, base)
        floc = TopLoc_Location()
        t = BRep_Tool.Triangulation_s(f, floc)
        if t is not None:
            tr = floc.Transformation()
            pts = np.array([[p.X(), p.Y(), p.Z()] for p in
                            (t.Node(i).Transformed(tr).Transformed(T0) for i in range(1, t.NbNodes() + 1))])
            for i in range(1, t.NbTriangles() + 1):
                a, b, c = t.Triangle(i).Get()
                tris.append(pts[[a - 1, b - 1, c - 1]])
                cols.append(rgb)
        ex.Next()


def guess_colour(shape):
    """KiCad's STEP carries few colours; pick a believable one from the solid's size and height."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    b = Bnd_Box()
    BRepBndLib.Add_s(shape, b, False)
    m, M = b.CornerMin(), b.CornerMax()
    dx, dy, dz = M.X() - m.X(), M.Y() - m.Y(), M.Z() - m.Z()
    if M.Z() < 1.7:                                   # PCB core / mask / silk
        thin, big = dz < 0.06, dx > 15 and dy > 12
        if thin and not big:
            return (0.95, 0.95, 0.95)                 # silkscreen text
        if thin and big and m.Z() > 1.5:
            return (0.10, 0.42, 0.24)                 # top solder mask (slightly lighter than the edge)
        return (0.07, 0.36, 0.20)                     # green solder mask / board
    if dz < 0.75 and max(dx, dy) < 2.3:
        return (0.78, 0.66, 0.47)                     # 0201/0402/0603 passives
    if max(dx, dy) < 3.0 and dz < 1.4:
        return (0.82, 0.82, 0.84)                     # crystal can / IPEX (metal)
    return (0.13, 0.13, 0.14)                         # IC / diode / relay bodies


def walk(label, loc, inherited):
    shape = st.GetShape_s(label)
    rgb = color_of(label, inherited) if inherited is not None else color_of(label, (0.6, 0.6, 0.6))
    if st.IsAssembly_s(label):
        comps = TDF_LabelSequence()
        st.GetComponents_s(label, comps)
        for i in range(1, comps.Length() + 1):
            c = comps.Value(i)
            ref = c
            from OCP.TDF import TDF_Label
            r = TDF_Label()
            if st.GetReferredShape_s(c, r):
                ref = r
            walk(ref, loc.Multiplied(st.GetLocation_s(c)), color_of(c, rgb))
    else:
        mesh(shape, loc, guess_colour(shape.Moved(loc)) if inherited is None or rgb == (0.6, 0.6, 0.6) else rgb)


roots = TDF_LabelSequence()
st.GetFreeShapes(roots)
for i in range(1, roots.Length() + 1):
    walk(roots.Value(i), TopLoc_Location(), None)

T = np.array(tris)
C = np.array(cols)
az, el = np.radians(az_d), np.radians(el_d)
R1 = np.array([[np.cos(az), -np.sin(az), 0], [np.sin(az), np.cos(az), 0], [0, 0, 1]])
R2 = np.array([[1, 0, 0], [0, np.cos(el), -np.sin(el)], [0, np.sin(el), np.cos(el)]])
V = T @ (R2 @ R1).T                                   # x right, y depth (away), z up
n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
light = np.array([0.35, -0.45, 0.82])
light /= np.linalg.norm(light)
shade = 0.45 + 0.55 * np.abs(n @ light)
F = np.clip(C * shade[:, None], 0, 1)
board = T[:, :, 2].max(1) < 1.7                     # PCB + mask/silk first, then parts far to near
order = np.lexsort((-V[:, :, 1].mean(1), ~board))
fig, ax = plt.subplots(figsize=(12, 9), dpi=160)
ax.add_collection(PolyCollection(V[order][:, :, [0, 2]], facecolors=F[order], edgecolors=F[order], linewidths=0.15))
ax.autoscale()
ax.set_aspect("equal")
ax.axis("off")
fig.savefig(out, bbox_inches="tight", facecolor="white", pad_inches=0.15)
print(len(T), "triangles ->", out)
