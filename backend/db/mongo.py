import logging

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING, DESCENDING

from config import settings

log = logging.getLogger("twinlab.mongo")

_client: AsyncIOMotorClient = None


async def connect_mongo():
    global _client
    # Fail fast: with the 30 s default a stopped Mongo hung every request for half a minute
    _client = AsyncIOMotorClient(settings.mongo_uri, serverSelectionTimeoutMS=3000, connectTimeoutMS=3000)
    log.info("[Mongo] Client ready")
    await ensure_indexes()


async def ensure_indexes():
    """Idempotent. Log-and-continue: a duplicate device_id already in the DB must not stop the backend."""
    db = get_db()
    specs = [
        (db.devices, [("device_id", ASCENDING)], {"unique": True}),
        (db.alerts, [("device_id", ASCENDING), ("created_at", DESCENDING)], {}),
        (db.alerts, [("created_at", DESCENDING)], {}),
        (db.push_tokens, [("token", ASCENDING)], {"unique": True}),
        (db.sim_control, [("device_id", ASCENDING)], {"unique": True}),
    ]
    for col, keys, opts in specs:
        try:
            await col.create_index(keys, **opts)
        except Exception as e:
            log.error(f"[Mongo] index {col.name}{keys} not created: {e}")


async def ping() -> bool:
    try:
        await _client.admin.command("ping")
        return True
    except Exception:
        return False


async def close_mongo():
    if _client:
        _client.close()
        log.info("[Mongo] Disconnected")


def get_db() -> AsyncIOMotorDatabase:
    return _client[settings.mongo_db]
