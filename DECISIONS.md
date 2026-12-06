# Decisions: moto-keeb

What was decided and why. Newest decisions are at the bottom of each section.

## Product

| Decision | Why |
|---|---|
| Hidden push-forward lever switches act as a "keyboard": tap / double / triple / hold / tap-hold / chords | Scotty wants QMK-style mod-tap behaviour from 2 levers |
| **Right lever:** tap = all lights, hold = momentary, **tap-then-hold = garage door** | Scotty's mapping; a plain hold must never open the garage |
| **Left lever:** underglow; tap-hold = flash-to-pass | Scotty liked the momentary flash |
| **Brake pulled 3× within 1.5 s** = dashcam emergency-record pulse | Scotty's request; it fires on the 3rd pull |
| Menus and favourite-saving only in neutral; the encoder lives under the seat, settings only | Rider safety |
| 3 spare hidden buttons (AUX1–3), unassigned for now | Future use |
| Lighting runs on a separate ESP32-C3 with WLED, **wired** to this controller (UART JSON) | Scotty chose wired over WiFi |
| A settings web UI hosted on the controller, with no external/CDN dependencies | Scotty's request |

## Hardware platform

| Decision | Why |
|---|---|
| Moved from RP2040 + QMK/Vial to ESP32 | QMK doesn't run on ESP32; WiFi is needed for the web UI. The gesture engine is custom (QMK-inspired). |
| **ESP32-C3FH4X chip-down** (not a module, not an RP2040 or nRF52) | Smallest WiFi MCU in stock. The ESP8685 is discontinued. FH4X = the recommended revision, −40…105 °C. |
| External antenna on u.FL | Potting resin detunes PCB antennas |
| 4 layers, parts top only, **flying-lead SMD wire pads on the bottom**, 26 × 22 mm (28 × 24 since 2026-12-04, see below) | "As small as physically possible". Potting is the strain relief. |
| **12 V front end blocks the load dump** (100 V+ P-FET cut-off at about 34 V), instead of a big clamping TVS | Survives ISO 16750-2 87 V without a 10 × 15 mm SM8S |
| No fuse on the board | It can't be replaced once potted. **Use a 1 A inline fuse at the harness tap.** |
| PhotoMOS (CPC1017N) for the garage and dashcam contacts | Isolated dry contacts, no coil, potting-friendly. Rated 85 °C (accepted). |
| LMR51606 65 V buck, FPWM 1.1 MHz | Tiny SOT-23-6, survives VPROT up to the trip point |

## Design review (2026-12-02)

| Decision | Why |
|---|---|
| Brake/neutral divider 27k → **33k** | 14.6 V gave 3.95 V on a 3.22 V GPIO; now 3.40 V |
| Input TVS D1 and C1 moved **after** the 1 kV reverse diode | Negative ISO 7637 pulses overloaded D1 (4.5 A against 2.7 A) |
| Buck inductor 4.7 µH → **10 µH** (same footprint) | TI recommends 8.2 µH; avoids ripple and cold-crank sub-harmonics |
| One via size (0.45 / 0.2 mm) | Freerouting made thin-annular vias on the HV class |
| No silkscreen designators; an assembly drawing (`docs/assembly_top.pdf`) instead | Only 12 of 81 fit on the board |
| Accepted: the board may reset during a very deep cold crank (< ~7 V) | Si2325DS Vgs(th) is up to −4.5 V; no affordable 150 V FET with a lower threshold |

## Re-route without vias in pads (2026-12-04)

| Decision | Why |
|---|---|
| **Hard build gate:** a router seed only counts as clean with 0 DRC violations, 0 unconnected and **0 vias touching a component pad** (`check_vias_in_pads.py` from the `pcb-design-check` skill) | An open via in a pad wicks solder out of the joint; JLC calls it "a major manufacturing defect". KiCad DRC doesn't flag a same-net via. The 26 × 22 board had 66 |
| Freerouting runs with `--router.autorouter.via_in_pad=false --router.autorouter.via_touching_pad=false` | Freerouting 2.6 ignores the DSN `via_at_smd off` setting |
| Only allowed vias in a pad: U2's 5 exposed-pad thermal vias, tented on the bottom | Standard QFN land pattern (JLC QFN guide, TI SLMA002H) |
| U2 gets a 0.6 mm keep-clear ring during placement | Its 0.5 mm-pitch pins need room to step out to a via |
| **Board 26 × 22 → 28 × 24 mm**, grown 1 mm per side per attempt. **Approved by Scotty (2026-12-06)** | Scotty: let it grow, never more than 2 mm per attempt. 26 × 22 wouldn't place with the ring, 27 × 23 left 5 unrouted, 28 × 24 is clean (seed 7) |

## Repo and working rules

| Decision | Why |
|---|---|
| Commit author `Scotty <noreply@localhost>` | Scotty's choice |
| Keep `pog-backup/` and the raw EasyEDA STEP models in the repo | Scotty may want them later; `fix_steps.py` needs the raw models |
| `WHAT-IS-THIS.md` (friend explainer) stays **out** of the repo | Scotty's instruction (`.git/info/exclude`) |
| The board is generated from `hardware/ctl-revA/tools/design.py`; rebuild with `tools/build.sh` | One source of truth |
| moto-ultra (WLED-Mobos) is reviewed by a **new session**, using `~/HANDOVER_moto-ultra_review.md` | Smaller context window, to save tokens |
| Replies short, ending with a numbered "Needs your answer" block | Scotty gets overwhelmed by long text |
