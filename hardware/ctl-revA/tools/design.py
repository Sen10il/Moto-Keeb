"""Moto-keeb lever controller, rev A: potted, automotive-hardened, smallest-possible board.

ESP32-C3FH4X chip-down (4 MB flash in package, -40..105 C), external antenna on IPEX (u.FL),
100 V-survivable 12 V front end, 6 switch inputs + encoder, 2 isolated PhotoMOS outputs
(garage remote, dashcam event button), 2 UARTs (WLED controller, MeshCore radio).

Single source of truth: every part has a reference, symbol, value, footprint, LCSC part number,
schematic block and a pin -> net map. gen_sch.py / gen_pcb.py / gen_fab.py read this file.
Hardening requirements come from WLED-Mobos indoor-revA README, "Phase 2" section.
"""

PROJECT = "moto_ctl"
P = PROJECT

parts = []


def part(ref, sym, value, fp, lcsc, block, pins, nc=(), mpn="", bom=True, side="top"):
    parts.append(dict(ref=ref, sym=sym, value=value, fp=f"{P}:{fp}", lcsc=lcsc, block=block, pins=pins,
                      pcb=None, nc=set(nc), mpn=mpn, tht=False, bom=bom, stub={}, side=side))


# ------------------------------------------------------------------ catalogue (LCSC, JLC basic where possible)
R0402 = {"10k": "C25744", "47k": "C25792", "100k": "C25741", "33k": "C25779", "22k": "C25768",
         "2.2k": "C25879", "330R": "C25104", "22R": "C25092"}
R0805 = {"100k": "C149504", "33k": "C17633", "47k": "C17713"}     # 150 V parts for the 12 V side
CAPS = {  # key: (value text, LCSC, footprint)
    "100n": ("100nF 50V", "C307331", "C0402"), "1u": ("1uF 25V", "C52923", "C0402"),
    "10u": ("10uF 6.3V", "C15525", "C0402"), "22u": ("22uF 6.3V 0603", "C59461", "C0603"),
    "10n": ("10nF 50V", "C15195", "C0402"), "10n100": ("10nF 100V", "C527014", "C0402"),
    "12p": ("12pF C0G", "C1547", "C0402"), "4u7_50": ("4.7uF 50V", "C98192", "C0805"),
    "1p5": ("1.5pF C0G 0201", "C85897", "C0201"),
}


def res(ref, val, n1, n2, block, big=False):
    if big:
        part(ref, "Device:R", val + " 0805", "R0805", R0805[val], block, {"1": n1, "2": n2})
    else:
        part(ref, "Device:R", val, "R0402", R0402[val], block, {"1": n1, "2": n2})


def cap(ref, key, n1, n2, block):
    v, lc, fp = CAPS[key]
    part(ref, "Device:C", v, fp, lc, block, {"1": n1, "2": n2})


SOT23_6 = "SOT-23-6_L2.9-W1.6-P0.95-LS2.8-BR"
SOD523 = "SOD-523_L1.2-W0.8-LS1.6-RD"

# ====================================================================== 1. 12 V front end
# Survives without clamping: ISO 16750-2 unsuppressed load dump (~87 V, 400 ms) -> Q1 cut off,
# TVS D1 (Vbr 100 V) stays out. Fast ISO 7637-2 pulses -> D1 clips at <=146 V; every part on
# VBAT/VREV is rated >=150 V. Reverse battery -> D2 (1 kV) blocks. Cold crank to ~6 V -> runs.
B1 = "front"
part("D1", "Device:D_TVS", "SMAJ90CA", "SMA_L4.4-W2.6-LS5.0-BI", "C173496", B1,
     {"1": "VREV", "2": "GND"}, mpn="SMAJ90CA 400 W; after D2, so it only ever sees positive pulses")
cap("C1", "10n100", "VREV", "GND", B1)
part("D2", "Device:D", "S1MFL 1kV", "SOD-123FL_L2.8-W1.7-LS3.6-RD", "C604670", B1,
     {"1": "VREV", "2": "VBAT"}, mpn="S1MFL 1 A 1 kV (reverse battery / negative pulses)")
