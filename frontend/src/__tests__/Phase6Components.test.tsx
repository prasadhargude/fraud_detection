import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import { WebSocketClient } from '../services/websocketService';
import { PriorityBadge, ReviewStatusBadge } from '../components/common/Badge';
import { ErrorBoundary } from '../components/common/ErrorBoundary';
import { fraudApi } from '../services/endpoints';
import { apiClient, API_BASE_URL } from '../services/apiClient';

class FakeWebSocket {
  static OPEN = 1;
  static CONNECTING = 0;
  static CLOSING = 2;
  static CLOSED = 3;

  static instances: FakeWebSocket[] = [];
  readyState = FakeWebSocket.OPEN;
  onopen: (() => void) | null = null;
  onmessage: ((event: MessageEvent) => void) | null = null;
  onerror: ((err: Event) => void) | null = null;
  onclose: (() => void) | null = null;
  send = vi.fn();
  close = vi.fn(() => {
    this.readyState = FakeWebSocket.CLOSED;
    this.onclose?.();
  });

  url: string;
  constructor(url: string) {
    this.url = url;
    FakeWebSocket.instances.push(this);
  }
}

function ThrowingChild(): never {
  throw new Error('Simulated workstation crash');
}

describe('Phase 6 Frontend Components & Services', () => {
  const originalWS = globalThis.WebSocket;

  beforeEach(() => {
    FakeWebSocket.instances = [];
    globalThis.WebSocket = FakeWebSocket as unknown as typeof WebSocket;
  });

  afterEach(() => {
    globalThis.WebSocket = originalWS;
    vi.restoreAllMocks();
  });

  it('supports multi-subscriber WebSocket delivery for INITIAL_SNAPSHOT, STATUS_CHANGE, and clean unsubscribe', () => {
    const client = new WebSocketClient('/ws/stream');
    const sub1Status = vi.fn();
    const sub1Replay = vi.fn();
    const sub1Metrics = vi.fn();
    const sub2Replay = vi.fn();

    const unsub1 = client.subscribe({
      onStatusChange: sub1Status,
      onReplayStatus: sub1Replay,
      onMetrics: sub1Metrics,
    });
    const unsub2 = client.subscribe({
      onReplayStatus: sub2Replay,
    });

    expect(FakeWebSocket.instances).toHaveLength(1);
    const ws = FakeWebSocket.instances[0];
    ws.onopen?.();

    ws.onmessage?.({
      data: JSON.stringify({
        type: 'INITIAL_SNAPSHOT',
        data: {
          status: { status: 'running', processed: 12, rate: 5, alerts_generated: 2 },
          metrics: { total_events: 12, total_alerts: 2, fraud_rate: 0.16, uncertain_rate: 0, avg_latency_ms: 1.5, active_session_id: 's1' },
        },
      }),
    } as MessageEvent);

    expect(sub1Replay).toHaveBeenCalledTimes(1);
    expect(sub2Replay).toHaveBeenCalledTimes(1);
    expect(sub1Metrics).toHaveBeenCalledTimes(1);

    ws.onmessage?.({
      data: JSON.stringify({
        type: 'STATUS_CHANGE',
        data: { status: 'paused', processed: 12 },
      }),
    } as MessageEvent);

    expect(sub1Replay).toHaveBeenCalledTimes(2);
    expect(sub2Replay).toHaveBeenCalledTimes(2);

    // Unsubscribing first subscriber keeps socket open for second subscriber
    unsub1();
    expect(ws.close).not.toHaveBeenCalled();

    // Unsubscribing last subscriber disconnects cleanly
    unsub2();
    expect(ws.close).toHaveBeenCalledTimes(1);
    expect(sub1Status).toHaveBeenCalledWith('connected');
  });

  it('renders PriorityBadge and all 9 Case ReviewStatusBadge states cleanly', () => {
    const { rerender } = render(<PriorityBadge priority="CRITICAL" />);
    expect(screen.getByText('CRITICAL')).toBeInTheDocument();

    rerender(<PriorityBadge priority="HIGH" />);
    expect(screen.getByText('HIGH')).toBeInTheDocument();

    rerender(<PriorityBadge priority="MEDIUM" />);
    expect(screen.getByText('MEDIUM')).toBeInTheDocument();

    rerender(<PriorityBadge priority="LOW" />);
    expect(screen.getByText('LOW')).toBeInTheDocument();

    const statuses = [
      ['NEW', 'NEW'],
      ['OPEN', 'OPEN'],
      ['PENDING_REVIEW', 'PENDING REVIEW'],
      ['INVESTIGATING', 'INVESTIGATING'],
      ['UNDER_INVESTIGATION', 'UNDER INVESTIGATION'],
      ['ESCALATED', 'ESCALATED'],
      ['CONFIRMED_FRAUD', 'CONFIRMED FRAUD'],
      ['CLEARED', 'CLEARED'],
      ['CLOSED', 'CLOSED'],
    ] as const;

    for (const [status, label] of statuses) {
      rerender(<ReviewStatusBadge status={status} />);
      expect(screen.getByText(label)).toBeInTheDocument();
    }
  });

  it('catches uncaught child errors inside ErrorBoundary', () => {
    const consoleSpy = vi.spyOn(console, 'error').mockImplementation(() => {});
    render(
      <ErrorBoundary>
        <ThrowingChild />
      </ErrorBoundary>
    );

    expect(screen.getByText('Workstation Rendering Error')).toBeInTheDocument();
    expect(screen.getByText('Simulated workstation crash')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Retry Workstation/i })).toBeInTheDocument();
    consoleSpy.mockRestore();
  });

  it('maps Phase 6 Graph and Case endpoints accurately', async () => {
    const postSpy = vi.spyOn(apiClient, 'post').mockResolvedValue({ data: { ok: true } } as never);
    const getSpy = vi.spyOn(apiClient, 'get').mockResolvedValue({ data: { ok: true } } as never);

    await fraudApi.buildGraph({ scope_type: 'dataset', scope_id: 'ds_123' });
    expect(postSpy).toHaveBeenCalledWith('/graph/build', { scope_type: 'dataset', scope_id: 'ds_123' });

    await fraudApi.getGraphSubgraph({ node_type: 'account', max_nodes: 80 });
    expect(getSpy).toHaveBeenCalledWith('/graph/subgraph', {
      params: { node_type: 'account', max_nodes: 80 },
    });

    await fraudApi.findGraphPath('ACC:A1', 'MER:M1');
    expect(getSpy).toHaveBeenCalledWith('/graph/path', {
      params: { source_id: 'ACC:A1', target_id: 'MER:M1' },
    });

    await fraudApi.createCase({
      title: 'Cluster Ring Review',
      origin_type: 'GRAPH_CLUSTER',
      account_ids: ['A1'],
      merchant_ids: ['M1'],
      cluster_id: 'cluster_1',
    });
    expect(postSpy).toHaveBeenCalledWith('/investigation/cases', {
      title: 'Cluster Ring Review',
      origin_type: 'GRAPH_CLUSTER',
      account_ids: ['A1'],
      merchant_ids: ['M1'],
      cluster_id: 'cluster_1',
    });

    await fraudApi.transitionCase('case-1', { status: 'ESCALATED', actor: 'analyst_1' });
    expect(postSpy).toHaveBeenCalledWith('/investigation/cases/case-1/transition', {
      status: 'ESCALATED',
      actor: 'analyst_1',
    });

    await fraudApi.exportCaseReport('case-1', 'Case Dossier');
    expect(postSpy).toHaveBeenCalledWith('/investigation/cases/case-1/report', {
      report_title: 'Case Dossier',
    });

    expect(fraudApi.getGraphExportUrl('graphml')).toBe(`${API_BASE_URL}/graph/export?format=graphml`);
  });
});

