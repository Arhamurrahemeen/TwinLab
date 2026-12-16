import asyncio
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

log = logging.getLogger("twinlab.ws")
router = APIRouter()

SEND_TIMEOUT_S = 2.0   # a stalled client (phone on bad signal) must not hold up everyone else's live feed


class ConnectionManager:
    def __init__(self):
        self._connections: dict[str, set[WebSocket]] = {}

    async def connect(self, device_id: str, ws: WebSocket):
        await ws.accept()
        self._connections.setdefault(device_id, set()).add(ws)
        log.info(f"[WS] Client connected - device={device_id} ({self.count()} open)")

    def disconnect(self, device_id: str, ws: WebSocket):
        bucket = self._connections.get(device_id)
        if bucket is not None and ws in bucket:
            bucket.discard(ws)
            if not bucket:
                self._connections.pop(device_id, None)
            log.info(f"[WS] Client disconnected - device={device_id} ({self.count()} open)")

    def count(self) -> int:
        return sum(len(b) for b in self._connections.values())

    async def broadcast(self, device_id: str, data: dict):
        clients = list(self._connections.get(device_id, ()))
        if not clients:
            return

        async def send(ws: WebSocket):
            try:
                await asyncio.wait_for(ws.send_json(data), SEND_TIMEOUT_S)
            except Exception:
                # dead or stalled: drop it; the client's reconnect loop brings it back
                self.disconnect(device_id, ws)
                try:
                    await ws.close()
                except Exception:
                    pass

        # concurrent fan-out: one slow socket no longer delays the rest
        await asyncio.gather(*(send(ws) for ws in clients))


manager = ConnectionManager()


@router.websocket("/ws/{device_id}")
async def websocket_endpoint(ws: WebSocket, device_id: str):
    await manager.connect(device_id, ws)
    try:
        while True:
            await ws.receive_text()  # keep connection alive; client messages ignored for now
    except WebSocketDisconnect:
        pass
    except Exception as e:  # any other receive error used to leak the socket in the bucket
        log.warning(f"[WS] receive error - device={device_id}: {e}")
    finally:
        manager.disconnect(device_id, ws)