part("Q1", "Transistor_FET:AO3401A", "Si2325DS", "SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR-3", "C60773", B1,
     {"1": "Q1_G", "2": "VREV", "3": "VPROT"}, mpn="Vishay SI2325DS-T1-GE3, P-ch -150 V")
part("D3", "Device:D_Zener", "12V", SOD523, "C152487", B1, {"1": "VREV", "2": "Q1_G"},
     mpn="MM5Z12VT1G gate clamp")
res("R1", "100k", "Q1_G", "GND", B1, big=True)
part("Q2", "Transistor_BJT:Q_PNP_BEC", "MMBTA92", "SOT-23-3_L2.9-W1.6-P1.90-LS2.8-BR", "C82049", B1,
     {"1": "TRIP_B", "2": "VREV", "3": "Q1_G"}, mpn="MMBTA92LT1G PNP -300 V")
res("R2", "47k", "VREV", "TRIP_B", B1)
res("R3", "47k", "TRIP_B", "TRIP_Z", B1, big=True)
part("D4", "Device:D_Zener", "33V", SOD523, "C150084", B1, {"1": "TRIP_Z", "2": "GND"},
     mpn="MM5Z33VT1G (trip ~34 V)")
part("D5", "Device:D_TVS", "SMF33A", "SOD-123FL_L2.8-W1.8-LS3.7-RD-1", "C353288", B1,
     {"1": "VPROT", "2": "GND"}, mpn="SMF33A (Vbr >= 36.7 V, above the trip point)")
part("FB1", "Device:FerriteBead", "600R@100MHz 0.9A", "L0402-RD", "C160977", B1,
     {"1": "VPROT", "2": "VBUCK"}, mpn="Murata BLM15PX601SN1D")
cap("C2", "4u7_50", "VBUCK", "GND", B1)

# ====================================================================== 2. 3.3 V buck
B2 = "buck"
part("U1", f"{P}:LMR51606", "LMR51606YF", SOT23_6, "C22439294", B2,
     {"1": "BOOT", "2": "GND", "3": "FB", "4": "VBUCK", "5": "VBUCK", "6": "SW"},
     mpn="TI LMR51606YFDBVR 4-65 V 0.6 A 1.1 MHz")
cap("C3", "100n", "VBUCK", "GND", B2)
cap("C4", "100n", "BOOT", "SW", B2)
part("L1", "Device:L", "10uH 0.7A", "L1008", "C191565", B2, {"1": "SW", "2": "3V3"},
     mpn="Sunlord MLP2520S100MT0S1 (TI table: 8.2 uH at 1.1 MHz / 3.3 V)")
res("R4", "100k", "3V3", "FB", B2)
res("R5", "33k", "FB", "GND", B2)           # 0.8 V x (1 + 100/33) = 3.22 V
cap("C5", "22u", "3V3", "GND", B2)
cap("C6", "22u", "3V3", "GND", B2)

# ====================================================================== 3. ESP32-C3
B3 = "mcu"
u2 = {"1": "LNA_IN", "2": "VDD3P3", "3": "VDD3P3", "4": "BRAKE_S", "5": "NEUT_S", "6": "AUX_S",
      "7": "EN", "8": "R_S", "9": "GAR_LED", "10": "DASH_LED", "11": "3V3", "12": "WTX_S",
      "13": "WRX_S", "14": "MTX_S", "15": "L_S", "16": "MRX_S", "17": "3V3", "18": "VDD_SPI",
      "25": "USB_DM_S", "26": "USB_DP_S", "27": "ENCB_S", "28": "ENCA_S", "29": "XTAL_N",
      "30": "XTAL_P", "31": "3V3", "32": "3V3", "33": "GND"}
part("U2", f"{P}:ESP32-C3FH4X", "ESP32-C3FH4X", "TQFN-32_L5.0-W5.0-P0.50-TL-EP3.7", "C39731285", B3, u2,
     nc={"19", "20", "21", "22", "23", "24"}, mpn="Espressif ESP32-C3FH4X (4 MB flash, -40..105 C)")
part("L2", "Device:L", "2nH", "L0402-RD", "C98757", B3, {"1": "3V3", "2": "VDD3P3"},
     mpn="LC filter on VDD3P3 (Espressif checklist), 900 mA")
