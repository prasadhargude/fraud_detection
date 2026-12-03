"""
Unit Tests for WebSocket Connection Manager and Backpressure Protection
"""
import pytest
import asyncio
from fraud_platform.stream.websocket_hub import WebSocketHub

class MockWebSocket:
    """Mock WebSocket for unit testing."""
    def __init__(self):
        self.accepted = False
        self.sent_messages = []
        self.closed = False

    async def accept(self):
        self.accepted = True

    async def send_text(self, text: str):
        if self.closed:
            raise RuntimeError("Cannot write to closed socket")
        self.sent_messages.append(text)

@pytest.mark.asyncio
async def test_websocket_connect_and_snapshot():
    hub = WebSocketHub(queue_size=10)
    mock_ws = MockWebSocket()
    
    await hub.connect(mock_ws, initial_snapshot={"status": "INITIALIZED"})
    assert mock_ws.accepted is True
    assert hub.get_connection_count() == 1

    # Allow writer task to flush
    await asyncio.sleep(0.05)
    assert len(mock_ws.sent_messages) == 1
    assert "INITIAL_SNAPSHOT" in mock_ws.sent_messages[0]

    await hub.disconnect(mock_ws)
    assert hub.get_connection_count() == 0

@pytest.mark.asyncio
async def test_websocket_broadcast_delivery():
    hub = WebSocketHub(queue_size=10)
    ws1 = MockWebSocket()
    ws2 = MockWebSocket()

    await hub.connect(ws1)
    await hub.connect(ws2)

    await hub.broadcast("TEST_EVENT", {"payload": "value_123"})
    await asyncio.sleep(0.05)

    assert len(ws1.sent_messages) == 1
    assert len(ws2.sent_messages) == 1
    assert "TEST_EVENT" in ws1.sent_messages[0]

    await hub.disconnect(ws1)
    await hub.disconnect(ws2)

@pytest.mark.asyncio
async def test_slow_consumer_queue_overflow_protection():
    # Queue size 2
    hub = WebSocketHub(queue_size=2)
    slow_ws = MockWebSocket()
    # Don't start writer task; directly test queue
    await hub.connect(slow_ws)

    # Broadcast 5 messages rapidly
    for i in range(5):
        await hub.broadcast("EVENT", {"seq": i})

    # The broadcast must not block or crash!
    assert hub.get_connection_count() == 1
    await hub.disconnect(slow_ws)
