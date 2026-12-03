import { WS_BASE_URL } from './apiClient';
import type {
  WebSocketMessage,
  TransactionEventItem,
  FraudAlertItem,
  StreamMetricsResponse,
  ReplayStatusResponse,
} from '../types/api';

export type ConnectionStatus = 'connecting' | 'connected' | 'disconnected' | 'error';

export interface WebSocketListeners {
  onStatusChange?: (status: ConnectionStatus) => void;
  onTransaction?: (event: TransactionEventItem) => void;
  onAlert?: (alert: FraudAlertItem) => void;
  onMetrics?: (metrics: StreamMetricsResponse) => void;
  onReplayStatus?: (status: ReplayStatusResponse) => void;
  onError?: (err: Event | string) => void;
}

export class WebSocketClient {
  private socket: WebSocket | null = null;
  private path: string;
  private subscribers = new Set<WebSocketListeners>();
  private reconnectAttempts = 0;
  private maxReconnectDelay = 10000;
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  private isIntentionallyClosed = false;
  private seenEventIds = new Set<string>();
  private maxSeenSize = 2000;
  private currentStatus: ConnectionStatus = 'disconnected';

  constructor(path = '/ws/stream') {
    this.path = path;
  }

  private _buildUrl(): string {
    const base = `${WS_BASE_URL}${this.path}`;
    const token = typeof window !== 'undefined' ? window.localStorage.getItem('fraud_api_token') : null;
    const apiKey = (import.meta.env.VITE_API_KEY as string | undefined) || undefined;
    if (token) return `${base}?token=${encodeURIComponent(token)}`;
    if (apiKey) return `${base}?api_key=${encodeURIComponent(apiKey)}`;
    return base;
  }

  public getStatus(): ConnectionStatus {
    return this.currentStatus;
  }

  /**
   * Subscribes listeners without overwriting other components' listeners (e.g. Header + LiveMonitor).
   * Returns an unsubscribe function that only closes the socket when the last subscriber leaves.
   */
  public subscribe(listeners: WebSocketListeners): () => void {
    this.subscribers.add(listeners);
    listeners.onStatusChange?.(this.currentStatus);
    this.isIntentionallyClosed = false;
    this._initSocket();

    return () => {
      this.subscribers.delete(listeners);
      if (this.subscribers.size === 0) {
        this.disconnect();
      }
    };
  }

  /** Backward-compatible connect method used by existing tests and callers. */
  public connect(listeners: WebSocketListeners = {}): void {
    this.subscribers.add(listeners);
    this.isIntentionallyClosed = false;
    this._initSocket();
  }

  private _initSocket(): void {
    if (
      this.socket &&
      (this.socket.readyState === WebSocket.OPEN || this.socket.readyState === WebSocket.CONNECTING)
    ) {
      return;
    }

    this._notifyStatus('connecting');

    try {
      this.socket = new WebSocket(this._buildUrl());

      this.socket.onopen = () => {
        this.reconnectAttempts = 0;
        this._notifyStatus('connected');
      };

      this.socket.onmessage = (event: MessageEvent) => {
        try {
          const msg = JSON.parse(String(event.data)) as WebSocketMessage;
          this._handleMessage(msg);
        } catch (e) {
          console.warn('[WebSocket] Malformed JSON message received:', event.data, e);
        }
      };

      this.socket.onerror = (err) => {
        console.warn('[WebSocket] Error encountered:', err);
        this._notifyStatus('error');
        this.subscribers.forEach((sub) => sub.onError?.(err));
      };

      this.socket.onclose = () => {
        this._notifyStatus('disconnected');
        if (!this.isIntentionallyClosed && this.subscribers.size > 0) {
          this._scheduleReconnect();
        }
      };
    } catch (err) {
      console.warn('[WebSocket] Connection failed:', err);
      this._notifyStatus('error');
      this._scheduleReconnect();
    }
  }

  private _handleMessage(msg: WebSocketMessage): void {
    const type = msg?.type;
    switch (type) {
      case 'INITIAL_SNAPSHOT': {
        const snap = msg.data as { status?: ReplayStatusResponse; metrics?: StreamMetricsResponse } | undefined;
        if (snap?.status) {
          this.subscribers.forEach((sub) => sub.onReplayStatus?.(snap.status!));
        }
        if (snap?.metrics) {
          this.subscribers.forEach((sub) => sub.onMetrics?.(snap.metrics!));
        }
        break;
      }

      case 'TRANSACTION':
      case 'TRANSACTION_EVENT':
        if (msg.data) {
          const txn = msg.data as TransactionEventItem;
          if (txn.event_id) {
            if (this.seenEventIds.has(txn.event_id)) return;
            this.seenEventIds.add(txn.event_id);
            if (this.seenEventIds.size > this.maxSeenSize) {
              const oldest = this.seenEventIds.values().next().value;
              if (oldest) this.seenEventIds.delete(oldest);
            }
          }
          this.subscribers.forEach((sub) => sub.onTransaction?.(txn));
        }
        break;

      case 'ALERT':
      case 'FRAUD_ALERT':
        if (msg.data) {
          const alert = msg.data as FraudAlertItem;
          this.subscribers.forEach((sub) => sub.onAlert?.(alert));
        }
        break;

      case 'METRICS':
      case 'METRICS_UPDATE':
        if (msg.data) {
          const metrics = msg.data as StreamMetricsResponse;
          this.subscribers.forEach((sub) => sub.onMetrics?.(metrics));
        }
        break;

      case 'STATUS_CHANGE':
        if (msg.data) {
          const st = msg.data as ReplayStatusResponse;
          this.subscribers.forEach((sub) => sub.onReplayStatus?.(st));
        }
        break;

      case 'CONNECTED':
        break;

      case 'ERROR':
        this.subscribers.forEach((sub) => sub.onError?.(msg.message || 'Server WebSocket Error'));
        break;
    }
  }

  private _scheduleReconnect(): void {
    if (this.reconnectTimer) clearTimeout(this.reconnectTimer);
    const delay = Math.min(1000 * Math.pow(1.5, this.reconnectAttempts), this.maxReconnectDelay);
    this.reconnectAttempts++;
    this.reconnectTimer = setTimeout(() => {
      this._initSocket();
    }, delay);
  }

  private _notifyStatus(status: ConnectionStatus): void {
    this.currentStatus = status;
    this.subscribers.forEach((sub) => sub.onStatusChange?.(status));
  }

  public disconnect(): void {
    this.isIntentionallyClosed = true;
    if (this.reconnectTimer) clearTimeout(this.reconnectTimer);
    if (this.socket) {
      this.socket.close();
      this.socket = null;
    }
    this._notifyStatus('disconnected');
  }

  public send(payload: unknown): void {
    if (this.socket && this.socket.readyState === WebSocket.OPEN) {
      this.socket.send(typeof payload === 'string' ? payload : JSON.stringify(payload));
    }
  }
}

export const wsClient = new WebSocketClient();