cap("C7", "10u", "VDD3P3", "GND", B3)
cap("C8", "100n", "VDD3P3", "GND", B3)
cap("C9", "10u", "3V3", "GND", B3)          # VDDA
cap("C10", "100n", "3V3", "GND", B3)        # VDDA
cap("C11", "100n", "3V3", "GND", B3)        # VDD3P3_RTC
cap("C12", "100n", "3V3", "GND", B3)        # VDD3P3_CPU
cap("C13", "1u", "VDD_SPI", "GND", B3)      # in-package flash supply
res("R6", "10k", "3V3", "EN", B3)
cap("C14", "1u", "EN", "GND", B3)
part("Y1", "Device:Crystal_GND24", "40MHz 10ppm 9pF", "CRYSTAL-SMD_4P-L2.0-W1.6-BL", "C7420784", B3,
     {"1": "XTAL_PL", "2": "GND", "3": "XTAL_N", "4": "GND"}, mpn="S201640M9PF10PPM 2016")
part("L3", "Device:L", "24nH", "L0402-RD", "C74301", B3, {"1": "XTAL_P", "2": "XTAL_PL"},
     mpn="XTAL_P series L (Espressif checklist)")
cap("C15", "12p", "XTAL_PL", "GND", B3)
cap("C16", "12p", "XTAL_N", "GND", B3)
res("R7", "22R", "USB_DM_S", "USB_DM", B3)
res("R8", "22R", "USB_DP_S", "USB_DP", B3)

# ====================================================================== 4. RF
B4 = "rf"
cap("C17", "1p5", "LNA_IN", "GND", B4)      # CLC match, values to tune on the first board
part("L4", "Device:L", "2.7nH 0201", "L0201", "C76751", B4, {"1": "LNA_IN", "2": "RF_ANT"},
     mpn="Murata MLG0603P2N7BTZ10")
cap("C18", "1p5", "RF_ANT", "GND", B4)
part("J1", f"{P}:IPEX", "IPEX/u.FL", "IPEX-SMD_3P-L2.6-W2.6-LS3.0_RF1200001R", "C47986640", B4,
     {"1": "RF_ANT", "2": "GND", "3": "GND"}, mpn="IPEX-1 (u.FL) -> bulkhead SMA on the enclosure")

# ====================================================================== 5. inputs
B5 = "in"
# Dry-contact switches to GND (levers, encoder A/B): 10k wetting pull-up at the pad, 10nF/100V ESD
# cap, 47k series into the GPIO (a wire shorted to +14.6 V injects < 0.25 mA).
for i, (pad, s) in enumerate((("L_IN", "L_S"), ("R_IN", "R_S"), ("ENCA_IN", "ENCA_S"), ("ENCB_IN", "ENCB_S"))):
    res(f"R{10 + 2 * i}", "10k", "3V3", pad, B5)
    cap(f"C{20 + i}", "10n100", pad, "GND", B5)
    res(f"R{11 + 2 * i}", "47k", pad, s, B5)
# AUX1-3 + encoder push on one ADC pin (GPIO2, a strap pin: idles high). Binary-ish ladder.
for i, (pad, rv) in enumerate((("AUX1_IN", "10k"), ("AUX2_IN", "22k"), ("AUX3_IN", "47k"), ("ENCSW_IN", "100k"))):
    cap(f"C{24 + i}", "10n100", pad, "GND", B5)
    res(f"R{18 + i}", rv, pad, "AUX_S", B5)
res("R22", "47k", "3V3", "AUX_S", B5)
cap("C28", "100n", "AUX_S", "GND", B5)
# 12 V level senses (brake light feed, neutral lamp wire): 33k/10k divider: 14.6 V -> 3.40 V (below the
# 3.22 V rail + diode drop, so nothing is injected); reads high above ~10.4 V (VIH = 0.75 x 3.22 V).
for i, (pad, s) in enumerate((("BRAKE_IN", "BRAKE_S"), ("NEUT_IN", "NEUT_S"))):
    res(f"R{23 + 2 * i}", "33k", pad, s, B5, big=True)
    res(f"R{24 + 2 * i}", "10k", s, "GND", B5)
    cap(f"C{29 + i}", "10n", s, "GND", B5)
