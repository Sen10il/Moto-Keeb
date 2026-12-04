# Design review: moto-keeb ctl-revA and WLED-Mobos moto-4L (2026-12-02)

> **2026-12-04 second pass on moto-4L: see §7.** It found 5 ACTION items (thermal margin and layout). Scotty
> approved the fixes the same day; they are applied, re-routed and verified (§7.8). moto-4L is order-ready
> pending Scotty's own review and the JLC bottom-rotation check.

**Scope:**
- **moto-keeb ctl-revA:** `hardware/ctl-revA`. ESP32-C3 lever controller, 26 × 22 mm at review (28 × 24 mm since the 2026-12-04 re-route, §8), 4 layers.
- **WLED-Mobos moto-4L:** WS2815 strip controller with an ESP32-WROOM-32UE, 45 × 62 mm, 4 layers, double-sided.

Both boards are potted motorcycle electronics. The hardening target is the WLED-Mobos "Phase 2" list:
- load dump
- reverse battery
- cold crank
- ISO 7637-2 pulses
- automotive-grade parts
- no electrolytic capacitors

**Method:**
1. **Visual checks** of the schematics, silkscreen and assembly drawings.
2. **Tool checks:** KiCad ERC and DRC, the latter with schematic parity, plus a net-for-net netlist comparison against the generator source (`design.py`).
3. **Electrical review:**
   - Every circuit block was checked against its datasheet. Datasheets were downloaded from LCSC and the key numbers were read out of the PDFs.
   - The calculations are shown below.
   - Each claim has a link so you can check it yourself.

**Verdict key:**
- **OK** = verified against the datasheet.
- **FIXED** = a problem found and corrected in this review.
- **ACTION** = a problem found; a fix is recommended but needs a layout change or bench work.
- **NOTE** = a limitation to know about.

---

## 1. Summary

| # | Board | Finding | Verdict |
|---|---|---|---|
| K1 | moto-keeb | Brake/neutral divider (27k/10k) put 3.95 V on a 3.22 V GPIO at 14.6 V | **FIXED**: 33k/10k → 3.40 V |
| K2 | moto-keeb | Input TVS D1 sat *before* the 1 kV reverse diode, so it had to absorb negative ISO 7637 pulses (about 4.5 A at −150 V / 10 Ω against a 2.7 A rating). C1 (100 V) saw −150 V | **FIXED**: D1 and C1 moved after D2, so negative pulses never reach them |
| K3 | moto-keeb | Buck inductor 4.7 µH is below TI's recommended 8.2 µH. Large ripple, and sub-harmonic risk above 50 % duty (cold crank) | **FIXED**: 10 µH (same 1008 footprint) |
| K4 | moto-keeb | Buck minimum on-time near the 34 V trip | **OK**: frequency foldback starts at 36.6 V, above the trip point |
| K5 | moto-keeb | Q1 (Si2325DS) Vgs(th) can be as high as −4.5 V, so a worst-case part may not turn on fully during a deep cold crank (< ~7 V) | **NOTE**: survives, may reset during cranking |
| K6 | moto-keeb | Output capacitors after DC bias | **OK** |
| W1 | moto-4L | Input TVS SMDJ24CA breaks down at 26.7 V, *below* a suppressed load dump (35 V), so it would try to absorb the dump energy (tens of joules) and fail | **FIXED**: SMDJ33CA (Vbr ≥ 36.7 V, clamp 53.3 V, same footprint) |
| W2 | moto-4L | Unsuppressed load dump (87 V, 400 ms) | **NOTE**: needs the bike's regulator/rectifier to suppress it. What it would take otherwise is in §3.1 |
| W3 | moto-4L | 12 V strip buck: output capacitors lose about 60 % at 12 V. Still stable (crossover about 16 kHz, phase margin about 80°), but a full 3.5 A load step gives about ±1 V | **FIXED** (Scotty approved): compensation retuned, R6 24k / C9 4.7 nF / C10 39 pF (§3.3) |
| W4 | moto-4L | NCV8402 outputs are driven from a 3.3 V GPIO. Vgs(th) is up to 2.2 V (about 2.6 V at −40 °C), and Rds(on) is only specified at 5 V and 10 V | **FIXED** (Scotty approved): 5 V gate drive through 74AHCT1G125 (U9/U10) |
| W5 | moto-4L | "±40 V tolerant" inputs are really ±24 V continuous (SZNUP2105L), with ±40 V transients only | **FIXED** (documentation) |
| W6 | moto-4L | Strip rail below about 13 V input: the buck is in dropout, so the strips get about Vin − 1 V | **NOTE** (accepted: strips just dim a little) |

---

## 2. moto-keeb ctl-revA

### 2.1 12 V front end (D1, D2, Q1, Q2, D3, D4, D5, R1–R3)

How it works: D2 (1 kV) blocks reverse battery. Q1 (P-FET, 150 V) passes VREV to VPROT. Q2 (PNP, 300 V) plus a 33 V Zener turns Q1 off above about 34 V, so the load dump is *blocked*, not absorbed. D1 (SMAJ90CA) clips fast positive spikes. D5 (SMF33A) catches the trip delay.

