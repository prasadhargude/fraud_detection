"""
WebSocket Connection Manager and Event Hub
Manages active real-time WebSocket client connections with bounded queues,
slow-client backpressure protection, and initial snapshot delivery.
"""
import asyncio
import json
from typing import Dict, Set, Any, Optional
from fastapi import WebSocket
from ..config import settings
from ..audit.logger import audit_logger

class WebSocketHub:
    """Central WebSocket broadcaster managing active client queues."""
    def __init__(self, queue_size: int = settings.ws_queue_size):
        self.queue_size = queue_size
        self._active_connections: Dict[WebSocket, asyncio.Queue] = {}
        self._consumer_tasks: Dict[WebSocket, asyncio.Task] = {}
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket, initial_snapshot: Optional[Dict[str, Any]] = None):
        """Accepts a WebSocket connection and registers client with dedicated queue."""
        await websocket.accept()
        queue: asyncio.Queue = asyncio.Queue(maxsize=self.queue_size)
        
        async with self._lock:
            self._active_connections[websocket] = queue
            task = asyncio.create_task(self._client_writer(websocket, queue))
            self._consumer_tasks[websocket] = task

        audit_logger.info(f"WebSocket client connected. Active clients: {len(self._active_connections)}")

        # Send initial snapshot immediately
        if initial_snapshot:
            await self.send_to_client(websocket, {
                "type": "INITIAL_SNAPSHOT",
                "data": initial_snapshot
            })

    async def disconnect(self, websocket: WebSocket):
        """Unregisters and closes a client connection cleanly."""
        async with self._lock:
            if websocket in self._active_connections:
                del self._active_connections[websocket]
            if websocket in self._consumer_tasks:
                task = self._consumer_tasks.pop(websocket)
                task.cancel()

        audit_logger.info(f"WebSocket client disconnected. Remaining: {len(self._active_connections)}")

    async def _client_writer(self, websocket: WebSocket, queue: asyncio.Queue):
        """Background coroutine that writes queued messages to a single client."""
        try:
            while True:
                message = await queue.get()
                msg_str = json.dumps(message) if isinstance(message, dict) else str(message)
                await websocket.send_text(msg_str)
                queue.task_done()
        except asyncio.CancelledError:
            pass
        except Exception as e:
            audit_logger.warning(f"Error writing to WebSocket client: {e}")
        finally:
            await self.disconnect(websocket)

    async def send_to_client(self, websocket: WebSocket, message: Dict[str, Any]):
        """Directly sends or queues a message for a specific client."""
        if websocket in self._active_connections:
            queue = self._active_connections[websocket]
            try:
                queue.put_nowait(message)
            except asyncio.QueueFull:
                # Discard oldest to avoid backlog
                try:
                    queue.get_nowait()
                    queue.task_done()
                    queue.put_nowait(message)
                except Exception:
                    pass

    async def broadcast(self, message_type: str, data: Dict[str, Any]):
        """Broadcasts a structured event to all connected clients without blocking."""
        if not self._active_connections:
            return

        payload = {
            "type": message_type,
            "data": data
        }

        async with self._lock:
            clients = list(self._active_connections.items())

        for websocket, queue in clients:
            try:
                queue.put_nowait(payload)
            except asyncio.QueueFull:
                # Slow client protection: discard oldest item in queue
                try:
                    queue.get_nowait()
                    queue.task_done()
                    queue.put_nowait(payload)
                except Exception:
                    audit_logger.warning("Dropped message for slow WebSocket consumer.")

    def get_connection_count(self) -> int:
        return len(self._active_connections)

# Global singleton hub for application
ws_hub = WebSocketHub()
