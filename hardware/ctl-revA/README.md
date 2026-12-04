# Moto-keeb lever controller: rev A

A potted, automotive-hardened controller for the motorcycle lever switches. It's built on an
ESP32-C3 soldered directly to the board. **28 × 24 mm, 4 layers, all components on top, all wires
soldered to the bottom.**

Hardening follows the WLED-Mobos `indoor-revA/README.md` "Phase 2: potted automotive" section.
The generator pipeline is adapted from that repo.

| | |
|---|---|
| MCU | ESP32-C3FH4X (QFN-32 5×5, 4 MB flash in the package, −40…105 °C). It hosts the web UI over WiFi. |
| Antenna | IPEX/u.FL to an external antenna, because resin detunes PCB antennas. CLC match (1.5 pF / 2.7 nH / 1.5 pF) to tune. |
| Input | 12 V bike supply, **1 A inline fuse at the harness tap**. There is no fuse on the board because it can't be replaced once potted. |
| Inputs | L/R lever, encoder A/B, AUX1-3 + encoder push (on one ADC ladder), brake-light and neutral-lamp 12 V senses |
| Outputs | 2 isolated PhotoMOS contacts (CPC1017N, 60 V / 100 mA) for the garage-remote button and the dashcam event button |
| Links | UART to the WLED ESP32-C3, and UART to the MeshCore radio (3.3 V, 2.2 k series, clamped) |

## 12 V front end

- **Load dump (ISO 16750-2, about 87 V for 400 ms) is blocked, not absorbed.** Q1 (Si2325DS, P-FET rated 150 V)
  is switched off by Q2 (MMBTA92, PNP rated 300 V), triggered through a 33 V Zener, once VREV rises above about 34 V.
  The TVS D1 (SMAJ90CA, breakdown 100 V) stays off during a load dump, so no large clamp part is needed.
- **ISO 7637-2 fast pulses:** D1 clips them at 146 V or less. Every part on VBAT/VREV is rated 150 V or higher. D5 (SMF33A) catches the trip delay.
- **Reverse battery and negative pulses:** blocked by D2 (S1MFL, 1 kV).
- **Cold crank to about 6 V:** the board keeps running. The diode drops about 0.85 V and the FET about 0.4 V, which leaves more than the LMR51606's 4 V minimum.
- **3.3 V supply:** LMR51606YF buck (4–65 V in, 0.6 A, 1.1 MHz), with an input ferrite filter (BLM15PX601).

## GPIO map

| GPIO | Use | GPIO | Use |
|---|---|---|---|
| 0 | brake sense | 8 | mesh TX (strap pin, pulled up) |
| 1 | neutral sense | 9 | **left lever (strap pin): hold it at power-up for USB download mode** |
| 2 | AUX ladder ADC (strap pin, pulled up) | 10 | mesh RX |
| 3 | right lever | 18/19 | USB D−/D+ (test pads) |
| 4 | garage PhotoMOS | 20 | encoder B |
| 5 | dashcam PhotoMOS | 21 | encoder A |
| 6/7 | WLED TX/RX | | |

GPIO4/5 have no power-up glitches, so the relay outputs stay off through every reset.
The AUX ladder resistors are 10 k / 22 k / 47 k / 100 k for AUX1, AUX2, AUX3 and the encoder push, with a 47 k pull-up.

## Wire pads (bottom, labelled)

`12V GND BRK NTR L R GND EA EB` along one long edge, `G1 G2 D1 D2` (garage, dashcam) on one short edge,
`GND WT WR MT MR` along the other long edge, and `A1 A2 A3 ES` on the other short edge. The programming
pads are `3V3 G EN / D+ D- BT`. Flash over USB on these pads before potting; update over the air after.

## Verification (as generated)

- ERC 0 errors, 0 warnings. KiCad's netlist matches `tools/design.py` net for net (57 nets).
- DRC with schematic parity: 0 violations, 0 unconnected pads, 0 footprint errors (JLC 4-layer rules:
  0.12/0.12 mm, 0.45/0.2 mm vias).
