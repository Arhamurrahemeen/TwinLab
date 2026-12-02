import asyncio
import logging
import re
from datetime import datetime

from dateutil import parser as _dateutil
from influxdb_client import InfluxDBClient
from influxdb_client.client.util import date_utils
from influxdb_client.client.query_api import QueryApi
from config import settings

log = logging.getLogger("twinlab.influx")

# influxdb_client falls back to dateutil for every _time/_start/_stop cell: two-thirds of a
# query's wall time (profiled). Stdlib fromisoformat is ~20x faster; datetime holds microseconds,
# so trim Influx's nanosecond fraction first (dateutil truncated it too).
_NS_FRACTION = re.compile(r"(?<=\.\d{6})\d+")   # digits past microseconds


def _parse_rfc3339(s: str) -> datetime:
    try:
        return datetime.fromisoformat(_NS_FRACTION.sub("", s))
    except ValueError:
        return _dateutil.parse(s)


date_utils.get_date_helper().parse_date = _parse_rfc3339

_client: InfluxDBClient = None
_query_api: QueryApi = None


def get_query_api() -> QueryApi:
    global _client, _query_api
    if _query_api is None:
        _client = InfluxDBClient(
            url=settings.influx_url,
            token=settings.influx_token,
            org=settings.influx_org,
            timeout=10_000,   # ms; a wedged InfluxDB must not tie up worker threads forever
        )
        _query_api = _client.query_api()
        log.info("[InfluxDB] Client ready")
    return _query_api


def close_influx():
    global _client
    if _client:
        _client.close()
        log.info("[InfluxDB] Disconnected")


def ping_influx() -> bool:
    try:
        get_query_api()
        return bool(_client.ping())
    except Exception:
        return False


# influxdb_client is sync and parses responses in pure Python (holds the GIL). Unbounded
# parallel queries starved the event loop (live WS pushes, /fleet); cap how many run at once.
_query_slots = asyncio.Semaphore(3)


async def run_blocking(fn, *args, **kwargs):
    """Run a sync InfluxDB call in a worker thread, at most 3 at a time."""
    async with _query_slots:
        return await asyncio.to_thread(fn, *args, **kwargs)


if __name__ == "__main__":
    from datetime import timezone
    d = _parse_rfc3339("2026-12-02T17:30:48.123456789Z")
    assert d == datetime(2026, 12, 2, 17, 30, 48, 123456, tzinfo=timezone.utc), d
    assert _parse_rfc3339("2026-12-02T17:30:48Z").tzinfo is not None
    assert _parse_rfc3339("2026-12-02T17:30:48.5+05:00").utcoffset().total_seconds() == 18000
    print("[influx] self-check passed")