| Check | Numbers | Source | Verdict |
|---|---|---|---|
| Reverse battery, −14 V | D2 S1MFL VRRM = 1000 V, IR ≤ 1 µA | [S1MFL, C604670](https://www.lcsc.com/product-detail/C604670.html) | OK |
| ISO 7637 pulse 1 (−150 V, Ri = 10 Ω, 2 ms) | Before: D1 bidirectional at VBAT, breakdown about 105 V, so (150 − 105) / 10 = **4.5 A > 2.7 A Ipp**. After the fix it is blocked by D2 (1 kV); D1/C1 see nothing | [SMAJ90CA, C173496](https://www.lcsc.com/product-detail/C173496.html): Vbr 100–111 V, Vc 146 V at 2.7 A, 400 W 10/1000 µs | **FIXED** (K2) |
| ISO 7637 pulse 2a (+112 V, 2 Ω, 50 µs) | Source open-circuit is 112 V, so D1 sees at most 112 V at (112 − 100) / 2 ≤ 6 A for 50 µs. That is well inside SMA short-pulse capability. Everything on VREV is rated ≥ 150 V | as above; [Si2325DS, C60773](https://www.lcsc.com/product-detail/C60773.html) VDS −150 V; [MMBTA92, C82049](https://www.lcsc.com/product-detail/C82049.html) VCEO −300 V | OK |
| Pulses 3a/3b (±150–220 V, 50 Ω, 100 ns) | ≤ 4 A for 100 ns ≈ 0.4 µC. Negative pulses are blocked by D2; positive pulses are clipped by D1 | | OK |
| Unsuppressed load dump (ISO 16750-2 test A, 87 V, 400 ms) | D1 Vbr ≥ 100 V, so it never conducts. Q2 trips at Vz(31–35 V) + VBE + I·R2 ≈ 32–36.3 V. Dissipation at 87 V: R1 100k 0805 = 76 mW (125 mW part, 150 V rating); R3 47k 0805 = (87 − 33.7)² / 47k = 60 mW; D4 = 33 V × 1.1 mA = 37 mW; Q1 VDS = 87 V < 150 V | [MM5Z33V, C150084](https://www.lcsc.com/product-detail/C150084.html) Vz 31–35 V | OK (blocked) |
| Trip vs D5 | Worst-case trip 36.3 V < SMF33A Vbr(min) 36.7 V, so D5 doesn't conduct before the trip. LMR51606 VIN abs max 70 V > D5 clamp 53.3 V | [SMF33A, C353288](https://www.lcsc.com/product-detail/C353288.html) | OK (tight) |
| Trip speed | Base current about 1.6 mA × hFE ≥ 25 → about 40 mA to discharge Q1's gate (Qg 7.7 nC) → about 0.2 µs, faster than the 1 µs rise of pulse 2a | Si2325DS Qg; MMBTA92 hFE ≥ 25 | OK |
| Gate clamp | D3 12 V keeps Vgs within Si2325DS's ±20 V | [MM5Z12V, C152487](https://www.lcsc.com/product-detail/C152487.html) | OK |
| Jump start (24 V, 60 s) | Below the trip point, so the board runs | | OK |
| Cold crank to about 6 V | VREV = 6 − 0.85 (D2) ≈ 5.15 V = −Vgs. Si2325DS Vgs(th) is −2.5 to **−4.5 V**, with RDS(on) only specified at −6 V and −10 V (1.3 Ω / 1.2 Ω). A typical part runs; a worst-case part may sag below the buck's 4 V UVLO | Si2325DS datasheet | **NOTE** (K5): survives, may reset while cranking |
| Fuse | None on board (potted). **Fit a 1 A inline fuse at the harness tap.** | | NOTE |

### 2.2 3.3 V buck (U1 LMR51606YF, 1.1 MHz FPWM)

| Check | Numbers | Source | Verdict |
|---|---|---|---|
| VIN range | 4–65 V operating, 70 V abs max. VPROT ≤ 36.7 V | [LMR51606 datasheet (TI)](https://www.ti.com/lit/ds/symlink/lmr51606.pdf) | OK |
| Output voltage | VREF 0.8 V × (1 + 100k/33k) = **3.22 V** (ESP32-C3 needs 3.0–3.6 V) | same | OK |
| Minimum on-time | tON(min) 80 ns. Foldback starts at VIN = VOUT / (fSW·tON) = 3.22 / (1.1 MHz × 80 ns) = **36.6 V**, above the trip. Above that the datasheet's "frequency foldback" keeps regulating | §7.3.4 | OK (K4) |
| Inductor | TI Table 8-1 (1.1 MHz, 3.3 V): **8.2 µH**. Was 4.7 µH: ripple 0.49 A at 14.6 V (82 % of 0.6 A), with more slope-compensation demand at duty > 0.5 (cold crank). Now **10 µH** (MLP2520S100MT0S1, 0.7 A, 0.28 Ω): ripple (14.6 − 3.22) × 3.22 / (14.6 × 1.1 M × 10 µ) = **0.23 A**. Peak ≈ 0.38 A (ESP32-C3 TX peak + I/O) + 0.11 = 0.49 A < 0.7 A rating and < 0.8 A minimum high-side current limit | Table 8-1; [MLP2520S100MT0S1, C191565](https://www.lcsc.com/product-detail/C191565.html) | **FIXED** (K3) |
| Output capacitors | 2 × 22 µF 6.3 V X5R 0603. At 3.2 V DC bias expect about −50 % → about 20 µF effective, against TI's 10 µF. Ripple ΔI / (8 f C) ≈ 1.3 mV | Table 8-1; [CL10A226MQ8NRNC, C59461](https://www.lcsc.com/product-detail/C59461.html) | OK (K6) |
| Input capacitors | 4.7 µF 50 V 0805 X5R (about 2.8 µF at 14 V) + 100 nF. TI example uses 2.2 µF | [CL21A475KBQNNNE, C98192](https://www.lcsc.com/product-detail/C98192.html) | OK |
| EMI | No spread spectrum in this class. BLM15PX601SN1 ferrite (0.9 A, 0.23 Ω) plus ceramics form a π-filter | [BLM15PX601SN1D, C160977](https://www.lcsc.com/product-detail/C160977.html) | NOTE |

### 2.3 ESP32-C3FH4X

| Check | Numbers | Source | Verdict |
|---|---|---|---|
| Strap pins | GPIO9 = left lever (pulled up; pressed at power-on = download mode, which is intended). GPIO8 = mesh TX, 10k pull-up (must be high for download). GPIO2 = ladder node, 47k pull-up (Espressif: pull up) | [ESP32-C3 datasheet](https://www.espressif.com/sites/default/files/documentation/esp32-c3_datasheet_en.pdf) Table 3-3 | OK |
| Power-up glitches | Relay drives on GPIO4/5 (no glitch). GPIO18's 50 µs high glitch is on USB only | Table 2-2 | OK |
| EN / crystal / RF / decoupling | 10k/1 µF EN; 40 MHz ±10 ppm 9 pF with 12 pF caps (CL = 6 + about 3 pF stray); 24 nH on XTAL_P; CLC match 1.5 pF / 2.7 nH / 1.5 pF; LC on VDD3P3; 1 µF on VDD_SPI | [Espressif schematic checklist](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32c3/schematic-checklist.html) | OK (RF match to tune) |
| Input logic | VIH = 0.75 × VDD = 2.42 V. Brake/neutral divider now 33k/10k: 14.6 V → **3.40 V**, which stays below the 3.22 V rail + diode drop (no injection). Switches high above 10.4 V | Table 5-4 | **FIXED** (K1) |
| ADC ladder (AUX1–3 + encoder push) | ATTEN3 range 0–2500 mV ±35 mV. Levels 0.57 / 1.02 / 1.61 / 2.19 V; closest pair (AUX1+AUX2 = 0.41 V) is 155 mV away, more than 4× the error | Table 5-6 | OK |

### 2.4 Inputs, outputs, UARTs

| Check | Numbers | Source | Verdict |
|---|---|---|---|
| Lever/encoder inputs | 10k wetting pull-up, 10 nF/100 V ESD cap, 47k series. A wire shorted to 14.6 V injects (14.6 − 3.6) / 47k = 0.23 mA, clamped by U3 | [SRV05-4, C13612](https://www.lcsc.com/product-detail/C13612.html) | OK |
| PhotoMOS outputs | CPC1017N needs ≤ 1 mA LED current to operate (50 mA max); we drive (3.22 − 1.2) / 330 = 6.1 mA. Contacts 60 V / 100 mA, 16 Ω. Rated −40 to +85 °C (see NOTE) | [CPC1017N, C81521](https://www.lcsc.com/product-detail/C81521.html) | OK |
| UARTs | 2.2k series: a 14.6 V short gives about 5 mA into U6's steering diodes. 115200 baud with about 100 pF cable: τ = 0.2 µs ≪ 8.7 µs bit time | SRV05-4 | OK |

---

## 3. WLED-Mobos moto-4L

### 3.1 Input protection (F1, D1, U1 LM74700-Q1 + Q1 BUK9Y30-75B)

| Check | Numbers | Source | Verdict |
|---|---|---|---|
| D1 vs suppressed load dump (ISO 16750-2 test B, US* ≈ 35 V) | **Was SMDJ24CA: Vbr 26.7–29.5 V**. It conducts throughout a 35 V suppressed dump, about (35 − 30) V / Ri ≈ 5 A for up to 400 ms ≈ 60 J, against about 4 J for a 3 kW 10/1000 µs part. **Now SMDJ33CA: Vbr ≥ 36.7 V**, so it stays off. Clamp at Ipp = 53.3 V | [SMDJ24CA, C284061](https://www.lcsc.com/product-detail/C284061.html); [SMDJ33CA, C151293](https://www.lcsc.com/product-detail/C151293.html) | **FIXED** (W1) |
| Parts behind D1 at 53.3 V | LM74700-Q1 ANODE ±65 V abs, CATHODE-ANODE 75 V; BUK9Y30-75B 75 V; TPS54360B-Q1 VIN 60 V; LMR36510 65 V. MLCCs are 50 V: they see > 50 V only for clamp peaks (µs–ms), within normal MLCC surge margin | [LM74700-Q1 (TI)](https://www.ti.com/lit/ds/symlink/lm74700-q1.pdf) §6.1; [TPS54360B-Q1](https://www.ti.com/lit/ds/symlink/tps54360b-q1.pdf); [LMR36510 (C1858393)](https://www.lcsc.com/product-detail/C1858393.html); [BUK9Y30-75B (Nexperia)](https://assets.nexperia.com/documents/data-sheet/BUK9Y30-75B.pdf) | OK |
| ISO 7637 pulses 1 / 2a with SMDJ33CA | Pulse 1: (150 − 45) / 10 Ω ≈ 10.5 A × about 2 ms. Pulse 2a: (112 − 45) / 2 Ω ≈ 33 A × 50 µs. Both within Ipp 56 A (10/1000 µs) | SMDJ33CA | OK |
| Reverse battery / jump start | Bidirectional 33 V standoff: −14 V and +24 V don't conduct. LM74700 blocks reverse current | | OK |
| **Unsuppressed load dump (87 V, Ri 0.5–4 Ω, 400 ms)** | No board-sized TVS can absorb this (10–100 A for 400 ms). It relies on the bike's shunt regulator/rectifier, which clamps the alternator. **To make it bike-independent**, either: (a) a ≥ 100 V cut-off front end: a 100 V surge-stopper/OV controller (e.g. LTC4367/LTC4368 class, survives +100 V, about $7–10) with two 100 V N-FETs and a TVS breaking down above 100 V, the same principle as moto-keeb; or (b) a load-dump-rated TVS (Vishay SM8S class, DO-218AB, 10 × 15 mm), possibly two in parallel, sized per the Vishay load-dump curves. Option (a) also removes the ≥ 60 V requirement downstream | | NOTE (W2) |

### 3.2 Logic bucks (U3 / U4 LMR36510, 65 V, 1 A)

| Check | Numbers | Source | Verdict |
|---|---|---|---|
| VOUT | VFB = 1.000 V (0.985–1.015). 5 V: 1 + 100k/24.9k = **5.02 V**; 3.3 V: 1 + 100k/43.2k = **3.31 V** | [LMR36510 datasheet](https://www.lcsc.com/product-detail/C1858393.html) | OK |
| Inductor ripple | 22 µH, 400 kHz at 14.6 V in: 5 V → 0.37 A, 3.3 V → 0.29 A (TI guidance 20–40 % of 1 A) | same, "Inductor Selection" | OK |
| Current limit | High-side 1.6–2.4 A ≥ 1 A load + ripple | same | OK |
| Output capacitors | 2 × 22 µF 25 V X5R 1206 (+1 on 3V3). DC bias at 5 V/3.3 V ≈ −20 to −30 % → ≥ 30 µF effective | [CL31A226KAHNNNE-class, C12891](https://www.lcsc.com/product-detail/C12891.html) | OK |

### 3.3 12 V strip buck (U2 TPS54360B-Q1, 400 kHz, 3.5 A)

| Check | Numbers | Source | Verdict |
|---|---|---|---|
| VOUT / fSW | 0.8 V × (1 + 140k/10k) = **12.0 V**. RT 243k ≈ 400 kHz | [TPS54360B-Q1](https://www.ti.com/lit/ds/symlink/tps54360b-q1.pdf) | OK |
| Dropout | Max duty about 0.95 at 400 kHz. With Vf (SS5P6) and the switch drop, the strips stay at 12.0 V only for VIN ≳ 13 V (engine running); below that VOUT ≈ VIN − 1 V | same | NOTE (W6, accepted) |
| **Output capacitance after DC bias** | 4 × 22 µF 25 V X5R 1206 at 12 V: expect about −60 % → **about 36 µF** (88 µF nominal) | C12891 | checked below |
| Loop | fco = R6·gm_ea·Vref·gm_ps / (2π·Cout·Vout) = 13k × 350 µA/V × 0.8 × 12 A/V / (2π × Cout × 12). Nominal 88 µF → 6.6 kHz; derated 36 µF → **16 kHz** (< fSW/10 = 40 kHz). Zero 1/(2π·13k·10nF) = 1.22 kHz ≈ load pole 1/(2π·3.43 Ω·36 µF) = 1.29 kHz. High-frequency pole 180 kHz. Phase margin ≈ 80°. **Stable** | §7.3.15 small-signal model (gm_ea 350 µA/V, gm_ps 12 A/V) | OK |
| Ripple | 0.53 A / (8 × 400 kHz × 36 µF) ≈ 5 mV | | OK |
| Load-step transient | ΔV ≈ ΔI / (2π·fco·Cout) = 3.5 / (2π × 16 k × 36 µ) ≈ **0.96 V**. A full-white-to-off step overshoots to about 13.0 V, under WS2815's 13.5 V abs max but with little margin. (Adding capacitors alone doesn't help: fco scales as 1/Cout.) **Retune:** R6 13k → **24k**, C9 10 nF → **4.7 nF**, C10 68 pF → **39 pF** gives fco ≈ 30 kHz and ΔV ≈ 0.5 V. **Applied.** Check: fco = 24k × 350 µA/V × 0.8 × 12 / (2π × 36 µF × 12) = **29.7 kHz** (< 40 kHz); zero 1.41 kHz ≈ load pole 1.29 kHz; high-frequency pole 170 kHz. Loop phase at fco: −90 + 87.3 − 9.9 − 87.5 − 13.5 (current-mode double pole at fSW/2) = −113.6°, so **phase margin ≈ 66°**. With nominal (not derated) Cout, fco ≈ 12 kHz. Still bench-verify with a load step on the first board | | **FIXED** (W3) |
| Strip TVS / PTCs | SMBJ15A (Vbr 16.7 V) clamps transients on V12. 2 A PTCs (16 V) per output. **Superseded by §7, S4 and S13:** the PTCs derate below 1.75 A when warm, and D4 doesn't protect the strips if the buck's switch fails short | | see §7 |
| Strip enable | EN pull-down 100k against the internal 1.2 µA pull-up gives 0.12 V < 1.2 V (off by default); GPIO23 through 1.33k turns it on | TPS54360B EN spec | OK |

### 3.4 ESP32-WROOM-32UE, strip data, inputs, outputs, comms

| Check | Numbers | Source | Verdict |
|---|---|---|---|
| Strap pins | IO0 pulled up (prog pad); IO2/IO5/IO12/IO15 unused; IO34–39 are input-only and used only as inputs; IO16/17 are free on the N4 (no PSRAM) | [ESP32-WROOM-32E/UE datasheet](https://www.espressif.com/sites/default/files/documentation/esp32-wroom-32e_esp32-wroom-32ue_datasheet_en.pdf) | OK |
| Level shift | 74AHCT1G125 at 5 V: VIH = 2.0 V (4.5–5.5 V), so a 3.3 V input is fine. 10k pull-downs keep the strips dark at boot | [74AHCT1G125GV, C52140417](https://www.lcsc.com/product-detail/C52140417.html) | OK |
| DATA shorted to 12 V | 470R 1206: (12 − 5.3)² / 470 = 95 mW < 250 mW. About 14 mA per line back-feeds the 5 V rail via BAT54S, so the 5 V rail needs ≥ 30 mA of load to stay put (AHCT abs max 7 V) | | OK / NOTE |
| Inputs IN1–3 | Threshold ≈ 0.65 V × (22k + 47k) / 47k ≈ 1.0–1.1 V. Base current at 40 V = 1.8 mA. **SZNUP2105L VRWM 24 V, Vbr 26.2–32 V**, so ±24 V continuous and ±40 V transients only | [SZNUP2105L, C233494](https://www.lcsc.com/product-detail/C233494.html) | **FIXED** docs (W5) |
| AIN / VBAT_SNS / V12_SNS | 0–15.5 V × 0.213 → 3.3 V. Note: the ESP32 ADC is accurate only to about 2.45–3.1 V at 11 dB, so the top of AIN's range is compressed. VBAT ×0.153, V12 ×0.18, BAT54S-clamped | ESP32 datasheet | OK / NOTE |
| **Outputs (NCV8402)** | Gate driven from 3.3 V through 1k/100k → 3.27 V. Vgs(th) 1.3–**2.2 V** (+4 to +6 mV/°C below 25 °C → about 2.6 V at −40 °C). RDS(on) only specified at 5 V and 10 V (165 mΩ typ at 10 V). A cold worst-case part at 1 A may sit in its linear region and cycle its thermal shutdown. **Applied:** each GPIO now drives a 74AHCT1G125 at 5 V (VIH 2.0 V). Output → 1k → NCV8402 input, with the 100k pull-down kept. A 10k pull-down on the GPIO side keeps both outputs off during ESP32 boot. Gate drive is now 5 V, where RDS(on) is specified | [NCV8402, C109030](https://www.lcsc.com/product-detail/C109030.html); [74AHCT1G125, C52140417](https://www.lcsc.com/product-detail/C52140417.html) | **FIXED** (W4) |
| Comms | 2.2k + BAT54S + SZNUP2105L: a 14.4 V short gives about 5 mA | | OK |

---

## 4. Layout / documentation checks (both boards)

- **Schematics:** text overlaps fixed in the generator (values under 2-pin parts, longer stubs, IC power symbols moved past the label column, fields under 3–8-pin parts). ERC 0/0. Netlists match the source net for net (moto-keeb 57, moto-4L 64).
- **moto-4L silkscreen:** DRC was 97 silk-over-copper, 43 silk overlaps and 1 dangling track; now **0 violations**.
  - Designators move to clear space; leader lines are routed around pads, parts and text.
  - 12 designators in the densest bottom cluster stay hidden.
- **moto-keeb silkscreen:** only 12 of 81 designators fit on top, so the board stays clean and ships with `docs/assembly_top.pdf` (every part outlined with its designator).

## 5. Bench tests to do on the first boards

1. **moto-keeb overvoltage trip:**
   - Bench supply 12 → 40 V. Confirm Q1 opens at 32–36 V and recloses below it.
   - Check for chatter at the threshold; there's no designed hysteresis, only source impedance.
2. **moto-keeb cold crank:** sweep 12 → 5 V and note where the 3.3 V rail drops (K5).
3. **moto-keeb RF:** tune C17/L4/C18 for S11 at the chip, or at least check RSSI with the potted enclosure's antenna.
4. **moto-4L strip load step:** 0 ↔ 3.5 A step on V12. With the retune, expect about ±0.5 V; confirm the overshoot stays below 13.3 V and the ringing is well damped.
5. **moto-4L outputs:** run 1 A per output (now with 5 V gate drive), and confirm VDS ≈ 0.2 V and no thermal cycling.
6. **Both boards, after potting:** thermal soak at maximum load (the PhotoMOS and IPEX are rated 85 °C).

## 6. Follow-up (applied 2026-12-02, after Scotty approved W3 and W4)

- **moto-4L W4:** U9/U10 74AHCT1G125 at 5 V now drive the NCV8402 inputs; 10k pull-downs on the GPIO side.
- **moto-4L W3:** R6 24k / C9 4.7 nF / C10 39 pF.
- **Layout found during the rebuild:** the first re-route ran SBUCK_COMP across the switch-node copper,
  splitting it and coupling noise into the error amplifier. The feedback/compensation parts are now pinned
  beside U2's FB/COMP pins. Result:
  - nothing from FB/COMP/CZ within 0.5 mm of SBUCK_SW on any layer
  - FB trace 5.2 mm (it had been > 20 mm)
  - the SW zone is a single island
- **moto-4L final:** DRC 0, ERC 0/0, netlist 66/66.

---

## 7. Second pass (2026-12-04): gaps 1–4 and a full re-review of moto-4L

Scotty asked for a second pass. The first review (§1–§6) did **not** cover four things:
1. pin maps against the datasheets;
2. the JLC bottom-side rotation;
3. potted thermal, including PTC derating;
4. copper current capacity.

This section covers those four, then everything else again. **It uses calculations only:** no SPICE, thermal
or EMC simulation. Temperatures are estimates; the potted soak test (§5.6) is what proves them.

**Status:** when first written, this pass left 5 open items (S4, S6, S7, S8, S9). **All five are now FIXED**
(§7.8, Scotty's approval 2026-12-04), and S11 plus the WLED current limit are documented.

### 7.1 Summary

| # | Finding | Verdict |
|---|---|---|
| S1 | **Pin maps:** every IC, transistor and diode was checked against its datasheet pin table, and every footprint's pad numbers and pin-1 / cathode marks were checked: 14 part types (table 7.2) | **OK**: no errors |
| S2 | LM74700 drives the gate to VCAP − ANODE ≤ 13.9 V; TI requires the FET's VGS rating to be ≥ 15 V. BUK9Y30-75B is ±15 V | **OK** |
| S3 | **Bottom-side CPL rotation:** our "180 − angle" matches kicad-jlcpcb-tools and KiBot's JLC preset. KiCad's native export differs by 180° on bottom parts at 0°/180° | **CHECK at JLC**: 11 polarised parts listed in `fab/CHECK-BOTTOM-ROTATION-FIRST.txt` |
| S4 | **Strip PTCs F2/F3 (mSMD200-16V) derate:** hold 2.00 A at 25 °C, 1.66 A at 50 °C, 1.45 A at 60 °C, 1.09 A at 70 °C. Full white = 1.75 A per strip, so they **nuisance-trip once the potting is above about 45 °C** | **FIXED**: BSMD1812-350-16V (C5301865), same 1812 footprint |
| S5 | F4 (mSMD075-16V, 5 V outputs) derates the same way: about 0.54 A at 60 °C | **NOTE**: documented, 5V_OUT 0.5 A when hot |
| S6 | **ESP32-WROOM-32UE-N4 is rated −40…85 °C** (Espressif datasheet table 2). The potted block can reach about 70–80 °C at full load on a hot day (7.4) | **FIXED**: ESP32-WROOM-32UE-**H4** (C3013937, −40…105 °C), same footprint and pins, runs stock WLED |
| S7 | **U2 thermal:** 1.5 W typ / 2.1 W worst at 3.5 A. U2's exposed pad has only **2 vias** (TI's land pattern uses an array). Estimated Tj 125–150 °C in a 60 °C potting, against a 176 °C shutdown | **FIXED**: 6 vias in each of the U2/U3/U4 EPs; WLED ABL 2500 mA documented |
| S8 | **Input-cap hot loop:** the nearest input capacitor is 6.3 mm from U2's VIN pin, 7.9 mm from U3's and 4.8 mm from U4's, all on the *other* side of the board through vias. TI's layout guidance for both parts is the input cap right at VIN/GND. This means more SW/VIN ringing and EMI | **FIXED**: re-placed (§7.8) |
| S9 | **Open vias inside SMD pads:** about 30 vias sit inside small pads, apart from the intended thermal vias in U2/U3/U4's exposed pads. Examples: U2.2 (VIN), U8.2, U4.8, the U5 module pads 3/5/11/25/28, and 0603/SOT-23 pads. An unfilled via wicks solder out of the joint. DRC doesn't flag a same-net via | **FIXED**: 0 vias in component pads; enforced by a build gate (§7.8) |
| S10 | **Copper current:** every strip-current path is on top copper (1 oz). The narrowest necks are VBAT_P 0.80 mm (about 2 mm long, 1.2 mΩ, 16 mW), V12→F2 0.87 mm at 1.75 A, SW 1.23 mm, VBAT_IN/F 1.58 mm. Pads join the zones solid (no thermal spokes). The return is the solid In1 GND plane | **OK** (7.5) |
| S11 | OUT1/OUT2: 2 A worst case through one 0.3 mm via plus 0.6–1.2 mm 0.5 oz inner tracks. And the NCV8402 at 1 A per channel, hot (RDS(on) about 0.4 Ω at 5 V and 150 °C, θJA 77–157 °C/W), runs near its thermal shutdown in the potting | **NOTE**: outputs documented as **0.5 A continuous each** (1 A short-term) |
| S12 | A strip DATA wire shorted to 12 V pushes about 14 mA through R21/R22 (470 Ω) and the BAT54S into the 5 V rail. That rail is almost unloaded (the ESP32 runs from 3.3 V), so it can rise above the 74AHCT's 7 V absolute maximum | **NOTE** (single fault): a BZT52C5V6-class zener on 5 V would hold it |
| S13 | If U2's internal switch fails short, V12 = battery voltage (up to 14.4 V), above WS2815's 13.5 V maximum. D4 (SMBJ15A, Vbr ≥ 16.7 V) doesn't clamp at that level | **NOTE** (single fault, accepted) |
| S14 | Logic bucks: the divider, inductor and output capacitors equal TI's reference table exactly (5 V: 24.9k, 2 × 22 µF, 22 µH; 3.3 V: 43.2k, 3 × 22 µF, 22 µH; RFBT 100k, so no CFF needed) | **OK** |
| S15 | F1 (0451007, 7 A): 25 % continuous derating → 5.25 A, against 3.4–3.6 A input. On a sustained overvoltage D1 conducts, then fails short, then F1 clears (melting I²t 10.3 A²s): a safe crowbar | **OK** / NOTE |
| S16 | Tool checks re-run on the pushed board: DRC 0 (schematic parity), ERC 0/0, netlist 66/66. Rules 0.15/0.15 mm, via 0.6/0.3 mm, edge 0.5 mm, hole-to-hole 0.5 mm: all inside JLC's 4-layer standard | **OK** |
| S17 | Status LED (KT-0603G, green, Vf about 2.7–3.1 V) from 3.3 V through 1k: about 0.5 mA. Dim, especially through potting | **NOTE**: 330 Ω if it should be visible |

### 7.2 Pin maps (gap 1)

Pad numbers were read from the library footprints (top view). For each part, three things were compared:
- the `design.py` net map;
- the datasheet's pin table;
- the footprint's pad order and pin-1 / cathode marking.

| Part | Datasheet pin table | design.py | Result |
|---|---|---|---|
| U1 LM74700QDBVRQ1 (SOT-23-6, DBV) | 1 VCAP, 2 GND, 3 EN, 4 CATHODE, 5 GATE, 6 ANODE ([TI](https://www.ti.com/lit/ds/symlink/lm74700-q1.pdf) table 5-1) | VCAP, GND, EN = VBAT_F (always on, allowed), CATHODE = VBAT_P, GATE, ANODE = VBAT_F. C1 VCAP–ANODE 0.1 µF; ANODE ≥ 22 nF and CATHODE ≥ 0.1 µF are met | OK |
| Q1 BUK9Y30-75B (LFPAK56) | 1–3 S, 4 G, tab D | S = VBAT_F (anode side), G = IDEAL_GATE, D = VBAT_P. The tab is a 4.7 × 4.8 mm custom pad | OK |
| U2 TPS54360B-Q1 (DDA) | 1 BOOT, 2 VIN, 3 EN, 4 RT/CLK, 5 FB, 6 COMP, 7 GND, 8 SW, EP GND ([TI](https://www.ti.com/lit/ds/symlink/tps54360b-q1.pdf) pin functions) | same | OK |
| U3/U4 LMR36510ADDA | 1 PGND, 2 VIN, 3 EN, 4 PG, 5 FB, 6 VCC, 7 BOOT, 8 SW, EP ([LMR36510](https://www.lcsc.com/product-detail/C1858393.html)) | EN tied to VIN (allowed), PG unconnected (allowed). The EP footprint pad 2.5 × 3.5 at 270° = 3.5 × 2.5 against the package's 3.10 × 2.40 max | OK |
| U8 NCV8402ADDR2G (SOIC-8) | 1 S1, 2 G1, 3 S2, 4 G2, 5–6 D2, 7–8 D1 ([onsemi](https://www.lcsc.com/product-detail/C109030.html)) | S = GND, G = OUTi_IN, D = OUTi | OK |
| U6/U7/U9/U10 74AHCT1G125GV (SOT-23-5) | 1 OE#, 2 A, 3 GND, 4 Y, 5 VCC ([C52140417](https://www.lcsc.com/product-detail/C52140417.html) table 2) | OE# = GND (always enabled), A = GPIO side, Y = output | OK |
| D2/D6/D7/D12/D16/D17 BAT54SLT1G | 1 anode, 2 cathode, 3 cathode/anode (onsemi, style 11) | 1 = GND, 2 = rail, 3 = signal: clamps the signal between GND − Vf and rail + Vf | OK |
| D8/D13/D14/D15/D18 SZNUP2105L | 1, 2 = lines, 3 = common (style 27) | 1/2 = lines, 3 = GND | OK |
| Q2–Q4 MMBT3904 (JSCJ) | 1 B, 2 E, 3 C | 1 = IN_B, 2 = GND, 3 = IN_S | OK |
| D3 SS5P6 (TO-277A) | pins 1, 2 = anode, tab = cathode ([Vishay](https://www.lcsc.com/product-detail/C241901.html)) | anode = GND, cathode = SW | OK |
| D4 SMBJ15A, D9–D11 1N4148WS, D5 LED | Footprint pad 1 carries the cathode band / arrow (checked in the `.kicad_mod` silk) | D4 K = V12; D9–D11 K = IN_B, A = GND (negative clamp); D5 K = GND | OK |
| D1 SMDJ33CA | bidirectional | | n/a |
| U5 ESP32-WROOM-32UE | 1 GND, 2 3V3, 3 EN, 4 IO36, 5 IO39, 6 IO34, 8 IO32, 9 IO33, 10 IO25, 11 IO26, 12 IO27, 25 IO0, 27 IO16, 28 IO17, 30 IO18, 31 IO19, 34 RXD0, 35 TXD0, 36 IO22, 37 IO23, 38/39 GND ([Espressif](https://www.lcsc.com/product-detail/C701344.html) table 3) | V12_SNS/VBAT_SNS/AIN on ADC1 (works with WiFi); IO12 unconnected (boot strap); IO16/17 are free on the N4 (no PSRAM) | OK |

Datasheet note: Nexperia's server refuses automated downloads, so the BUK9Y30-75B values (VGS ±15 V,
RDS(on) 30 mΩ max at 5 V) are from distributor copies of the datasheet ([datasheet](https://www.nexperia.com/pip/BUK9Y30-75B)).

### 7.3 JLC bottom-side rotation (gap 2)

- `tools/gen_fab.py` writes `rotation = (180 − KiCad angle) mod 360` for bottom parts, positioned at the
  footprint origin.
- **Where it comes from:**
  - It is exactly what [kicad-jlcpcb-tools](https://github.com/Bouni/kicad-jlcpcb-tools) does in
    `fabrication.py` ("bottom angles need to be mirrored on Y-axis"), before its per-footprint correction table.
  - [KiBot's notes on position files](https://kibot.readthedocs.io/en/latest/notes_position.html) say KiCad
    mirrors bottom parts and JLC doesn't, and its JLC preset mirrors the angle the same way.
  - KiBot's maintainer also notes that JLC has changed its bottom-side rule at least three times
    ([KiBot #510](https://github.com/INTI-CMNB/KiBot/issues/510)).
- **What I compared:** our CPL against `kicad-cli pcb export pos`. Positions are identical. Rotations agree on
  all 44 top parts and on the 33 bottom parts at 90°/270°. They differ by 180° on the 42 bottom parts at 0°/180°.
- **Footprint origin:** these are JLC's own EasyEDA footprints, so the origin is JLC's centroid and the top-side
  rotations need no corrections.
- **Verdict:** the convention most likely to be right is the one used. 31 of those 42 are R/C parts, where
  180° doesn't matter. **The 11 polarised parts at 0°/180° must be checked in JLC's preview:**
  D2, D7, D8, D9, D10, D15, D16, Q3, U6, U7, U9.

### 7.4 Thermal, potted (gap 3)

Losses at 3.5 A on the strips (full white), 14.4 V in:

| Part | Calculation | Loss |
|---|---|---|
| U2 TPS54360B | D = (12 + 0.48)/(14.4 + 0.48) = 0.84. Conduction 3.5² × RDS(on) × D, with 92 mΩ × 1.5 hot (typ) or 190 mΩ (max): 1.42 / 1.95 W. Switching VIN·fSW·IOUT·trise (trise = 0.16 ns/V × VIN + 3 ns = 5.3 ns): 0.11 W. Gate drive and Iq: 0.02 W | **1.5 W typ, 2.1 W worst** |
| D3 SS5P6 | 0.48 V × 3.5 A × (1 − D) | 0.27 W |
| L1 SRP1038A | 3.5² × 30 mΩ + core | about 0.45 W |
| Q1 BUK9Y30 | (3.34 A)² × about 35 mΩ (hot, VGS ≈ 12 V) | about 0.4 W |
| F1, F2/F3 | F1 9 mΩ: 0.1 W. mSMD200 R1max 0.10 Ω: 2 × 0.31 W (BSMD1812-350: 2 × 0.11 W) | 0.7 W (0.3 W after S4) |
| U3/U4 + ESP32 | 3.3 V at about 250 mA average with WiFi | about 1.0 W |
| **Total** | | **about 4.5 W** |

- **Block temperature:** assume a 60 × 80 × 25 mm potted box with h ≈ 11 W/m²K (convection + radiation).
  That gives about 5.5 °C/W, so **+25 °C over the air around it**.
  - Under a seat on a hot day (45–50 °C air), the potting sits at about **70–75 °C**. That is above the
    mSMD200's comfortable range (S4) and close to the ESP32-N4's 85 °C limit (S6).
- **U2 junction:** TI's θJA is 42 °C/W on a 76 × 114 mm JEDEC board with a via array. This board is a third
  of that area and has 2 EP vias (one 0.3 mm via ≈ 176 °C/W), so I assume 42–55 °C/W.
  - Tj ≈ 60–75 °C + 1.5 W × 42–55 °C/W ≈ **125–150 °C typ**.
  - With the worst-case 2.1 W at a 75 °C block, Tj approaches the 176 °C thermal shutdown.
  - In shutdown the strips blink off and on (auto-restart): annoying, not dangerous.
- **What fixes it:**
  1. Swap the parts (S4, S6): BOM only.
  2. Add EP vias (S7): layout.
  3. **Set WLED's automatic brightness limiter** to about 2.5 A total. Real effects rarely draw full white, and
     at 2.5 A U2 drops to about 0.8 W.

### 7.5 Copper current capacity (gap 4)

**Method:**
- For each power zone, I measured the narrowest neck between its end pads: the F.Cu fill plus the pads was
  eroded until the two pads disconnected.
- IPC-2221 external 1 oz: I = 0.048 · ΔT^0.44 · A^0.725 (A in mil²). Internal = half of k; JLC inner layers
  are 0.5 oz.
- IPC-2221 assumes a long, isolated trace. For necks a few mm long beside planes, resistance and power per mm
  are the realistic measures, so both are shown.

| Path | Narrowest copper | Current | IPC ΔT (long trace) | Real neck | Verdict |
|---|---|---|---|---|---|
| J1 → F1 (VBAT_IN) | 1.65 mm F.Cu | 3.6 A | 11 °C | short | OK |
| F1 → Q1 / D1 (VBAT_F) | 1.58–1.68 mm | 3.6 A | 12 °C | short | OK |
| Q1 drain → U2 VIN (VBAT_P) | **0.80 mm**, set by gen_pcb's `ZONE_PADS` width | 3.6 A | 37 °C | about 2 mm long: 0.61 mΩ/mm → 1.2 mΩ, 16 mW. U2's own lead is 0.6 mm | OK |
| U2 SW → L1 / D3 → L1 | 1.23 / 1.50 mm | 3.5 A | 17 °C | short | OK |
| L1 → F3 (V12, both strips) | 2.50 mm | 3.5 A | 5 °C | | OK |
| → F2 (V12, one strip) | 0.87 mm | 1.75 A | 6 °C | | OK |
| F2/F3 → J2/J3 | 2.50 mm | 1.75 A | < 5 °C | | OK |
| GND return | solid In1 plane (0.5 oz, 2456 mm²) + F/B pours, J2/J3 GND on 2 pads each | 3.5 A | | | OK |
| OUT1/OUT2 | one 0.6/0.3 mm via, 1.2 mm (and 0.6 mm on OUT2) 0.5 oz In2 for 1–7 mm | 2 A max | 75–234 °C on paper | 1.6 mΩ/mm × ≤ 7 mm → ≤ 30 mW at 2 A | NOTE (S11) |

Wire pads: J1 drill 1.6 mm (16 AWG); J2/J3 drill 1.3 mm (18 AWG at 1.75 A). The plated barrels are far
larger in cross-section than the wire. OK.

### 7.6 Other re-checks (no change from §3)

These were re-checked and still hold:
- the TVS and ISO 7637 pulses;
- reverse battery (Q1 VDS at −53 V in ≈ 65 V < 75 V);
- the 12.0 V setpoint (12.36 V worst-case tolerance < 13.5 V);
- the EN divider: R7 100k keeps the strips off at boot. EN max 8.4 V against 3.3 V drive;
- the compensation (§3.3);
- the input dividers: VBAT full scale 20 V, V12 2.16 V at 12 V, AIN 14.6 V full scale with 11 dB attenuation;
- the BAT54S injection currents at the 53 V clamp (≤ 0.5 mA into the 3.3 V rail, which the ESP32's load absorbs).

The input filter is stable: harness about 1 µH against about 30 µF of derated MLCC gives Z0 ≈ 0.18 Ω, well
below the buck's −V²/P ≈ −4.4 Ω.

MLCC DC bias still uses the class rule of thumb (−60 % at 12 V for 25 V X5R 1206), not the manufacturer's
curve. That was flagged as gap 6 for moto-ultra.

### 7.7 Proposed fixes (waiting for Scotty)

1. **BOM only, no re-route:**
   - F2/F3 → **BSMD1812-350-16V (C5301865)**: hold 2.35 A at 60 °C, 1.88 A at 70 °C, 35 mΩ, 18.8k in stock.
   - U5 → **ESP32-WROOM-32UE-H4 (C3013937)**: 105 °C, 480 in stock.
   - Optional: D5's resistor → 330 Ω; a 5.6 V zener on 5 V (S12).
2. **Layout, one re-place and re-route:**
   - an EP via array under U2 (and U3/U4);
   - a 100 nF + 10 µF input pair beside each regulator on the top side;
   - DSN `(control (via_at_smd off))` so Freerouting stops putting vias in pads;
   - a second via on OUT1/OUT2.
   
   Then DRC/ERC/netlist and a fresh check of S8–S10.
3. **Documentation:**
   - outputs 0.5 A continuous each; 5V_OUT 0.5 A;
   - a WLED ABL setting of about 2.5 A for potted use.

### 7.8 Fixes applied and re-verified (2026-12-04, after Scotty's approval)

Scotty approved the part swaps, the re-layout and a 2.5 A WLED limit for potted use. Everything was done in the
generator (`tools/design.py`, `tools/gen_pcb.py`, `tools/build.sh`), so a rebuild keeps it.

**Part swaps (BOM only):**
- **F2, F3:** mSMD200-16V → **BSMD1812-350-16V (C5301865)**. Hold 2.98 / 2.66 / 2.35 / 1.88 / 1.55 A at
  40 / 50 / 60 / 70 / 85 °C. R1max 35 mΩ, so 0.11 W each at 1.75 A. Same 1812 footprint.
- **U5:** ESP32-WROOM-32UE-N4 → **-H4 (C3013937)**: same ESP32-D0WD-V3, 4 MB flash, no PSRAM, same 38-pad
  footprint and pin-out, −40…105 °C. Stock WLED runs on it unchanged.
  - JLC stock was 480 on 2026-12-04, enough for a prototype run.

**Re-layout:**

| Item | Before | After |
|---|---|---|
| U2 input caps | nearest 6.3 mm from VIN, bottom side, through vias | **C7 100 nF + C6 10 µF on top**, below VIN and on Q1's drain tab. C7's GND pad is 3.8 mm from D3's anode, so the Cin → U2 → D3 hot loop stays on top copper. D1 moved down 2.9 mm to make room |
| U3 input caps | 7.9 mm, bottom | **C18 100 nF directly under PGND/VIN (2.3 mm), C17 10 µF under it (5.5 mm), both top** |
| U4 input caps | 4.8 mm, bottom | **C24 100 nF directly under PGND/VIN (2.4 mm, top)**; C23 10 µF on the bottom, right under the IC (1.3 mm). U4 moved up 1 mm |
| EP thermal vias | U2: 2, U3: 1, U4: 2 | **6 each** (0.6/0.3 mm, 1.0 × 1.2 mm grid, ≥ 0.35 mm inside the pad edge), tented on the bottom. The bottom-mask Gerber was checked: no openings at any of the 18 |
| Vias in component pads | about 30 | **0**: Freerouting `router.autorouter.via_in_pad=false` and `via_touching_pad=false`, plus GND helpers that refuse pad positions, plus a post-route clean-up and a build gate |
| VBAT_P Q1 → U2 neck | 0.80 mm | **1.20 mm** (U2's own lead is 0.6 mm) |
| Power-zone continuity | DATA1 and a stitching via could cut a strip (found while testing) | A locked 0.5 mm spine track along every power-zone link, stitching vias kept out of the zones, and a build gate that each link is one piece of copper |

**Thermal and copper re-check:**
- 6 EP vias ≈ 176/6 ≈ 29 °C/W into the In1 plane (it was 88 °C/W with 2), so U2's θJA is now close to TI's
  42 °C/W figure. With WLED limited to **2.5 A**:
  - U2 loss ≈ 2.5² × 0.138 Ω × 0.84 + 0.08 ≈ **0.8 W**.
  - Board total ≈ 3.2 W → potting ≈ air + 18 °C ≈ 63–68 °C in 45–50 °C air.
  - U2 Tj ≈ 68 + 0.8 × 45 ≈ **105 °C** (176 °C shutdown).
  - PTCs carry 1.25 A each against ≥ 1.88 A hold at 70 °C.
  - The H4 module (105 °C) has about 35 °C of margin.
- At a full 3.5 A unpotted on a bench, U2 runs at about 125–140 °C Tj, inside its rating.
- **Copper necks (F.Cu zones, measured):**

  | Path | Neck |
  |---|---|
  | VBAT_IN | 2.5 mm |
  | VBAT_F | 1.3–2.5 mm |
  | VBAT_P | 1.2 mm |
  | SW | 1.3–1.5 mm |
  | V12 → F2 | 2.0 mm |
  | V12 → F3 | 2.5 mm |
  | V12_O1/O2 | 2.5 mm |

  All are short necks inside wide zones (§7.5 method).

**JLC and via-in-pad, checked against several sources:**
1. **JLC's QFN guide** (<https://jlcpcb.com/blog/ultimate-guide-to-qfn-package>):
   - "An open via hole in a pad is a major manufacturing defect" (for component pads).
   - Thermal-pad vias should be 0.3 mm drill / 0.6 mm pad on a 1.0–1.2 mm grid, "tented (covered) with solder
     mask on the opposite side".
   - That is exactly what this board now has. The component pads have none.
2. **JLC's via-in-pad (POFV) guide** (<https://jlcpcb.com/help/article/via-in-pad-pofv-guide>):
   - Filled and capped vias are automatic only on 6+ layers; on 4 layers it's a paid option.
   - It isn't needed here, because no component pad has a via.
3. **TI's PowerPAD note** (SLMA002H, <https://www.ti.com/lit/an/slma002h/slma002h.pdf>):
   - Thermal vias of **0.33 mm drill or smaller** work well with 1 oz plating; ours are 0.3 mm.
   - Plugged vias, or a mask cap on the component side, give the fewest voids. Tenting from the opposite side
     (what we have) stops solder wicking through, with somewhat more voiding.
4. **Practice** (EEVblog thread "Trying out via-in-a-pad at JLCPCB",
   <https://www.eevblog.com/forum/manufacture/trying-out-via-in-a-pad-at-jlcpcb/>): plain 0.3 mm vias in QFN
   thermal pads solder fine at JLC.

None of these sources says JLC rejects thermal vias in an exposed pad. If its DFM review asks, answer that they
are thermal vias, tented on the bottom.

**Verification of the final board** (`tools/build.sh`, router seed 42):
- DRC with schematic parity: **0 violations**, 0 unconnected, 0 footprint errors.
- ERC 0/0. Netlist 66/66.
- 0 vias in component pads; 18 thermal vias.
- 0 power-zone breaks.

The CPL now has 72 bottom parts, 14 of them polarised. The list is in `fab/CHECK-BOTTOM-ROTATION-FIRST.txt`.

**Still open (unchanged):**
- W2: an unsuppressed load dump relies on the bike's regulator.
- S12/S13: single-fault notes.
- The JLC bottom-rotation check.
- The bench tests in §5.
- 17 designators don't fit on the silkscreen (10 top, 7 bottom); `docs/pcb_assembly_top.png` and `docs/pcb_assembly_bottom.png` show every part.

---

## 8. moto-keeb ctl-revA: re-route without vias in pads (2026-12-04)

Running the new `pcb-design-check` gate on ctl-revA found **66 via holes inside component pads**:
- 0402 GND pads;
- the bottom wire pads;
- D2;
- 4 hand-placed vias inside J1's ground lugs.

Scotty asked for a re-route using the moto-4L lessons, growing the board by no more than 2 mm per attempt.

**Changes (all in the generator):**
- Freerouting flags `via_in_pad=false` and `via_touching_pad=false`.
- The stitching grid stays clear of every SMD pad.
- J1 ground-lug vias are just outside the lugs; the RF shunt-cap GND vias moved 0.45 → 0.6 mm (clear of the 0201 pads).
- The placer avoids pre-placed vias.
- U2 (0.5 mm-pitch QFN) gets a 0.6 mm fan-out ring.
- `build.sh` runs a seed and size loop. A seed is clean only with 0 DRC violations, 0 unconnected and 0 vias in
  pads.

**Sizes tried** (+1 mm per side each step):

| Size | Result |
|---|---|
| 26 × 22 | Wouldn't place with the ring (9 unrouted without it) |
| 27 × 23 | 5 unrouted (seeds 42, 7) |
| **28 × 24** | Seed 42: 1 unrouted; **seed 7: clean** |

**Verified:**
- DRC 0 (schematic parity), 0 unconnected; ERC 0/0; netlist 57/57.
- **0 vias in component pads.** The only vias in a pad are U2's 5 thermal vias, and the bottom-mask Gerber has no
  openings at them.
- U1's input cap C3 is 1.4 mm from VIN. The RF line is 4.7 mm.
- No bottom-side assembly parts, so the JLC bottom-rotation issue doesn't apply to this board.
