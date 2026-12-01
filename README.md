# moto-keeb

Hidden handlebar switches for a motorcycle. They drive the lights (through a WLED controller),
open the garage door, trigger the dashcam's emergency recording, and later will send MeshCore status messages.

## What's here

| Path | What it is |
|---|---|
| `hardware/ctl-revA/` | **The controller PCB, rev A.** ESP32-C3 soldered directly to the board, 26 × 22 mm, 4 layers, automotive 12 V front end, built to be fully potted. KiCad project, generator scripts, JLC fab files (`fab/`), schematic and renders (`docs/`). Start with its [README](hardware/ctl-revA/README.md). |
| `esp32/` | Firmware core in portable C++: QMK-style gesture engine (tap / double / triple / hold / tap-hold / chords), bindings, relay safety, WLED JSON commands, app logic. `make test` runs about 96k host-side checks. `src/` holds the PlatformIO firmware (currently set up for an ESP32-S3 dev board). |
| `firmware/code.py` | Early bench prototype: CircuitPython on the RP2040 Pico (6-key matrix + encoder). |
| `map_buttons.py`, `map_encoder.py`, `push.py`, `watch.py` | Bench tools for the Pico: find the button matrix and encoder wiring, push files over the REPL, watch the serial port. Results are in `button_map.json` and `encoder_raw.json`. |
| `pog-backup/` | The Pico's original Pog/KMK files, kept for reference. |
| `env.sh` | Puts the user-space toolchains on PATH (the toolchains themselves aren't in git). |

## Behaviour (defaults, all remappable)

- **Right lever:** tap = all lights on/off; hold = all lights on while held; **tap-then-hold = garage door**.
- **Left lever:** tap = underglow on/off; hold = underglow on while held; tap-then-hold = white flash-to-pass.
- **Left held + right lever:** colour next/previous, save a favourite (in neutral only), brightness ramp, long hold = menu (in neutral only).
- **Right held + left lever:** presets, effects.
- **Brake lever pulled 3 times within 1.5 s** = dashcam emergency-recording pulse.

## Status

- PCB rev A designed and checked (ERC/DRC clean, every part in stock). **It hasn't been built yet.** See "Things to check before ordering" in the board README.
- The firmware still targets the ESP32-S3 dev board. Porting it to the rev A board (ESP32-C3 pin map, AUX ADC ladder) is the next step.
- The WLED link (UART JSON to an ESP32-C3 running WLED) needs a bench test on the actual C3.
