# Sensing data needed for predictive maintenance, by machine type

Date: 2026-12-21. Scope: induction motor, centrifugal pump, diesel genset, compressor, chiller, cold storage, storage. Non-invasive ESP32 node (clamp, magnet or stud mount, MQTT).

**Tags on every number:**
- `[V]` verified in a document I opened (URL given).
- `[S]` secondary: vendor blog, trade press, patent, or a copy of a datasheet or standard. Primary is paywalled or not reached.
- `[U]` unverified: domain knowledge or untraced. Do not quote without checking.
- `[F]` folklore or rule of thumb, not standardised.

The tooling could not open ISO, IEC, IEEE, NEMA or API texts (paywalled), so most standards numbers are `[S]` or `[U]`. Section 5 lists what to check first.

**Spot-checked 2026-12-21 (second pass):** the DOE Tip Sheet #9 voltage table (A1) matches the source exactly; ADXL345 interface limits and IEC class temperature rises were checked and corrected in place (A4, B, section 4).

---

## 1. Executive summary

1. **Priority for this team's hardware:** (1) vibration, upgrading MPU6050 to ADXL345 on a stud mount; (2) motor current from the SCT-013-030 (RMS, load/unload cycle, 3-phase imbalance with three clamps); (3) surface temperature (DS18B20) plus ambient (SHT31); (4) a speed reference (optical tach or current-derived slip). Pressure, flow and fuel are machine-specific add-ons.
2. **Power factor, plain English.** PF is mainly a load and efficiency indicator, not a fault indicator. Motor PF swings with load (it degrades below about 50% load because magnetizing current stays constant) and with voltage. DOE: PF "tends to drop off sooner, but less steeply than efficiency" as load falls [V: https://www.energy.gov/sites/prod/files/2014/04/f15/10097517.pdf]. I found no source showing PF as a reliable early winding or rotor fault indicator, and a PF change cannot be told apart from a load change. Use PF for under-loading and capacitor checks, not for failure prediction.
3. **A CT-only node has no true PF, kW, kVA or kVAR.** It sees current magnitude and waveform. PF needs a voltage reference (ZMPT101B-class tap or a metering IC). Apparent power from a CT alone needs an assumed voltage, so error follows grid sag and swell.
4. **What predicts failure:** vibration (bearings, imbalance, misalignment, looseness), current (load, imbalance, rotor-bar signature with better hardware), temperature trend (bearings, overload, cooling loss), and process variables (pressure, flow, delta-T).
5. **A 500 Hz MPU6050 can trend overall RMS and low harmonics, not early bearing defects.** Datasheet: accelerometer sample rate 1 kHz, DLPF up to 260 Hz [V: https://alliance.seas.upenn.edu/~medesign/wiki/uploads/Guides/MPU6050_datasheet.pdf]. Early bearing defects show in resonance bands, typically 1 to 20 kHz [S].
6. **ADXL345 at 3.2 kHz ODR gives about 1.6 kHz bandwidth, but only over SPI at 2 MHz or faster. On 400 kHz I2C the maximum is 800 Hz ODR, about 400 Hz bandwidth [V: datasheet copy, checked 2026-12-21].** Even the SPI case is not enough for envelope analysis of early bearing faults. Wire it on SPI.
7. **Surface temperature is not winding temperature.** Frame skin runs about 10 to 30 C below the winding hot spot, up to about 60 C on open drip-proof [S: EASA, Toshiba]. Use for trends and cooling-loss detection, not insulation-class checks.
8. **Voltage unbalance is the one electrical quantity with a hard link to motor life.** Keep at or below 1%; derate above that; NEMA MG 1 does not recommend operation above 5% [V: DOE, ABB]. Current unbalance runs 6 to 10 times voltage unbalance [S, from DOE Tip Sheet #7]. Three clamps catch this; one cannot.
9. **Genset:** add output frequency and voltage, coolant temperature, oil pressure, battery voltage, run hours and load % (CT on the output). Low-load running is visible from load % alone; the usual ~30% wet-stacking threshold is `[U]`.
10. **Cold storage:** air temperature, door-open time, defrost and compressor duty cycle matter most. Anchors: 5 C (41 F) chilled [S: FDA Food Code summaries], -18 C frozen [V: Codex quick-frozen food code].
11. **Pakistan grid:** expect frequency outside 49.5 to 50.5 Hz and deep voltage dips [S: NEPRA enforcement coverage]. Gate alarms on a grid-event flag, or load-shedding restarts will look like faults.
12. **Biggest gaps:** ISO 20816-3 zone limits only secondary; ISO 8528 G1 to G3 tolerances partial; MCSA dB thresholds are folklore; API 610/670 limits and IEC 60034-1 temperature rises not found.

---

## 2. Priority matrix

Must = needed for credible prediction. Good = adds value. No = not feasible non-invasively or not relevant.

| Measurement | Motor | Pump | Genset | Compressor | Chiller | Cold storage | Storage |
|---|---|---|---|---|---|---|---|
| Vibration RMS + 1x/2x harmonics | Must: bearings, imbalance | Must: cavitation, bearings | Must: misfire, mounts | Must: valves, bearings | Good: compressor only | Good: compressor, fans | No (tank) |
| High-frequency vibration / envelope | Good: early bearing | Good | Good | Good | Good | No | No |
| Current RMS (one phase) | Must: load, stall | Must: power vs flow | Must: load % | Must: load/unload cycle | Must: compressor loading | Must: duty cycle | No |
| 3-phase current / imbalance | Must: supply, winding | Good | Good | Good | Good | Good | No |
| Voltage, frequency | Must: derating | Good | Must: output quality | Good | Good | Good: sag recovery | No |
| True PF, kW (voltage tap) | Good: efficiency | Good: flow curve | Good: kVA limit | Good | Good: kW per ton | Good: kWh per day | No |
| Surface / bearing temperature | Must | Must | Good | Must | Good | Good | No |
| Winding temperature | No: embedded RTD | No | No | No | No | No | No |
| Ambient T / humidity | Good: derating | Good | Good | Good | Must: condenser | Must | Must |
| Coolant / oil temperature | No | No | Must | Must (screw oil) | Good | No | No |
| Oil pressure | No | No | Must | Must | Good | No | No |
| Discharge pressure / temperature | No | Must (pressure; invasive) | No | Must | Must (condenser P) | Good | No |
| Flow | No | Must: cavitation, wear | No | Good | Must: chilled water | No | Good (tank) |
| Supply / return delta-T | No | No | No | No | Must | Good | No |
| Speed (tach / slip) | Good | Good | Must: frequency = speed | Good | No | No | No |
| Fuel level / consumption | No | No | Must | No | No | No | Must (fuel tank) |
| Battery voltage | No | No | Must: start failure | No | No | No | No |
| Door state, product temperature | No | No | No | No | No | Must | Must |
| Acoustic / ultrasound | Good | Good: cavitation, seals | Good | Good: leaks | Good | Good: leaks | Good: leaks |

---

## 3. Sections A to G

### A. Electrical measurements

#### A1. Power factor

| Item | Figure | Status / source |
|---|---|---|
| PF vs load shape | PF drops off sooner but less steeply than efficiency as load falls; below ~50% load PF degrades (magnetizing current); current vs load is linear only down to ~50% | [V] DOE, https://www.energy.gov/sites/prod/files/2014/04/f15/10097517.pdf |
| Typical PF (no-load ~0.2 to 0.3, full-load ~0.8 to 0.9) | The DOE sheet has the curve (Figure 2); I did not extract numbers | [U] for the exact range; full-load PF is a nameplate value |
| Voltage effect on full-load PF | At 90% voltage: PF +3% to +7%, full-load current +5% to +10%, efficiency -1% to -3%. At 110%: PF -2% to -7%, current -5% to -10%, efficiency +1% to +3% | [V] DOE Motor Systems Tip Sheet #9 Table 2 (general-purpose standard-efficiency motors), https://www.energy.gov/sites/prod/files/2014/04/f15/motor_tip_sheet9.pdf |
| Design voltage tolerance | Within +/-10% of nameplate | [V] same |
| PF as a fault indicator | No source found | My assessment: PF moves with load, voltage and unbalance far more than with early faults |

**Definitions.** Displacement PF = cos(phi) between fundamental voltage and current. True PF = P / S including harmonics; at or below displacement PF when current is distorted (VFD, rectifier loads). Computation: P = mean(v[n] x i[n]); S = Vrms x Irms; PF = P / S. [U: textbook.]

**CT-only node gives:** current RMS, waveform shape, harmonics (ADC-limited), load/unload timing. No phase reference, so no PF, kW, kVA or kVAR.

**Needs a voltage tap:** PF, kW, kVA, kVAR, energy. Options:
- ZMPT101B voltage module: commodity, transformer-isolated. Accuracy not verified. [U]
- ATM90E36A metering IC: datasheet claims +/-0.1% active and +/-0.2% reactive energy over a 6000:1 range with calibration, and <+/-0.5% fiducial error on Vrms, Irms, power, frequency, PF and phase angle; guaranteed for 3.0 to 3.6 V supply [S: https://www.mouser.com/datasheet/2/268/atmel_atmel_meter_atm90e36a_datasheet_eng_0402-1180595.pdf ; https://microchip.com/en-us/product/atm90e36a]. Assumes proper CTs and dividers.
- PZEM-004T: PF range 0.00 to 1.00, resolution 0.01. **Accuracy not found.** [https://www.rcscomponents.kiev.ua/datasheets/pzem-004t-info-not_case.pdf]
- SCT-013-030: vendor sheets disagree: accuracy +/-1%, non-linearity +/-1% to +/-3% [S: https://cdn.shopify.com/s/files/1/2723/6858/files/SCT013_03f54783-7b3e-4140-9ddb-cd7a5fd89547.pdf]. **No phase-shift figure found.** A hobby CT can have a phase error large enough to corrupt PF at low load. [U]
- **Non-invasive voltage sensing:** non-contact (capacitive) sensing gives presence and timing, not calibrated magnitude. No verified accuracy found. [U] A calibrated tap inside the panel needs an electrician, so it is no longer "no cutting wires".

**Safety.** Any mains connection needs isolation, a fused enclosure and a qualified installer. The CT clamp is galvanically isolated, which is why it comes first. NEPRA Power Safety Code exists (https://www.nepra.org.pk/Legislation/6-Codes/6.4%20Power%20Safety%20Code/NEPRA%20POWER%20SAFETY%20CODE%2008-12-2024.pdf); I did not read it.

#### A2. Current, imbalance, power quality

| Item | Figure | Status / source |
|---|---|---|
| Voltage unbalance definition | 100 x max deviation from average / average (NEMA MG 1 14.36.2). Example 460/467/450 V gives 1.96% | [V] ABB, https://library.e.abb.com/public/772bbffb5d6f41ffb88fc5d9da927dfd/LVD-EOTKN113U-EN_Three_Phase_Voltage_Imbalance_A.pdf |
| NEMA derating curve | MG 1 14.36 shows a factor up to 5%; text does not recommend operation above 5% | [V] same (curve is an image; numbers not extracted) |
| Recommended limit | Phase balance within 1% to avoid derating and voiding warranties | [V] DOE, https://www.energy.gov/sites/prod/files/2014/04/f15/mc-0381.pdf |
| Derating values (1.00 at 0.5% to 0.76 at 5%) | Third-party table | [S] EngineeringToolbox; verify in NEMA MG 1 |
| Current vs voltage unbalance | 6 to 10 times | [S] from DOE Tip Sheet #7 via search summary; verify (https://www.osti.gov/biblio/1056722) |
| Low-voltage effects | Torque falls with square of voltage ratio; slip rises with square; starting current 4 to 8 times full-load | [V] tip sheet #9 |
| Efficiency loss below 95% voltage | Typically 2 to 4 points | [V] mc-0381 |
| Load sizing | Run mainly at 65% to 100% load; consider replacing below 40% | [V] mc-0381 |
| VFD input unbalance | Typically only up to 3% allowed | [V] ABB note |
| Service factor, locked-rotor codes | Not verified | [U] |
| IEC 61000-2-2/2-4, EN 50160, IEEE 519, IEEE 1159 limits | Not fetched | [U] |

**Pakistan grid.** NEPRA grid-code bands: target 50 +/-0.05 Hz, frequency-sensitive 50 +/-0.2 Hz, tolerance 50 +/-0.5 Hz, contingency 49.3 to 50.5 Hz [V: https://www.nepra.org.pk/Admission%20Notices/2024/08%20Aug/2.%20Operating%20Reserves%20Policy%20-%20Annexures-.pdf]. A past enforcement case cites 49.5 to 50.5 Hz with excursions to 48.67 and 50.67 Hz and 220 kV stations falling to 170 to 180 kV [S: https://tribune.com.pk/story/1570268/entertainment]. Distribution voltage tolerance: not found.

#### A3. Motor current signature analysis (MCSA)

| Item | Figure | Status / source |
|---|---|---|
| Broken-bar sidebands | f_sb = (1 +/- 2s) f_line | [U] textbook formula. The IEEE paper cites "twice slip frequency (2sf) sidebands" as cage-defect indicators [V: Krause et al., IEEE TIM 2023, https://emsg.mit.edu/wp-content/uploads/2024/09/18_Nonintrusive_Motor_Current_Signature_Analysis.pdf] |
| dB thresholds | >50 dB below fundamental: healthy; 40 to 50 dB: one cracked bar; <40 dB: multiple (attributed to earlier literature) | [F] https://arxiv.org/pdf/2412.18227. A patent flags within ~45 dB [S: https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/6144924]; another says 30 to 40 dB below fundamental on a 30-bar motor [S: patent 12480994]. **Not a standard. Baseline each motor.** |
| Slot harmonics | Principal slot harmonic used for slip estimation (988 Hz on a 60 Hz 1.5 hp example; 559.7 Hz on a 0.25 hp example) | [V] Krause et al. |
| Sampling used in research | 8 kHz for 6 s, Blackman window; utility component notched to gain dynamic range | [V] Krause et al. |
| Frequency resolution | df = 1 / T. Sideband spacing 2sf of ~1 Hz (s = 1% at 50 Hz) needs several seconds, practically 10 s or more at steady load | [U] derived |
| Limits for a cheap node | Sidebands sit within a few Hz of a dominant 50 Hz line; dynamic range is the problem [V: Krause et al.]; ESP32 internal ADC is noisy and nonlinear [U] | |

Verdict: MCSA needs an external 16-bit ADC, 4 to 8 kHz sampling, steady load, 10 s windows and per-motor baselines. Later phase.

#### A4. Insulation and winding

| Item | Figure | Status / source |
|---|---|---|
| Minimum insulation resistance | kV + 1 megohm at 40 C (form-wound, post-1970); 4.16 kV example ~5.2 Mohm | [S] Tractian summary of IEEE 43, https://tractian.com/en/glossary/insulation-resistance-testing. IEEE 43-2013 is listed Inactive-Reserved (2024-03-21) [V: https://standards.ieee.org/ieee/43/4791] |
| Polarization index | 10-min / 1-min; 2.0 or higher generally good | [S] same; class-specific minimums not verified |
| Temperature rise by class | Average rise above 40 C ambient: B 80 K, F 105 K (100 K above 5 MW), H 125 K; hot-spot allowance 10 K (B, F) and 15 K (H) on top | [S] TU Darmstadt course slide citing IEC 60034-1, https://www.etit.tu-darmstadt.de/media/ew/rd/ew_vorlesungen/lv_cad/CAD_Dynamics_Chapter_3_20201211.pdf (checked 2026-12-21); IEC text itself not read. Resistance method; embedded detectors read about 10 K higher for class F. |
| "10 C halves insulation life" | Empirical (Montsinger 1930), Arrhenius approximation; halving interval quoted as 7 to 10 C | [F] (Sheffield result: https://sheffield.ac.uk/media/24978/download). A 2017 study found Arrhenius inadequate for thin-film traction-motor insulation [S: https://pure.coventry.ac.uk/ws/portalfiles/portal/13718209/ECCE_2017_pre_print_paper_Kostas_Gyftakis.pdf] |
| Surface vs winding | Cast-iron TEFC: 20 to 25 C below hot spot; rolled steel: 10 to 15 C; ODP: up to 60 C; Toshiba: 20 to 30 C | [S] EASA https://easa.com/resources/trade_press/when-it-comes-to-motors-how-hot-is-hot ; Toshiba https://www.toshiba.com/tic/datafiles/app_notes/Temperature_Rise_1605749858.pdf |

Non-invasive inference is indirect only: frame temperature vs load current (thermal-model residual), humidity at the motor, current imbalance. A megger test needs the motor isolated, so it is not non-invasive.

#### A5. Genset electrical

| Item | Figure | Status / source |
|---|---|---|
| ISO 8528 performance classes | G1 general, G2 voltage characteristics important, G3 severe demands, G4 user-defined; most industrial gensets meet G3 | [S] Rehlko, https://techcomm.rehlko.com/techcomm/pdf/G26-54_ISO%208528-5%20and%20Generator%20Transient%20Performance_WP.pdf |
| Steady-state frequency band | About +/-2.5%, +/-1.5%, +/-0.5% (G1, G2, G3; class mapping from a garbled table) | [S/U] Cummins, https://mart.cummins.com/imagelibrary/data/assetfiles/0058629.pdf. Steady-state limits sit in ISO 8528-5, not -1. **Verify.** |
| Steady-state voltage deviation | Not confirmed | [U] |
| Rated PF 0.8 lagging; battery voltage; wet-stacking threshold | Not verified | [U] check engine manual |
| Coolant / oil alarm values | One unattributed controller config: coolant warning 95 C, shutdown 103 C; oil pressure warning 23 psi, shutdown 15 psi. Another maker stops at 107 C | [U] / [S: Thermo King manual] |

Frequency tracks engine speed, so frequency droop under load is itself a governor/engine-health signal. [U]

---

### B. Vibration

| Item | Figure | Status / source |
|---|---|---|
| ISO 20816-3 zone boundaries A/B, B/C, C/D (mm/s RMS) | Group 1 (>300 kW; electrical shaft height H >= 315 mm): rigid 2.3 / 4.5 / 7.1; flexible 3.5 / 7.1 / 11.0. Group 2 (15 to 300 kW; 160 <= H < 315 mm): rigid 1.4 / 2.8 / 4.5; flexible 2.3 / 4.5 / 7.1 | **(secondary, standard is paywalled)** https://www.fabrico.io/blog/iso-20816-vibration-severity-zones/ ; https://vibromera.eu/glossary/iso-20816-3. One vibromera page gives conflicting values (0.71/1.8/4.5), likely wrong. Sources point to ISO 20816-3 Tables A.1/A.2. Verify. |
| ISO 20816-1 | General guidance; zone numbers are in part 3 | [S] same |
| ISO 20816-2/-4/-5/-6/-7/-8, ISO 8528-9, ISO 14694, NEMA MG 1 / IEC 60034-14, API 610/618/670 limits | Not retrieved | [U]. Europump pump-vibration guide (not read): https://www.europump.net/files/Publications/Guides/Guidelines%200n%20Pump%20Vibration%20First%20edition%20Final%20July%202013.pdf |
| Bearing fault frequencies | BPFO = (N/2) fr (1 - (d/D) cos phi); BPFI = (N/2) fr (1 + (d/D) cos phi); BSF = (D/2d) fr [1 - ((d/D) cos phi)^2]; FTF = (fr/2)(1 - (d/D) cos phi) | [S] consistent across sources, attributed to Randall and Antoni 2011: https://www.polyu.edu.hk/aae/AAEVirtualLab/modules/health-monitoring-ndt/vibration-oil.html ; https://tractian.com/en/glossary/bearing-fault-frequencies |
| Early-defect band | Envelope analysis demodulates structural resonances, typically 1 to 20 kHz; one case found the difference at 30 to 35 kHz | [S] https://community.sw.siemens.com/articles/en_US/Knowledge/Early-Detection-of-Bearing-Faults-using-Simcenter-Testlab |
| Required sampling | At least 2x the band edge: practically 40 to 50 kHz with analog anti-aliasing | [U] derived (Nyquist) |
| MPU6050 | Accelerometer sample rate 1 kHz; DLPF up to 260 Hz | [V] datasheet above |
| ADXL345 | ODR 0.1 to 3200 Hz; 3 dB bandwidth = ODR/2. **3200 and 1600 Hz ODR are recommended only with SPI at 2 MHz or faster (max SPI clock 5 MHz). Over 400 kHz I2C the maximum ODR is 800 Hz (400 Hz bandwidth); over 100 kHz I2C it is 200 Hz.** | [V] ADXL345 datasheet copy, checked 2026-12-21: https://people.ece.ubc.ca/edc/7660.jan2018/ADXL345.pdf (sections on output data rate and bandwidth, SPI, I2C). Re-check against the current analog.com sheet. |
| Crest factor, kurtosis | No verified thresholds | [U]; use relative to baseline |

**What 500 Hz can see.** On a 1500 rpm motor (25 Hz) harmonics up to ~10x fit under 250 Hz: imbalance 1x, misalignment 2x, looseness harmonics. On 3000 rpm (50 Hz) only up to ~5x. It cannot see early bearing defects, gear mesh, or valve and vane impacts. The ADXL345 extends this to about 1.6 kHz but not into the kHz resonance bands. [U: engineering judgement from the numbers above.]

**mm/s to g.** For a sinusoid, v = a / (2 pi f), so a(g) = v(mm/s) x 2 pi f / 9807. Example: 4.5 mm/s at 50 Hz is about 0.14 g RMS. Pitfalls: ISO zones are velocity RMS over about 10 Hz to 1 kHz, so one g value maps to different velocities at different frequencies; integrating MEMS acceleration drifts, so integrate in the frequency domain with a high-pass; mount resonance and orientation alter readings. [U: derived arithmetic.]

---

### C. Temperature and process variables

| Machine | Variable | Figure | Status / source |
|---|---|---|---|
| Pump | Bearing housing / sump | 93 C (200 F) outer-ring limit when sensors supplied; housings ~71 C (160 F) normal; caution 180 to 200 F, alert 200 to 250 F (generic guide, not API) | [S] https://industrialmonitordirect.com/blogs/knowledgebase/resolving-api-610-pump-bearing-temperature-test-scope ; https://pumpsandsystems.com/how-oil-viscosity-temperature-influence-bearing-function-0 ; https://machinerylubrication.com/Articles/Print/30608?id=30608. API 610 text not accessed. [U] |
| Motor | Winding rise by class | B 80 K, F 105 K, H 125 K at 40 C ambient | [S] see A4 |
| Motor | Ambient / altitude basis | 40 C and 1000 m | [U] |
| Genset | Coolant | 85 to 95 C typical; shutdown 103 to 107 C seen | [U] / [S] (see A5) |
| Genset | Exhaust | Not found | [U] |
| All | Condensation | Alarm when surface temperature nears dew point computed from SHT31 T and RH | [U] engineering practice |

Surface vs winding temperature: see A4.

---

### D. Machine-specific lists

M = must-have, G = good-to-have, N = not feasible non-invasively. Thresholds not stated were not found and are `[U]`.

#### D1. Induction motor
| Measurement | Class | Sensor | Range / alarm | Predicts | Source |
|---|---|---|---|---|---|
| Vibration velocity RMS (DE, NDE) | M | ADXL345, stud | ISO 20816-3 zones (section B) | Bearing wear, imbalance, misalignment, looseness | [S] |
| Phase current RMS, imbalance | M | 3 x SCT-013-030 | Run 65% to 100% load; voltage unbalance <= 1% | Overload, supply unbalance, winding fault | [V] DOE |
| Frame temperature | M | DS18B20 | Trend vs load; skin 10 to 30 C below winding | Cooling loss, overload, bearing heat | [S] |
| Ambient T/RH | G | SHT31 | 40 C basis | Derating, condensation | [U] |
| Voltage, PF, kW | G | ZMPT101B / ATM90E36A | PF degrades below ~50% load | Under-loading, supply issues | [V] DOE |
| Speed / slip | G | Optical tach | Slip of a few percent at rated load | Overload, rotor problem | [U] |
| Winding temperature, insulation resistance, shaft current | N | RTD, megger | kV + 1 Mohm | Insulation aging | [S] |

#### D2. Centrifugal pump
| Measurement | Class | Sensor | Predicts |
|---|---|---|---|
| Vibration at bearing housing (cavitation appears as broadband high-frequency noise) | M | ADXL345 | Bearings, cavitation, imbalance |
| Motor current vs time | M | CT | Dry run (current drops), blockage, wear |
| Bearing temperature | M | DS18B20 | Lubrication loss |
| Discharge / suction pressure | G | Pressure transducer; tapping is invasive | NPSH margin, blockage |
| Flow | G | Clamp-on ultrasonic (costly) | Wear, blockage, motor-power vs flow curve |
| Seal leakage | G | Moisture or ultrasound sensor | Seal failure |

Numeric thresholds: [U].

#### D3. Diesel genset
| Measurement | Class | Sensor | Notes |
|---|---|---|---|
| Output current, load % | M | CT on output | Low-load running, overload |
| Output voltage, frequency | M | Isolated voltage tap | ISO 8528 classes (A5) |
| Vibration | M | ADXL345 on block | Misfire, mounts, bearings |
| Fuel level | M | Tank sensor (sim only today) | Theft, run-out |
| Coolant temperature, oil pressure | M | Read from controller or engine sender (invasive) | Overheat, bearing wear |
| Battery voltage | M | ADC divider | Start failure |
| Run hours, start count | M | Derived from vibration/current | Service interval |
| Exhaust temperature | G | Clamp thermocouple | Overload, injector problems |
| Oil analysis | G | Lab sample | Wear metals |

Oil-change and analysis intervals: [U], check engine maker.

#### D4. Compressor (reciprocating / screw)
| Measurement | Class | Sensor | Notes |
|---|---|---|---|
| Motor current across load/unload cycle | M | CT | Duty cycle, leaks (more load time), valve wear |
| Vibration | M | ADXL345 | Recip valves and rods; screw bearings |
| Discharge temperature | M | Contact probe on line | Overheat, air-end wear |
| Discharge and oil pressure | M | Pressure transducer (invasive) | Filter, leaks |
| Oil temperature (screw) | M | Probe | Cooler fouling |
| Run/load hours | G | Derived | Service |
| Valve temperature (recip) | G | Surface probes | Valve leak |

Thresholds and ISO 20816-8: [U].

#### D5. Chiller
| Measurement | Class | Sensor |
|---|---|---|
| Chilled-water supply and return delta-T | M | Two contact probes on pipes |
| Compressor current | M | CT |
| Condenser and evaporator approach temperatures | M | Contact probes |
| Ambient T/RH | M | SHT31 |
| Condenser and evaporator pressure | G (invasive) | Pressure transducer |
| Superheat / subcooling | G | Needs pressure and temperature |
| Vibration | G | Compressor housing |

Fouling and charge: a NIST model-based method detected condenser fouling and refrigerant under/overcharge at fault levels of 20% or more, and evaporator fouling and liquid-line restriction at 30% or more [S: https://www.nist.gov/node/626916]. A patent compares condenser pressure with a load-dependent expectation [S: https://patents.google.com/patent/US5083438]. ASHRAE typical approach, superheat and subcooling values: not found.

#### D6. Cold storage
| Measurement | Class | Sensor | Limit / source |
|---|---|---|---|
| Air temperature (several points) | M | DS18B20 / SHT31 | Chilled at or below 5 C (41 F) [S: FDA Food Code summaries, https://fda.gov/media/164194/download]; frozen -18 C or colder [V: Codex CXP 8, https://www.fisheries.noaa.gov/s3/2023-12/CXP-CAC-RCP8.pdf]. An FAO guide uses 0 to +5 C for susceptible products [S] |
| Compressor current, duty cycle | M | CT | Rising duty cycle suggests fouling, leaks, door abuse |
| Door-open time | M | Reed switch | Product risk, load |
| Power-failure recovery time | M | Derived | Product risk under load-shedding |
| Evaporator-fan current | G | CT | Fan failure |
| Defrost cycle | G | Derived from current and temperature | Heater failure |
| Humidity | G | SHT31 | Ice build-up |

#### D7. Storage
Level, temperature, humidity and door state. Tank level non-invasively is possible with a lid-mounted ultrasonic sensor [U]. No rotating-machine diagnostics apply.

---

### E. Other sensing

| Technique | Cost class | Non-invasive? | Catches early | Source |
|---|---|---|---|---|
| Airborne / contact ultrasound | Medium | Yes (handheld or magnet) | Stage-1 bearing defects, lubrication, leaks. One source calls it the only widely available technique for stage-1 defects | [S] https://plantservices.com/monitoring/condition-based-maintenance/article/11290211/modalities-impacting-the-p-f-curve ; ISO 29821 [U] |
| Infrared thermography | Medium to high | Yes | Hot connections; bearing heat is a late indicator | [S] same; ISO 18434-1 [U] |
| Oil analysis, wear debris | Low per sample | Sampling is invasive | Wear metals; one example shows weeks before vibration | [S] |
| Speed / slip estimate | Low | Yes (tach or current) | Overload, rotor faults | [V] Krause et al. |
| Stray magnetic flux | Medium | Yes | Rotor, stator, eccentricity | [U] |
| VFD shaft voltage / bearing currents | Medium | Partly | EDM bearing damage | [U] |

---

### F. Prognostics and P-F

| Item | Figure | Status / source |
|---|---|---|
| P-F interval | Time from detectable potential failure (P) to functional failure (F); days, weeks or months depending on method | [S] https://maintworld.com/Applications/Maximizing-the-P-F-Interval-Through-Condition-Based-Maintenance |
| Inspection interval rule | Shorter than P-F; half of P-F usually acceptable | [S] same ([F] RCM practice) |
| Earliness order | Ultrasound and oil before vibration; temperature late | [S] Plant Services link above |
| Typical P-F per failure mode | No verified table found | [U]. Do not quote numbers. |
| ISO 13373, 17359, 13381-1, 55000 | Titles only; content not retrieved | [U] |

Suggested cadence (engineering judgement, [U]): vibration and current features every 1 to 10 s, stored as minute aggregates; temperature every 10 to 60 s; raw bursts for FFT once or twice per hour.

---

### G. Feasibility in Pakistan on a cheap ESP32 node

| Sensor | Commodity? | Note |
|---|---|---|
| SCT-013-030 | Yes | +/-1% to 3% nonlinearity (vendor dependent); no phase spec; needs burden and bias; ESP32 ADC noise |
| DS18B20 | Yes | Needs good thermal coupling |
| ADXL345 | Yes | 3.2 kHz ODR, I2C/SPI |
| ZMPT101B | Yes | Accuracy not verified |
| PZEM-004T | Yes | Gives PF and kW; accuracy not found; needs mains wiring |
| ATM90E36A | Chip / module | Metering-grade claims need calibration and a proper front end |

Grid effects: sags, swells and frequency drift change current and PF, so correlate alerts with measured voltage; a load-shedding restart gives inrush of 4 to 8 times full-load current [V: tip sheet #9], which is not a fault; recovery time after power return is a useful cold-storage metric. Mains work needs isolation, a fused enclosure and a qualified installer.

---

## 4. What our current hardware can and cannot do

| Sensor | Can do | Cannot do |
|---|---|---|
| MPU6050 (1 kHz accel rate, DLPF to 260 Hz [V]) | Overall RMS, 1x to ~5x harmonics, run/stop, imbalance and looseness trend | Early bearing defects, envelope analysis, accurate mm/s |
| ADXL345 (3.2 kHz ODR and ~1.6 kHz BW only over SPI at 2 MHz or faster; 800 Hz ODR, ~400 Hz BW on 400 kHz I2C [V]) | Wider harmonic range, high-frequency broadband RMS | Envelope analysis in kHz resonance bands |
| DS18B20 | Bearing and frame temperature trend | Winding temperature (10 to 30 C offset [S]) |
| SHT31 | Ambient T, RH, dew-point risk | Internal machine state |
| INA219 | DC rig current and voltage | AC mains |
| SCT-013-030 | Load current RMS, duty cycle, run/stop, imbalance (3 clamps) | PF, kW, kVA, kVAR |
| Fuel-level sensor (simulated) | Fuel-theft rule once real | Nothing real until bought |

**Cheapest next 3 sensors:**
1. **SCT-013-030 clamps (three on the main test motor).** Cheapest, isolated, no wire cutting. Gives load, duty cycle and imbalance for motors, pumps, compressors, chillers, cold storage and gensets.
2. **ADXL345 on a stud mount, replacing the MPU6050 on production nodes.** Vibration is still the main failure predictor. Bandwidth roughly triples (500 Hz sampling, 250 Hz Nyquist, to 1.6 kHz) only if the ADXL345 is wired on SPI at 2 MHz or faster; on I2C it is about 400 Hz.
3. **Isolated voltage input (ZMPT101B, or an ATM90E36A module).** Turns the CT into kW, PF and kVA, and gives voltage and frequency for genset monitoring and grid-event gating. Budget a calibration step and an electrician for the tap.

After these: a magnetic reed door switch (cold storage) and an optical tach.

---

## 5. Numbers to double-check before quoting

- ISO 20816-3 zone limits and group definitions (secondary only).
- ISO 20816-2/-4/-5/-6/-7/-8, ISO 8528-9, ISO 14694, NEMA MG 1 / IEC 60034-14, API 610/618/670 limits (not retrieved).
- ISO 8528-5 class tolerances, frequency and voltage (partial, garbled).
- NEMA MG 1 derating factor values; the 6 to 10 times current-unbalance ratio.
- Motor PF at no load and full load (0.2 to 0.3; 0.8 to 0.9).
- PF and kW accuracy of PZEM-004T and ZMPT101B; SCT-013 phase error.
- IEC 60034-1: class rises and 40 C ambient are now [S] (university slide citing the standard); 1000 m altitude and IEEE 43 PI values still unchecked.
- IEC 61000-2-2/2-4, EN 50160, IEEE 519, IEEE 1159 limits.
- MCSA dB thresholds (folklore) and the 10 C rule (folklore).
- Genset coolant and oil alarm values, wet-stacking load threshold, exhaust temperature.
- API bearing temperature and vibration limits.
- Chiller approach, superheat and subcooling norms.
- P-F interval durations per failure mode.
- Pakistan distribution voltage tolerance.
- ADXL345 ODR, bandwidth and interface limits are now [V] from a datasheet copy; noise, range and the current-revision datasheet are still unchecked.
- FDA 41 F (5 C) comes from summaries of the Food Code; check the Food Code itself.

---

## 6. Sources

- DOE, Determining Electric Motor Load and Efficiency: https://www.energy.gov/sites/prod/files/2014/04/f15/10097517.pdf
- DOE Motor Systems Tip Sheet #9: https://www.energy.gov/sites/prod/files/2014/04/f15/motor_tip_sheet9.pdf
- DOE fact sheet (voltage unbalance, power factor): https://www.energy.gov/sites/prod/files/2014/04/f15/mc-0381.pdf
- DOE Tip Sheet #7 (OSTI landing page): https://www.osti.gov/biblio/1056722
- ABB, Three-Phase Voltage Imbalances: https://library.e.abb.com/public/772bbffb5d6f41ffb88fc5d9da927dfd/LVD-EOTKN113U-EN_Three_Phase_Voltage_Imbalance_A.pdf
- Krause et al., Nonintrusive MCSA, IEEE TIM 2023: https://emsg.mit.edu/wp-content/uploads/2024/09/18_Nonintrusive_Motor_Current_Signature_Analysis.pdf
- arXiv 2412.18227 (MCSA dB gaps): https://arxiv.org/pdf/2412.18227
- MPU-6000/6050 datasheet: https://alliance.seas.upenn.edu/~medesign/wiki/uploads/Guides/MPU6050_datasheet.pdf
- ADXL345: https://www.analog.com/en/products/adxl345.html
- ATM90E36A: https://microchip.com/en-us/product/atm90e36a
- ISO 20816 zones (secondary): https://www.fabrico.io/blog/iso-20816-vibration-severity-zones/ ; https://vibromera.eu/glossary/iso-20816-3
- Rehlko ISO 8528-5 white paper: https://techcomm.rehlko.com/techcomm/pdf/G26-54_ISO%208528-5%20and%20Generator%20Transient%20Performance_WP.pdf
- Cummins ISO 8528-5 table: https://mart.cummins.com/imagelibrary/data/assetfiles/0058629.pdf
- EASA motor temperature: https://easa.com/resources/trade_press/when-it-comes-to-motors-how-hot-is-hot
- Toshiba temperature rise note: https://www.toshiba.com/tic/datafiles/app_notes/Temperature_Rise_1605749858.pdf
- Tractian insulation resistance (IEEE 43 summary): https://tractian.com/en/glossary/insulation-resistance-testing
- IEEE 43 status: https://standards.ieee.org/ieee/43/4791
- Bearing frequencies: https://tractian.com/en/glossary/bearing-fault-frequencies ; https://www.polyu.edu.hk/aae/AAEVirtualLab/modules/health-monitoring-ndt/vibration-oil.html
- Siemens early bearing detection: https://community.sw.siemens.com/articles/en_US/Knowledge/Early-Detection-of-Bearing-Faults-using-Simcenter-Testlab
- P-F interval: https://maintworld.com/Applications/Maximizing-the-P-F-Interval-Through-Condition-Based-Maintenance ; https://plantservices.com/monitoring/condition-based-maintenance/article/11290211/modalities-impacting-the-p-f-curve
- Codex quick-frozen code: https://www.fisheries.noaa.gov/s3/2023-12/CXP-CAC-RCP8.pdf ; FDA Food Code material: https://fda.gov/media/164194/download
- NEPRA operating reserves annex: https://www.nepra.org.pk/Admission%20Notices/2024/08%20Aug/2.%20Operating%20Reserves%20Policy%20-%20Annexures-.pdf
- NEPRA enforcement coverage: https://tribune.com.pk/story/1570268/entertainment
- Chiller FDD (NIST): https://www.nist.gov/node/626916
- SCT-013 datasheet copy: https://cdn.shopify.com/s/files/1/2723/6858/files/SCT013_03f54783-7b3e-4140-9ddb-cd7a5fd89547.pdf
- PZEM-004T info: https://www.rcscomponents.kiev.ua/datasheets/pzem-004t-info-not_case.pdf