part("U3", f"{P}:SRV05-4", "SRV05-4", SOT23_6, "C13612", B5,
     {"1": "BRAKE_S", "2": "GND", "3": "NEUT_S", "4": "L_S", "5": "3V3", "6": "R_S"})

# ====================================================================== 6. outputs
B6 = "out"
for i, (u, led, a, b) in enumerate((("U4", "GAR_LED", "GAR_A", "GAR_B"), ("U5", "DASH_LED", "DASH_A", "DASH_B"))):
    res(f"R{27 + i}", "330R", led, f"{led}_A", B6)
    part(u, f"{P}:CPC1017N", "CPC1017N", "SOP-4_L4.1-W3.8-P2.54-LS6.1-BL", "C81521", B6,
         {"1": f"{led}_A", "2": "GND", "3": a, "4": b}, mpn="IXYS CPC1017NTR PhotoMOS 60 V 100 mA, isolated")

# ====================================================================== 7. UARTs
B7 = "uart"
for i, (s, pad) in enumerate((("WTX_S", "WTX"), ("WRX_S", "WRX"), ("MTX_S", "MTX"), ("MRX_S", "MRX"))):
    res(f"R{29 + i}", "2.2k", s, pad, B7)
res("R33", "10k", "3V3", "MTX_S", B7)       # GPIO8 strap: high for download mode
part("U6", f"{P}:SRV05-4", "SRV05-4", SOT23_6, "C13612", B7,
     {"1": "WTX_S", "2": "GND", "3": "WRX_S", "4": "MTX_S", "5": "3V3", "6": "MRX_S"})

# ====================================================================== 8. wire pads + test pads (bottom)
B8 = "pads"
WIRES = ["VBAT", "GND", "GND", "GND", "L_IN", "R_IN", "AUX1_IN", "AUX2_IN", "AUX3_IN", "ENCA_IN", "ENCB_IN",
         "ENCSW_IN", "BRAKE_IN", "NEUT_IN", "GAR_A", "GAR_B", "DASH_A", "DASH_B", "WTX", "WRX", "MTX", "MRX"]
WIRE_LABEL = {"VBAT": "12V", "GND": "GND", "L_IN": "L", "R_IN": "R", "AUX1_IN": "A1", "AUX2_IN": "A2",
              "AUX3_IN": "A3", "ENCA_IN": "EA", "ENCB_IN": "EB", "ENCSW_IN": "ES", "BRAKE_IN": "BRK",
              "NEUT_IN": "NTR", "GAR_A": "G1", "GAR_B": "G2", "DASH_A": "D1", "DASH_B": "D2",
              "WTX": "WT", "WRX": "WR", "MTX": "MT", "MRX": "MR"}
for i, n in enumerate(WIRES):
    part(f"W{i + 1}", f"{P}:WIREPAD", WIRE_LABEL[n], "WIREPAD", "", B8, {"1": n}, bom=False, side="bottom")
TESTPADS = ["3V3", "GND", "EN", "L_S", "USB_DM", "USB_DP"]   # L_S = GPIO9 = BOOT
for i, n in enumerate(TESTPADS):
    part(f"TP{i + 1}", f"{P}:TESTPAD", n, "TESTPAD", "", B8, {"1": n}, bom=False, side="bottom")

flags = [("#FLG01", "GND"), ("#FLG02", "3V3")]

POWER_SYMBOLS = {"GND": "power:GND", "3V3": "power:+3V3"}
NETCLASSES = [  # (name, width mm, clearance mm, nets)
    ("HV", 0.4, 0.25, ["VBAT", "VREV", "VPROT", "VBUCK"]),
    ("Power", 0.3, 0.15, ["3V3", "SW", "VDD3P3"]),
    ("RF", 0.33, 0.15, ["LNA_IN", "RF_ANT"]),
    ("GNDNET", 0.3, 0.15, ["GND"]),
]
# JLC 4-layer (JLC04161H-7628): 0.1/0.1 mm min; we keep 0.12 mm. 0.2 mm via holes are standard.
JLC_RULES = dict(track=0.12, clearance=0.12, via=0.45, drill=0.2, edge=0.25, hole_to_hole=0.25, hole_clearance=0.2)


