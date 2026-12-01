"""JLCPCB deliverables: Gerber+drill zip, BOM (JLC format), CPL (JLC format), THT shopping list."""
import csv
import os
import shutil
import subprocess
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(__file__))
import design as D  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PCB = os.path.join(ROOT, f"{D.PROJECT}.kicad_pcb")
FAB = os.path.join(ROOT, "fab")


def run(*a):
    subprocess.run(a, check=True, stdout=subprocess.DEVNULL)


def main():
    shutil.rmtree(FAB, ignore_errors=True)
    g = os.path.join(FAB, "gerbers")
    os.makedirs(g)
    run("kicad-cli", "pcb", "export", "gerbers", "-o", g + "/", "--use-drill-file-origin",
        "-l", "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts", PCB)
    run("kicad-cli", "pcb", "export", "drill", "-o", g + "/", "--drill-origin", "plot", "--format", "excellon",
        "--excellon-units", "mm", "--excellon-separate-th", "--generate-map", "--map-format", "gerberx2", PCB)
    shutil.make_archive(os.path.join(FAB, f"{D.PROJECT}_JLCPCB_gerbers"), "zip", g)

    board = pcbnew.LoadBoard(PCB)
    org = board.GetDesignSettings().GetAuxOrigin()
    parts = {p["ref"]: p for p in D.parts}
    smt, tht = {}, {}
    cpl = []
    for f in board.GetFootprints():
        ref = f.GetReference()
        p = parts.get(ref)
        if not p or not p["lcsc"]:
            continue
        key = (p["lcsc"], f.GetFPID().GetLibItemName().wx_str())
        if p["tht"]:
            tht.setdefault(key, []).append(ref)
            continue
        smt.setdefault(key, []).append(ref)
        pos = f.GetPosition()
        rot = f.GetOrientationDegrees() % 360
        cpl.append((ref, round(pcbnew.ToMM(pos.x - org.x), 4), round(-pcbnew.ToMM(pos.y - org.y), 4),
                    "Top", round(rot, 2)))

    def nat(r):
        return (r.rstrip("0123456789"), int("".join(c for c in r if c.isdigit()) or 0))
    with open(os.path.join(FAB, f"{D.PROJECT}_BOM_JLCPCB.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for (lc, fp), refs in sorted(smt.items(), key=lambda kv: nat(sorted(kv[1], key=nat)[0])):
            refs = sorted(refs, key=nat)
            val = parts[refs[0]]["value"].replace("12V (red)", "LED red").replace("3V3 (red)", "LED red")
            w.writerow([val, ",".join(refs), fp, lc])
    with open(os.path.join(FAB, f"{D.PROJECT}_CPL_JLCPCB.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for row in sorted(cpl, key=lambda r: nat(r[0])):
            w.writerow(row)
    with open(os.path.join(FAB, f"{D.PROJECT}_THT_parts_order_from_LCSC.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Qty per board", "Designator", "Description", "LCSC Part #", "Notes"])
        for (lc, fp), refs in sorted(tht.items()):
            note = "2 per board (two 1x15 rows)" if refs == ["U2"] else "hand solder"
            qty = 2 if refs == ["U2"] else len(refs)
            w.writerow([qty, ",".join(refs), parts[refs[0]]["mpn"] or parts[refs[0]]["value"], lc, note])
    print(f"BOM lines {len(smt)}, CPL parts {len(cpl)}, THT lines {len(tht)}")


if __name__ == "__main__":
    main()
