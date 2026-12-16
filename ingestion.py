"""
TwinLab ingestion service
Subscribes to all MQTT sensor topics and writes to InfluxDB
"""

import json
import time
import paho.mqtt.client as mqtt
from influxdb_client import InfluxDBClient, Point
from influxdb_client.client.write_api import WriteOptions

# ── Config ──────────────────────────────────────────────
MQTT_HOST   = "localhost"
MQTT_PORT   = 1883
MQTT_TOPIC  = "twinlab/#"

INFLUX_URL   = "http://localhost:8086"
INFLUX_TOKEN = "twinlab-super-secret-token"
INFLUX_ORG   = "twinlab"
INFLUX_BUCKET = "twinlab"

MAX_CLOCK_SKEW_MS = 24 * 3600 * 1000   # a device ts further off than this is not wall-clock time

# ── InfluxDB client ─────────────────────────────────────
influx = InfluxDBClient(url=INFLUX_URL, token=INFLUX_TOKEN, org=INFLUX_ORG, timeout=10_000)

# Batched background writes: one HTTP request per ~second instead of one per reading on the
# MQTT thread (a slow InfluxDB used to back up the whole MQTT queue). Retries with backoff.
def on_write_error(conf, data, exc):
    print(f"[ERROR] InfluxDB batch write failed: {exc}")

def on_write_retry(conf, data, exc):
    print(f"[RETRY] InfluxDB write: {exc}")

write_api = influx.write_api(
    write_options=WriteOptions(batch_size=500, flush_interval=1_000, jitter_interval=0,
                               retry_interval=2_000, max_retries=5, max_retry_delay=30_000),
    error_callback=on_write_error,
    retry_callback=on_write_retry,
)

def parse_topic(topic: str):
    """
    Expected format: twinlab/device/{device_id}/sensor/{sensor_name}
    Returns (device_id, sensor_name) or None if malformed
    """
    parts = topic.split("/")
    if len(parts) == 5 and parts[0] == "twinlab" and parts[1] == "device" and parts[3] == "sensor":
        return parts[2], parts[4]
    return None, None

def on_connect(client, userdata, flags, rc):
    if rc == 0:
        print(f"[MQTT] Connected. Subscribing to {MQTT_TOPIC}")
        client.subscribe(MQTT_TOPIC)
    else:
        print(f"[MQTT] Connection failed with code {rc}")

def on_message(client, userdata, msg):
    topic   = msg.topic
    device_id, sensor_name = parse_topic(topic)

    if not device_id:
        print(f"[SKIP] Unrecognised topic: {topic}")
        return

    try:
        payload = json.loads(msg.payload.decode())
        value   = float(payload["value"])
        unit    = payload.get("unit", "")
        ts_ms   = int(payload.get("ts") or 0)
    except (json.JSONDecodeError, KeyError, ValueError, TypeError, UnicodeDecodeError) as e:
        print(f"[ERROR] Bad payload on {topic}: {e}")
        return

    # A node whose SNTP sync failed stamps boot-relative ms (~1970): InfluxDB drops those
    # points outside retention and the charts go blank. Fall back to receive time.
    now_ms = int(time.time() * 1000)
    if abs(now_ms - ts_ms) > MAX_CLOCK_SKEW_MS:
        if ts_ms:
            print(f"[CLOCK] {device_id} ts {ts_ms} is not wall-clock time, using receive time")
        ts_ms = now_ms

    point = (
        Point("sensor_reading")
        .tag("device_id", device_id)
        .tag("sensor", sensor_name)
        .tag("unit", unit)
        .field("value", value)
        .time(ts_ms * 1_000_000)  # InfluxDB expects nanoseconds
    )

    try:
        write_api.write(bucket=INFLUX_BUCKET, org=INFLUX_ORG, record=point)
        print(f"[OK] {device_id}/{sensor_name} = {value} {unit}")
    except Exception as e:
        print(f"[ERROR] InfluxDB write failed: {e}")

# ── Start ────────────────────────────────────────────────
client = mqtt.Client()
client.on_connect = on_connect
client.on_message = on_message

client.reconnect_delay_set(min_delay=1, max_delay=30)

print("[TwinLab] Starting ingestion service...")
delay = 1
while True:   # broker not up yet (e.g. docker still starting): retry instead of crashing
    try:
        client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)
        break
    except OSError as e:
        print(f"[MQTT] Broker unreachable ({e}), retrying in {delay}s")
        time.sleep(delay)
        delay = min(delay * 2, 30)

try:
    client.loop_forever(retry_first_connection=True)   # reconnects by itself after a drop
except KeyboardInterrupt:
    pass
finally:
    write_api.close()   # flush the pending batch so Ctrl+C loses nothing
    influx.close()
    print("[TwinLab] Ingestion stopped")