def pcb_net(n):
    return n if n in POWER_SYMBOLS else "/" + n


BLOCKS = {
    "front": "1. 12 V FRONT END (load dump / reverse battery / ISO 7637 pulses)",
    "buck": "2. 3.3 V BUCK (4-65 V in)",
    "mcu": "3. ESP32-C3FH4X (in-package 4 MB flash)",
    "rf": "4. RF MATCH + IPEX (u.FL) ANTENNA CONNECTOR",
    "in": "5. SWITCH / ENCODER / 12 V SENSE INPUTS",
    "out": "6. ISOLATED OUTPUTS (garage remote, dashcam event)",
    "uart": "7. UARTS (WLED controller, MeshCore radio)",
    "pads": "8. WIRE PADS + PROGRAMMING TEST PADS (bottom side)",
}
NOTES = {
    "front": ["VBAT must come from a fused circuit: fit a 1 A inline fuse at the harness tap (no fuse on a potted board).",
              "Q1 conducts normally (gate held by R1, clamped by D3). Above ~34 V on VREV, D4+R3 turn Q2 on,",
              "which shorts Q1 gate-source: the load dump is blocked, not absorbed. D2 (1 kV) blocks reverse",
              "battery and every negative pulse, so D1 (Vbr 100 V, after D2) only clips positive ISO 7637 spikes.",
              "D5 catches the trip delay. Deep cold crank (<~7 V) may reset the board (Q1 Vgs(th) up to -4.5 V)."],
    "buck": ["LMR51606YF: 4-65 V in, 1.1 MHz FPWM, EN tied to VIN. VOUT = 0.8 x (1 + R4/R5) = 3.22 V."],
    "mcu": ["Strap pins: GPIO9 = left lever (hold it at power-up = USB download mode), GPIO8 = mesh TX",
            "(pulled up), GPIO2 = AUX ladder node (pulled up). USB on test pads only; OTA updates after potting.",
            "GPIO map: 0 brake, 1 neutral, 2 AUX ladder (ADC), 3 R lever, 4 garage, 5 dashcam, 6/7 WLED TX/RX,",
            "8/10 mesh TX/RX, 9 L lever, 18/19 USB, 20/21 encoder B/A."],
    "rf": ["Resin detunes PCB antennas, so the antenna is external via IPEX. 50 ohm CPWG on L1 over the L2 GND plane.",
           "C17/L4/C18 are Espressif's starting values; tune on the first board (S11 -> 35+j0 at the chip)."],
    "in": ["Levers / encoder A,B: switch to GND. AUX1-3 + encoder push: one ADC pin, 10k/22k/47k/100k ladder.",
           "Brake / neutral: 12 V lamp feeds via 33k/10k (high above ~10.4 V; 14.6 V -> 3.4 V). U3 clamps the 12 V senses and levers."],
    "out": ["PhotoMOS contacts are isolated: wire them across the garage-remote button and the dashcam event button.",
            "60 V / 100 mA max. GPIO4/5 have no power-up glitches, so outputs stay off through reset."],
    "uart": ["2.2k series on every line (wire shorted to 14.6 V -> < 5 mA into U6). 3.3 V logic, 115200 baud."],
    "pads": ["All wires solder to bottom-side SMD pads; the potting compound is the strain relief.",
             "Test pads: 3V3, GND, EN, BOOT(GPIO9), USB D-/D+ for the first flash before potting."],
}


# ------------------------------------------------------------------ schematic layout (A2 sheet, mm)
TITLE = "Moto-keeb lever controller: ESP32-C3, automotive 12 V, potted"
SUBTITLE = "Levers/aux/encoder/brake/neutral in; garage + dashcam PhotoMOS out; UART to WLED + MeshCore"
DATE, REV = "2026-12-01", "A"
SCH_REGIONS = {
    "front": (15, 15, 225, 140), "buck": (230, 15, 380, 140), "rf": (385, 15, 580, 140),
    "mcu": (15, 145, 300, 290), "out": (305, 145, 440, 215), "uart": (445, 145, 580, 215),
    "pads": (305, 220, 580, 365), "in": (15, 295, 300, 405),
}
FLAG_REGION = "buck"
