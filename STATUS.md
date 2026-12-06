# Status: moto-keeb (as of 2026-12-04)

| Part | Where | State |
|---|---|---|
| **Controller PCB, rev A** | `hardware/ctl-revA/` | **Designed and reviewed, not ordered.** ESP32-C3, 28 × 24 mm, 4 layers. Re-routed 2026-12-04 with no vias in component pads; Scotty approved the 28 × 24 size (2026-12-06). DRC 0, ERC 0/0, netlist 57/57. JLC fab files in `fab/`. |
| Design review | `hardware/DESIGN_REVIEW_2026-12-02.md` | Done. All moto-keeb findings fixed (see DECISIONS.md). |
| Firmware core (gesture engine, bindings, relays, WLED commands) | `esp32/core/` | Written and tested on the host (`make test`, about 96k checks pass). |
| Firmware for the board | `esp32/src/` | **Still targets an ESP32-S3 dev board.** It needs porting to the rev A board: C3 pin map and AUX ADC-ladder decode. **On hold (Scotty).** |
| WLED link (UART JSON to the ESP32-C3 running WLED) | | **Not tested.** WLED serial on the C3 is unverified. **Waiting for Scotty to connect a C3.** |
| MeshCore "on my way home" message | | Stub only (`MeshStatus` action). |
| RP2040 / Pog prototype | `firmware/`, `map_*.py`, `pog-backup/` | Retired; kept for reference. |

## Next steps

1. **Bench test the WLED UART link** on Scotty's ESP32-C3, when he connects it.
2. **Port the firmware** to the rev A board, when Scotty says go.
3. **Before ordering the PCB**, check on the first board (details in the review, §5):
   - the overvoltage trip point (32–36 V);
   - cold-crank behaviour;
   - RF match tuning;
   - potted thermal soak.
4. Fit a **1 A inline fuse** at the harness tap. There is no fuse on the potted board.

## Waiting on Scotty

- Connect the ESP32-C3 for the WLED link test.
- Go-ahead to port the firmware.
- Go-ahead to order the PCB.
