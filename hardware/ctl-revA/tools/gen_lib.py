"""Project library for moto_ctl: box symbols for the ICs/connectors, LCSC (EasyEDA) footprints
imported from ~/dl-untrusted/easyeda-mk (courtyards rebuilt), and custom wire/test pads.
Box-symbol and courtyard helpers are copied from WLED-Mobos indoor-revA/tools/gen_lib.py."""
import glob
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(__file__))
import design as D  # noqa: E402
from sexpr import Sym, dump  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EASY = os.path.expanduser("~/dl-untrusted/easyeda-mk")
NO, YES = Sym("no"), Sym("yes")
LIB = os.path.join(ROOT, f"{D.PROJECT}.pretty")
MODELS = os.path.join(ROOT, f"{D.PROJECT}.3dshapes")


# ------------------------------------------------------------------ symbols
def eff(size=1.27, hide=False):
    e = ["effects", ["font", ["size", size, size]]]
    if hide:
        e.append(["hide", YES])
    return e


def box(name, left=(), right=(), top=(), bottom=(), ref="U", desc="", width=None):
    """Rectangle symbol. Each side is a list of (number, name[, type]). Pins on a 2.54 grid."""
    def L(x):
        return list(x)
    left, right, top, bottom = L(left), L(right), L(top), L(bottom)
    rows = max(len(left), len(right), 1)
    longest = max([len(p[1]) for p in left + right] + [4])
    w = width or max(2.54 * round((longest * 1.27 * 0.9 * 2 + 5) / 2.54), 2.54 * (max(len(top), len(bottom)) + 1), 10.16)
    w = 2.54 * round(w / 2.54 / 2) * 2
    h = 2.54 * (rows + 1)
    x0, y0 = -w / 2, h / 2
    pins = []

    PL = 3.81

    def pin(num, nm, x, y, ang, typ="passive"):
        pins.append(["pin", Sym(typ), Sym("line"), ["at", x, y, ang], ["length", PL],
                     ["name", nm, eff()], ["number", str(num), eff()]])
    for i, p in enumerate(left):
        pin(p[0], p[1], x0 - PL, y0 - 2.54 * (i + 1), 0, *(p[2:] or []))
    for i, p in enumerate(right):
        pin(p[0], p[1], -x0 + PL, y0 - 2.54 * (i + 1), 180, *(p[2:] or []))
    for i, p in enumerate(top):
        pin(p[0], p[1], -2.54 * (len(top) - 1) / 2 + 2.54 * i, y0 + PL, 270, *(p[2:] or []))
    for i, p in enumerate(bottom):
        pin(p[0], p[1], -2.54 * (len(bottom) - 1) / 2 + 2.54 * i, -y0 - PL, 90, *(p[2:] or []))
    for p in pins:   # snap to the 1.27 grid
        p[3][1] = round(p[3][1] / 1.27) * 1.27
        p[3][2] = round(p[3][2] / 1.27) * 1.27
    return ["symbol", name, ["pin_names", ["offset", 0.762]], ["exclude_from_sim", NO], ["in_bom", YES],
            ["on_board", YES],
            ["property", "Reference", ref, ["at", x0, y0 + 1.27, 0], eff()],
            ["property", "Value", name, ["at", x0, -y0 - 1.9, 0], eff()],
            ["property", "Footprint", "", ["at", 0, 0, 0], eff(hide=True)],
            ["property", "Datasheet", "", ["at", 0, 0, 0], eff(hide=True)],
            ["property", "Description", desc, ["at", 0, 0, 0], eff(hide=True)],
            ["symbol", f"{name}_0_1", ["rectangle", ["start", x0, y0], ["end", -x0, -y0],
                                       ["stroke", ["width", 0.254], ["type", Sym("default")]],
                                       ["fill", ["type", Sym("background")]]]],
            ["symbol", f"{name}_1_1", *pins], ["embedded_fonts", NO]]


def io():
    import pcbnew
    return pcbnew.PCB_IO_MGR.PluginFind(pcbnew.PCB_IO_MGR.KICAD_SEXP)


