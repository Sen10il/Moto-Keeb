"""Align EasyEDA raw STEP models with the (correctly placed) WRL models that easyeda2kicad generates:
X/Y by bounding-box centre, Z by bottom face. Adapted from WLED-Mobos indoor-revA/tools/fix_steps.py.
Difference: the original geometry is kept untouched (with its colours) and wrapped in an assembly whose
single component carries the translation, so the exported 3D assembly keeps the part colours.
Run from the board folder: . ~/eda/env.sh; unset PYTHONPATH; ~/stepvenv/bin/python tools/fix_steps.py"""
import glob
import os
import re
import shutil

import numpy as np
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.gp import gp_Trsf, gp_Vec
from OCP.IFSelect import IFSelect_RetDone
from OCP.OCP.collections import Sequence_TDF_Label
from OCP.STEPCAFControl import STEPCAFControl_Reader, STEPCAFControl_Writer
from OCP.STEPControl import STEPControl_AsIs
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDocStd import TDocStd_Document
from OCP.TopLoc import TopLoc_Location
from OCP.XCAFDoc import XCAFDoc_DocumentTool

D = "moto_ctl.3dshapes"
RAW = "route/raw_step"
os.makedirs(RAW, exist_ok=True)
for w in sorted(glob.glob(f"{D}/*.wrl")):
    name = os.path.basename(w)[:-4]
    src = f"{RAW}/{name}.step"
    if not os.path.exists(src):
        if not os.path.exists(f"{D}/{name}.step"):
            continue
        shutil.copy(f"{D}/{name}.step", src)          # keep the untouched original once
    txt = open(w).read()
    P = np.vstack([np.array([float(x) for x in re.findall(r"-?\d+\.?\d*(?:[eE]-?\d+)?", b)]).reshape(-1, 3)
                   for b in re.findall(r"point\s*\[([^\]]*)\]", txt)]) * 2.54
    a0, a1 = P.min(0), P.max(0)

    doc = TDocStd_Document(TCollection_ExtendedString("XmlXCAF"))
    rd = STEPCAFControl_Reader()
    rd.SetColorMode(True)
    rd.SetNameMode(True)
    assert rd.ReadFile(src) == IFSelect_RetDone, src
    rd.Transfer(doc)
    st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    roots = Sequence_TDF_Label()
    st.GetFreeShapes(roots)
    b = Bnd_Box()
    for i in range(1, roots.Length() + 1):
        BRepBndLib.Add_s(st.GetShape_s(roots.Value(i)), b, False)
    b0 = np.array([b.CornerMin().X(), b.CornerMin().Y(), b.CornerMin().Z()])
    b1 = np.array([b.CornerMax().X(), b.CornerMax().Y(), b.CornerMax().Z()])
    d = (a0 + a1) / 2 - (b0 + b1) / 2
    d[2] = a0[2] - b0[2]
    t = gp_Trsf()
    t.SetTranslation(gp_Vec(*map(float, d)))
    asm = st.NewShape()                                 # new top-level assembly -> original as a moved component
    for i in range(1, roots.Length() + 1):
        st.AddComponent(asm, roots.Value(i), TopLoc_Location(t))
    st.UpdateAssemblies()
    wr = STEPCAFControl_Writer()
    wr.SetColorMode(True)
    wr.SetNameMode(True)
    wr.Transfer(doc, STEPControl_AsIs)
    wr.Write(f"{D}/{name}.step")
    print(f"{name:44} moved {np.round(d, 2)}")
