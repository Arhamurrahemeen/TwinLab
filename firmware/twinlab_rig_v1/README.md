# twinlab_rig_v1 — exhibition motor rig

ESP32 + MPU6050 + SHT31 + LM393 tachometer on a 775 DC motor. A PWM knob sets the motor
speed (the ESP32 does not drive the motor). This is the demo rig for stalls and pitches:
turn the knob and the twin's RPM and vibration change live.

## What it publishes

`twinlab/device/<TL-xxxxxx>/sensor/<sensor>`, once per ~1.3 s window:

| Sensor | Unit | Source |
| :--- | :--- | :--- |
| `rpm` | rpm | LM393 slot sensor; edge-to-edge timing, debounced above `MAX_RPM` (20 000) |
| `vibration` | g | RMS of the accel magnitude, gravity removed, 512 samples at 500 Hz (±4 g) |
| `temperature` | C | SHT31 (CRC-checked) |
| `humidity` | % | SHT31 |
| `vib_peak` | g | peak of the 3-axis deviation vector in the window |
| `vib_crest` | - | peak / RMS |
| `vib_kurtosis` | - | 4th-moment shape (impacting, looseness, wear) |
| `vib_1x`, `vib_2x`, `vib_3x` | g | vibration amplitude at 1x / 2x / 3x the tach speed (skipped when rpm is 0 or the harmonic is above 0.95 x Nyquist = 237 Hz) |
| `vib_resid` | - | share of vibration energy *not* in the 1x-3x bands |

The `vib_*` window features (Phase 26, `main/vibfeat.h`) feed the FYDP twin + engine on the laptop
(`backend/engine/`). `vibfeat.h` is header-only C with no ESP-IDF dependency; `tests/engine/test_firmware_vibfeat.py`
compiles it on the host and checks it against the Python reference. At 500 Hz sampling they see imbalance and
looseness, **not** early bearing defects (those live in the kHz band).

The device ID comes from the MAC (`TL-xxxxxx`), as on the node. Every window also prints
one serial line:

```
[TL-B49244] RPM 600 | Vib RMS 0.012 g | Peak 0.035 g | Temp 27.40 C | RH 55.2 %
```

Firmware from Phase 26 on also prints `| Crest 3.25 | Kurt 3.10 | 1x 0.0500 | 2x 0.0100 | 3x nan | Res 0.190` after `Peak` (`nan` = not available this window). `serial_bridge.py` parses both formats.

## Two modes: `RIG_WIFI` in `main/main.c`

| `RIG_WIFI` | Data path | Use when |
| :--- | :--- | :--- |
| `0` (default) | USB serial → `serial_bridge.py` on the laptop → MQTT | Exhibition halls with no usable WiFi, or captive portals |
| `1` | Board joins WiFi → SNTP → MQTT directly | Stable WiFi on the same LAN as the laptop |

**USB mode:** flash, plug the rig into the laptop, close `idf.py monitor` (it holds the port), then:

```powershell
.venv\Scripts\python serial_bridge.py COM<N>     # from repo root; needs pyserial (in requirements.txt)
```

The bridge stamps `ts` with the laptop clock and publishes to `localhost:1883`.

## Wiring

| Part | Pin | ESP32 |
| :--- | :--- | :--- |
| MPU6050 | VCC / GND | 3V3 / GND |
| | SDA / SCL | GPIO 21 / GPIO 22 (shared bus) |
| | AD0 | GND or open (`0x68`) |
| SHT31 | VCC / GND | 3V3 / GND |
| | SDA / SCL | GPIO 21 / GPIO 22 (shared bus) |
| | ADDR | GND (`0x44`); if tied high, set `SHT_ADDR` to `0x45` |
| LM393 tach | VCC / GND | 3V3 / GND |
| | DO | GPIO 34 (input-only pin, so the module's own pull-up must be present) |
| 775 motor | — | Its own supply through the PWM speed knob. **Not** connected to the ESP32 |

The internal I2C pull-ups are enabled. Add external 4.7k pull-ups if the leads are long.
Set `TACH_SLOTS` to the number of slots in the encoder disc (default 1).

## Configure

```powershell
copy main\secrets.h.example main\secrets.h
```

Needed even in USB mode, because `main.c` always includes it. For `RIG_WIFI 1`, fill in
`WIFI_SSID`, `WIFI_PASSWORD`, `MQTT_HOST` (laptop LAN IP, never `localhost`) and `MQTT_PORT`.

## Build & flash (ESP-IDF 6.x)

Use a terminal **without** the TwinLab `.venv` active (run `deactivate` first). Otherwise the
activation script loses cmake/ninja from PATH and `idf.py build` fails with *"cmake" must be available on the PATH*.

```powershell
cd firmware\twinlab_rig_v1
. C:\Espressif\tools\Microsoft.v6.0.2.PowerShell_profile.ps1
idf.py set-target esp32      # first time only
idf.py build
idf.py -p COM<N> flash monitor
```

## Self-healing

- MPU6050 reads no gravity (chip reset or a loose wire): the firmware logs it, resets the I2C bus and re-inits the sensor.
- SHT31 read or CRC fails: the firmware resets the bus and retries on the next window.
- MQTT drops (WiFi mode): it reconnects every 3 s. A dead broker can stall one window by up to 5 s.

## Known limits

- MPU vibration on a rig mount isn't calibrated against a reference sensor; use it for trends, not absolute g.
- WiFi mode has no TLS and no broker auth (MVP).