def courtyard_box(fp, margin=0.1):
    """bbox(pads + EasyEDA body outline, which it draws on F.CrtYd) + margin, footprint coords (mm).
    Silkscreen is ignored: this board is potted, so the layout is packed to the body, not the ink."""
    import pcbnew
    b = None
    for pd in fp.Pads():
        bb = pd.GetBoundingBox()
        if b is None:
            b = bb
        else:
            b.Merge(bb)
    for it in fp.GraphicalItems():
        if it.GetLayer() == pcbnew.F_CrtYd and not isinstance(it, pcbnew.PCB_TEXT):
            b.Merge(it.GetBoundingBox())
    t = pcbnew.ToMM
    return (t(b.GetLeft()) - margin, t(b.GetTop()) - margin, t(b.GetRight()) + margin, t(b.GetBottom()) + margin)


def replace_courtyard(path, cb):
    from sexpr import parse
    tree = parse(open(path).read())
    def on_crtyd(x):
        return isinstance(x, list) and x and str(x[0]).startswith("fp_") and str(x[0]) != "fp_text" and any(
            isinstance(y, list) and y and y[0] == "layer" and y[1] in ("F.CrtYd", "B.CrtYd", "F.SilkS", "Cmts.User")
            for y in x)
    tree = [x for x in tree if not on_crtyd(x)]
    tree.append(["fp_rect", ["start", round(cb[0], 3), round(cb[1], 3)], ["end", round(cb[2], 3), round(cb[3], 3)],
                 ["stroke", ["width", 0.05], ["type", Sym("solid")]], ["fill", Sym("no")], ["layer", "F.CrtYd"]])
    open(path, "w").write(dump(tree) + "\n")




def symbols():
    s = []
    s.append(box("ESP32-C3FH4X", desc="ESP32-C3 RISC-V WiFi/BLE SoC, 4 MB in-package flash, QFN-32 5x5",
                 left=[("2", "VDD3P3", "passive"), ("3", "VDD3P3", "passive"), ("11", "VDD3P3_RTC", "passive"),
                       ("17", "VDD3P3_CPU", "passive"), ("31", "VDDA", "passive"), ("32", "VDDA", "passive"),
                       ("18", "VDD_SPI", "passive"), ("7", "CHIP_EN", "input"), ("1", "LNA_IN", "bidirectional"),
                       ("30", "XTAL_P", "passive"), ("29", "XTAL_N", "passive"), ("33", "GND/EP", "passive"),
                       ("19", "NC", "no_connect"), ("20", "NC", "no_connect"), ("21", "NC", "no_connect"),
                       ("22", "NC", "no_connect"), ("23", "NC", "no_connect"), ("24", "NC", "no_connect")],
                 right=[("4", "GPIO0", "bidirectional"), ("5", "GPIO1", "bidirectional"), ("6", "GPIO2", "bidirectional"),
                        ("8", "GPIO3", "bidirectional"), ("9", "GPIO4/MTMS", "bidirectional"),
                        ("10", "GPIO5/MTDI", "bidirectional"), ("12", "GPIO6/MTCK", "bidirectional"),
                        ("13", "GPIO7/MTDO", "bidirectional"), ("14", "GPIO8", "bidirectional"),
                        ("15", "GPIO9", "bidirectional"), ("16", "GPIO10", "bidirectional"),
                        ("25", "GPIO18/USB_D-", "bidirectional"), ("26", "GPIO19/USB_D+", "bidirectional"),
                        ("27", "GPIO20/U0RXD", "bidirectional"), ("28", "GPIO21/U0TXD", "bidirectional")]))
    s.append(box("LMR51606", desc="TI LMR516xx 4-65 V buck, SOT-23-6",
                 left=[("5", "VIN", "passive"), ("4", "EN", "input"), ("2", "GND", "passive")],
                 right=[("1", "CB", "passive"), ("6", "SW", "passive"), ("3", "FB", "input")]))
    s.append(box("SRV05-4", desc="4-line ESD/TVS array, steering diodes to VCC/GND",
                 left=[("1", "IO1"), ("3", "IO2"), ("4", "IO3"), ("6", "IO4")], right=[("5", "VCC"), ("2", "GND")]))
    s.append(box("CPC1017N", desc="PhotoMOS SSR 1-form-A 60 V 100 mA, SOP-4",
                 left=[("1", "LED+"), ("2", "LED-")], right=[("4", "OUT"), ("3", "OUT")]))
    s.append(box("IPEX", ref="J", desc="IPEX-1 / u.FL coaxial receptacle", left=[("1", "RF")],
                 right=[("2", "GND"), ("3", "GND")]))
    s.append(box("WIREPAD", ref="W", desc="Bottom-side SMD pad for a flying lead", left=[("1", "W")], width=5.08))
    s.append(box("TESTPAD", ref="TP", desc="Bottom-side test/programming pad", left=[("1", "TP")], width=5.08))
    lib = ["kicad_symbol_lib", ["version", 20241209], ["generator", "moto_ctl_gen"], ["generator_version", "9.0"], *s]
    with open(os.path.join(ROOT, f"{D.PROJECT}.kicad_sym"), "w") as f:
        f.write(dump(lib) + "\n")


