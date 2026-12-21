# Mid report audit — 2026-12-21

Audited `TwinLab_FYDP_Mid_Report.docx` against the department template and against the repo and vault evidence.
The corrected copy is `TwinLab_FYDP_Mid_Report_audited.docx` (same folder; original untouched).

## Corrected in the copy
| Where | Was | Now | Evidence |
|---|---|---|---|
| Fig 3.1, layer L3 | topic `twinlab/{env}/{asset_type}/{asset_id}/{metric}` | `twinlab/device/{device_id}/sensor/{sensor_name}` | CLAUDE.md §4 (locked contract) |
| Fig 3.1, layer L5 | "threshold / ISO limit alert engine" | "threshold alert engine" | no ISO 20816 code in `backend/` |
| 3.4 | "threshold/ISO limit engine ... always alarms at F" | threshold alert engine, alarms at a machine limit; ISO zones not yet implemented | `backend/` grep |
| 3.3 | five twin functions in present tense | functions 1, 3, 5 implemented; kinematic model and maintenance loop designed, not built | no BPFO/BPFI or maintenance code in `backend/` |
| 3.3 | "suspected fault location highlighted" | "the part carrying a deviating sensor is highlighted" | scope 1.2 excludes locating the failing sub-part |
| 5.5, Table 4.1 | OpenSCAD | OpenCAD | `assets/models-detailed/README.md` |
| Table 4.1 | "FreeRTOS tasks and queues" | "on FreeRTOS" | node_v1 has 1 task, 0 queues; rig_v1 has none |
| Table 6.2 row 2 | "current sensor working" | INA219 fitted on the rig but not yet read by the rig firmware | vault tags INA219 `[Assumed]`; `twinlab_rig_v1` publishes no current |
| 5.5 | (silent) | one sentence: the chiller in the demo plant is outside scope, shown only to fill the hall | Fig 5.4 shows CH-01; scope excludes chillers |

## Verified, no change needed
94 backend tests; simulator row (50.4 h, 0 false P-points, 3.1 h lead, 4-7 % severity, RMS alarm never fires for looseness/bearing wear);
live run (151 windows, 0 P-points in 30, index 0.12-0.17, P-point 6-8 s, recovery ~0.65, the `mean` vs raw bug);
rig drift (RMS ±3 %, peak -19 %, crest -17.5 %, kurtosis -17.6 % over 18.6 min); tach 0-845 rpm vs ~3,000; I2C drop-outs 3 in ~2 h;
150 rig windows (120/30); P-point defaults (0.5, 5 of 8), F = 0.2, Theil-Sen; CWRU split by file and load, 36 fault + 1 healthy test recording;
Figs 5.2-5.4 match their captions; refs 1-15 match `02_Architecture.md`; ref [5] title and the 31 Oct 2024 closure confirmed on the AWS blog;
ADXL345 bandwidth = ODR/2 and the SPI requirement (datasheet).

## Needs a decision from you (not changed)
1. **Fig 5.2 shows "OmniteX Lab"** (plant tab and the rig tile). Vault rule: no OmniteX branding in the report. Rename the rig's plant in the registry and retake the shot.
2. **Placeholders remain:** Fig 5.1 (rig photo) and Fig 5.5 (Android screens). No Android capture exists (no `adb` here).
3. **Table 7.1 owners and dates** are `[Assumed]` in the vault ("the team must agree before it goes in the report").
4. **INA219:** the report still lists it as a rig sensor (true as equipment). Confirm whether it is wired and read.
5. **NK logo on the cover:** the NK letter makes NK's name confidential and requires written approval for any use in the report. Confirm the logo is covered, or remove it.
6. **Supervisor designations** are not recorded (template shows "Assistant Professor, ... DUET"). Cover has name only.
7. **Template has a Turnitin originality report at the end.** The report has none. Likely needed at final, not mid; confirm with the FYDP Coordinator.
8. **TOC, list of figures and list of tables are typed text, not Word fields.** I could not render the file here (no Word or LibreOffice), so I did not check the page numbers. Open in Word, skim the page numbers, and fix by hand or rebuild as a real TOC.
9. The abbreviations list omits terms used in the text (WP/WK/EP, LSTM, MCU, TVS/ESD).
10. Ref [3] (PKR 4 lac/h) is a personal communication; the Defense_Log says be ready to state the source and permission.


## Update 2026-12-21 (after your answers)
- NK written approval exists (you confirmed). The scope is not recorded: the report still says "subject to written approval" in O5, Table 3.2, Table 6.2 row 3, Table 7.1, Gantt row 3, Sec 7.3 and WP5. Update once you tell me what it covers and its date.
- No OmniteX anywhere: Fig 5.2 retaken with the rig's plant renamed "Bench Lab". The LaTeX source and the compiled PDF contain no "OmniteX".
- INA219 is not wired: removed from the rig description (Sec 5.2, Table 4.1, Table 6.2, Fig 5.1 caption, Fig 3.1).
- Android screenshot (Fig 5.5) and rig photo (Fig 5.1) are left as placeholders.
- LaTeX source is in `docs/mid-report/latex/` (build: `pdflatex main.tex` twice). It is the preferred source from now on; the .docx copy is no longer updated.

## Update 2026-12-21 (evening): external review applied

- CWRU sampling-rate bug confirmed in the repo files (healthy files 97-100 hold about 484k samples for 10 s, fault files about 122k). `scripts/engine_eval.py` now resamples each file from its own rate; both profiles re-run. Corrected: 0.935 +/- 0.005 (3.2 kHz, RMS 0.791) and 0.904 +/- 0.011 (500 Hz, RMS 0.745). The old 0.979 / 1.000 results are withdrawn (`docs/eval/withdrawn-single-rate/`) and disclosed in report Section 6.1.
- Report text corrected: abstract, 1.1 (27 h is a global Siemens survey), P2/P5, gap statement, 2.3 and Table 2.1 (Brito et al. 2025 added, verified from the paper), Kolok 2 Hz is a streaming rate and the paper quotes both 73 % and 93.4 %, CT/ADC clip at about 17 A, rig fault classes, 5.1, Fig 5.2 and 5.3 captions, 6.1, 6.4, Table 6.2 row 6, 7.1, EP1, EP2.
- References: now 19 (Brito added, vendors split into four). Augury and SAP could not be opened by script (HTTP 403); their access dates are left as "[date to be added]".
- Not changed: 1.2 and 1.4 both contain "scope" because the university template has both headings.
