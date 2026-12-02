# Design review: moto-keeb ctl-revA and WLED-Mobos moto-4L (2026-12-02)

**Scope:**
- **moto-keeb ctl-revA:** `hardware/ctl-revA`. ESP32-C3 lever controller, 26 × 22 mm, 4 layers.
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
| Strip TVS / PTCs | SMBJ15A (Vbr 16.7 V) only protects against a buck failure; 2 A PTCs (16 V) per output | | OK |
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
