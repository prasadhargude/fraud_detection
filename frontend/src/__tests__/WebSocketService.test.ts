import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { WebSocketClient } from '../services/websocketService';

class MockWebSocket {
  static OPEN = 1;
  static CONNECTING = 0;
  static CLOSING = 2;
  static CLOSED = 3;

  readyState = MockWebSocket.CONNECTING;
  onopen: (() => void) | null = null;
  onmessage: ((event: any) => void) | null = null;
  onerror: ((err: any) => void) | null = null;
  onclose: (() => void) | null = null;

  send = vi.fn();
  close = vi.fn(() => {
    this.readyState = MockWebSocket.CLOSED;
    this.onclose?.();
  });

  url: string;

  constructor(url: string) {
    this.url = url;
    setTimeout(() => {
      this.readyState = MockWebSocket.OPEN;
      this.onopen?.();
    }, 10);
  }
}

describe('WebSocketClient Service', () => {
  let wsClient: WebSocketClient;
  const originalWS = globalThis.WebSocket;

  beforeEach(() => {
    globalThis.WebSocket = MockWebSocket as any;
    wsClient = new WebSocketClient('/ws/stream');
  });

  afterEach(() => {
    globalThis.WebSocket = originalWS;
  });

  it('initializes with disconnected state', () => {
    expect(wsClient.getStatus()).toBe('disconnected');
  });

  it('notifies status change listeners when connecting', () => {
    const statusSpy = vi.fn();
    wsClient.connect({
      onStatusChange: statusSpy,
    });

    expect(statusSpy).toHaveBeenCalledWith('connecting');
    expect(wsClient.getStatus()).toBe('connecting');
  });

  it('disconnects and updates status cleanly', () => {
    const statusSpy = vi.fn();
    wsClient.connect({ onStatusChange: statusSpy });
    wsClient.disconnect();

    expect(wsClient.getStatus()).toBe('disconnected');
    expect(statusSpy).toHaveBeenCalledWith('disconnected');
  });
});
