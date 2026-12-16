# twinlab_node_v1 — strap-on hardware node

ESP32 + MPU6050 + DHT22. Joins WiFi and publishes straight to Mosquitto on the locked
TwinLab MQTT contract. This is the node that goes on a customer machine.

## What it publishes

`twinlab/device/<TL-xxxxxx>/sensor/<sensor>` → `{"value": 24.6, "unit": "C", "ts": <epoch ms>}`

| Sensor | Unit | Every | Source |
| :--- | :--- | :--- | :--- |
| `accel_x`, `accel_y`, `accel_z` | g | 1 s | MPU6050, ±8 g, sampled at 100 Hz |
| `vibration` | g | 1 s | EMA of the accel magnitude minus 1 g (time constant ~1 s) |
| `temperature` | C | 5 s | DHT22 (read every 2 s) |
| `humidity` | % | 5 s | DHT22 |

The device ID is generated from the chip's MAC at boot (`TL-` + last 3 MAC bytes, e.g. `TL-B49244`).
Flash the same binary to any number of boards. Each one gets its own ID.
`ts` comes from SNTP (`pool.ntp.org`). Until the clock syncs, `ts` is left out and
`ingestion.py` stamps the reading with server time.

Thresholds, alerts and run/stop detection all live in the backend, not in the firmware.

## Wiring

| Part | Pin | ESP32 |
| :--- | :--- | :--- |
| MPU6050 | VCC / GND | 3V3 / GND |
| | SDA | GPIO 21 |
| | SCL | GPIO 22 |
| | AD0 | GND or open (address `0x68`) |
| DHT22 | VCC / GND | 3V3 / GND |
| | DATA | GPIO 4, **plus a 4.7k–10k pull-up to 3V3** (the internal pull-up is too weak) |

On boot the firmware checks the I2C bus and logs what's wrong. *"neither line is pulled up"*
means the module has no power. *"one line floating"* means a signal wire is loose.

## Configure

```powershell
copy main\secrets.h.example main\secrets.h
```

Fill in `WIFI_SSID`, `WIFI_PASSWORD`, `MQTT_HOST` and `MQTT_PORT` (1883).
`MQTT_HOST` must be the **laptop's LAN IP** (`ipconfig`), never `localhost`.
There is no `DEVICE_ID` setting; the MAC provides it. `secrets.h` is gitignored.

## Build & flash (ESP-IDF 6.x)

Use a terminal **without** the TwinLab `.venv` active (run `deactivate` first). Otherwise the
activation script loses cmake/ninja from PATH and `idf.py build` fails with *"cmake" must be available on the PATH*.

```powershell
cd D:\TwinLab_v2\firmware\twinlab_node_v1
. C:\Espressif\tools\Microsoft.v6.0.2.PowerShell_profile.ps1   # activate ESP-IDF in this shell
idf.py set-target esp32      # first time only
idf.py build
idf.py -p COM<N> flash monitor
```

No managed components. MQTT is a ~70-line publish-only 3.1.1 client over an lwip socket
in `main.c` (QoS 0, no TLS, no subscribe), because esp-mqtt isn't present in every IDF 6.0 install.

## Check it's live

```powershell
docker exec twinlab-mqtt mosquitto_sub -t "twinlab/#" -v
```

Then register the device: dashboard → **+** → discover unregistered devices → pick `TL-xxxxxx`.

## Known limits

- The vibration alert threshold and `VIB_RUNNING_G` (run/stop) are **uncalibrated
  placeholders**, because no node has been mounted on a spinning machine yet.
- No fuel sensor or CT clamp, so fuel-theft and overload alerts are simulator-only.
- The broker is anonymous and unencrypted (fine for the MVP on a LAN).
