# Change log: moto-keeb

## 2026-12-04
- Added STATUS.md, DECISIONS.md and CHANGE-LOG.md.

## 2026-12-02: design review
- **Readable schematic.**
  - Values sit under parts; longer stubs; power symbols kept clear of labels.
  - Added an assembly drawing (`docs/assembly_top.pdf`).
  - Added the silkscreen tools `silk_refs.py` / `silk_drc_fix.py` (also used on WLED-Mobos moto-4L).
- **Electrical fixes, then re-placed and re-routed** (DRC 0, ERC 0/0, netlist 57/57):
  - brake/neutral divider 33k;
  - input TVS and C1 moved after the 1 kV diode;
  - buck inductor 10 µH;
  - one via size.
- **Review report:** `hardware/DESIGN_REVIEW_2026-12-02.md`. It covers ctl-revA and WLED-Mobos moto-4L, with
  datasheet links and calculations.
- **Docs:** copper layer images (`docs/layers/`) and a layers PDF; stale renders removed.

## 2026-12-01: rev A PCB
- **ctl-revA board:** ESP32-C3 chip-down, 26 × 22 mm, 4 layers, automotive 12 V front end. Generated from
  `tools/design.py` with KiCad 9 + Freerouting. JLC fab files.
- **README:** a top-level README.
- **3D:**
  - STEP assembly plus colour-preserving STEP alignment.
  - Shareable renders: assembled, bare top, bare bottom.
- **Repo fix:** the generator scripts had been excluded by `.gitignore` by mistake; now added.

## 2026-11-17: ESP32 firmware core
- **Firmware core:** QMK-style gesture engine, bindings, relay safety, WLED JSON builder and app dispatcher,
  with host tests.
- **Firmware skeleton:** ESP32-S3 PlatformIO build.
- **RP2040 bench tools:** button-matrix and encoder mappers, REPL push/watch; Pog backup.

## 2026-11-15 to 2026-11-16: RP2040 prototype (before the repo)
- **Toolchain:** user-space QMK/Vial toolchain (unused in the end).
- **Pico mapping:** mapped the Pico's 2 × 3 matrix and encoder.
- **Prototype firmware:** CircuitPython firmware for it.