- Every LCSC part number was checked for stock on 2026-12-01. Datasheet pinouts were checked for U1, U2, the strap pins and the RF/crystal guidance.
- **No vias in component pads** (checked by `~/.claude/skills/pcb-design-check/scripts/check_vias_in_pads.py`,
  a build gate). The only vias inside a pad are U2's 5 exposed-pad thermal vias, tented on the bottom.
- **Size: 28 × 24 mm** (2026-12-04 re-route). The 26 × 22 board relied on 66 vias inside pads. Without them,
  U2's 0.5 mm-pitch pins need a 0.6 mm fan-out ring, and the board grew in 1 mm steps: 26 × 22 wouldn't
  place, 27 × 23 left 5 connections unrouted (2 seeds), and 28 × 24 routed clean with router seed 7.

## Things to check before ordering

- **The trip point and the cut-off circuit are calculated, not bench-tested.** On the first board, use a bench
  supply up to 40 V to confirm that Q1 opens at about 34 V and recloses when the voltage drops.
- **RF match values are Espressif's starting points.** Tune C17/L4/C18 on the first board, or at least check the RSSI.
- **The PhotoMOS (CPC1017N) and IPEX connector are rated to 85 °C,** not 105 °C. I found no affordable alternatives.
- No spread-spectrum switcher was available in this size and voltage class, so EMI relies on the input ferrite and the solid GND plane.
- **JLC stackup:** order 4-layer JLC04161H-7628 (impedance-controlled is optional). The RF line is 0.33 mm CPWG on L1 over L2.
- **Brake/neutral sensing assumes a switched +12 V lamp feed.** Ground-switched lamps read high when off. Check your bike's wiring.

## 3D model and pictures

| Assembled | Bare board, top | Bare board, bottom (wire pads) |
|---|---|---|
| ![assembled](docs/pcb_3d.png) | ![bare top](docs/pcb_3d_bare_top.png) | ![bare bottom](docs/pcb_3d_bare_bottom.png) |

**Copper layers** (top view, 2026-12-02 build):

| 1. Top copper | 2. Inner 1 (GND plane) | 3. Inner 2 (3V3 fill + signals) | 4. Bottom (wire pads, seen from the top) |
|---|---|---|---|
| ![top](docs/layers/1_top_copper.png) | ![in1](docs/layers/2_inner1_gnd.png) | ![in2](docs/layers/3_inner2_3v3_and_signals.png) | ![bottom](docs/layers/4_bottom_wire_pads.png) |

All four layers are also in `docs/pcb_layers.pdf`. `docs/assembly_top.pdf` shows every part with its designator.

`docs/moto_ctl_3D_assembly.step` is the full assembly: board, mask, silk and all 81 parts, 28 × 24 × 3.9 mm.
Use it to design the potting enclosure. Leave room for the wire bundle on the bottom and the u.FL plug on top
(about 2.5 mm mated).

**Visually improved colour model (2026-12-01):** the part models now keep their own colours
(`tools/fix_steps.py` wraps each aligned EasyEDA model instead of rewriting it). The pictures above come from
`tools/step_preview.py`: package bodies grey, leads silver, passives tan, gold pads, green mask, white silkscreen.
Most part colours are inferred from size, because KiCad's STEP export carries only a few of them. KiCad's own
`pcb render` can't load part models in the user-space install on the build VM, which is why the renders come
from the STEP.

## Regenerating

`tools/build.sh` runs the whole flow (needs `~/eda`). Board size comes from `BOARD_W`/`BOARD_H`
(default 28 × 24). If no router seed is clean it grows 1 mm per side per attempt (`GROW_STEPS`, `SEEDS`).
A seed only counts as clean with 0 DRC violations, 0 unconnected and 0 vias in component pads.