def import_easyeda():
    import pcbnew
    os.makedirs(LIB, exist_ok=True)
    os.makedirs(MODELS, exist_ok=True)
    src = f"{EASY}/easyeda2kicad.pretty"
    needed = {p["fp"].split(":")[1] for p in D.parts} - {"WIREPAD", "TESTPAD"}
    for name in sorted(needed):
        if not os.path.exists(f"{src}/{name}.kicad_mod"):
            raise SystemExit(f"missing footprint {name} in {src}")
        fp = pcbnew.FootprintLoad(src, name)
        fp.SetFPID(pcbnew.LIB_ID(D.PROJECT, name))
        cb = courtyard_box(fp)
        fp.Reference().SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(0.5), pcbnew.FromMM(0.5)))
        fp.Reference().SetTextThickness(pcbnew.FromMM(0.08))
        io().FootprintSave(LIB, fp)
        path = f"{LIB}/{name}.kicad_mod"
        replace_courtyard(path, cb)
        txt = open(path).read()
        for m in re.findall(r'\(model "([^"]+)"', txt):
            base = os.path.splitext(os.path.basename(m))[0]
            for ext in (".wrl", ".step"):
                f = f"{EASY}/easyeda2kicad.3dshapes/{base}{ext}"
                if os.path.exists(f):
                    shutil.copy(f, MODELS)
            txt = txt.replace(m, "${KIPRJMOD}/" + f"{D.PROJECT}.3dshapes/{base}.wrl")
        open(path, "w").write(txt)


def pad_fp(name, w, h, shape, desc, text):
    """Single SMD pad footprint (placed flipped onto the bottom side by gen_pcb)."""
    import pcbnew
    fp = pcbnew.FOOTPRINT(None)
    fp.SetFPID(pcbnew.LIB_ID(D.PROJECT, name))
    fp.SetLibDescription(desc)
    fp.SetAttributes(pcbnew.FP_SMD | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
    pd = pcbnew.PAD(fp)
    pd.SetNumber("1")
    pd.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
    pd.SetLayerSet(pd.SMDMask())
    pd.SetShape(shape)
    if shape == pcbnew.PAD_SHAPE_ROUNDRECT:
        pd.SetRoundRectRadiusRatio(pcbnew.F_Cu, 0.25)
    pd.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(pcbnew.FromMM(w), pcbnew.FromMM(h)))
    fp.Add(pd)
    fp.Reference().SetVisible(False)
    fp.Value().SetVisible(False)
    io().FootprintSave(LIB, fp)
    replace_courtyard(f"{LIB}/{name}.kicad_mod", (-w / 2 - 0.1, -h / 2 - 0.1, w / 2 + 0.1, h / 2 + 0.1))


def footprints():
    import pcbnew
    shutil.rmtree(LIB, ignore_errors=True)
    shutil.rmtree(MODELS, ignore_errors=True)
    import_easyeda()
    pad_fp("WIREPAD", 1.6, 2.6, pcbnew.PAD_SHAPE_ROUNDRECT, "Flying-lead pad, 22-26 AWG", "W")
    pad_fp("TESTPAD", 1.0, 1.0, pcbnew.PAD_SHAPE_CIRCLE, "Test / pogo pad", "TP")
    with open(os.path.join(ROOT, "fp-lib-table"), "w") as f:
        f.write(f'(fp_lib_table\n  (version 7)\n  (lib (name "{D.PROJECT}")(type "KiCad")(uri "${{KIPRJMOD}}/{D.PROJECT}.pretty")(options "")(descr ""))\n)\n')
    with open(os.path.join(ROOT, "sym-lib-table"), "w") as f:
        f.write(f'(sym_lib_table\n  (version 7)\n  (lib (name "{D.PROJECT}")(type "KiCad")(uri "${{KIPRJMOD}}/{D.PROJECT}.kicad_sym")(options "")(descr ""))\n)\n')


if __name__ == "__main__":
    symbols()
    footprints()
    print("library written:", len(os.listdir(LIB)), "footprints")
