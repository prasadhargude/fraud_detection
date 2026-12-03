import { useState, useEffect, useRef } from 'react';
import { wsClient, type ConnectionStatus } from '../services/websocketService';
import { fraudApi } from '../services/endpoints';
import type { TransactionEventItem, FraudAlertItem, StreamMetricsResponse } from '../types/api';

export function useLiveStream(maxTransactions = 100, maxAlerts = 50) {
  const [status, setStatus] = useState<ConnectionStatus>('disconnected');
  const [transactions, setTransactions] = useState<TransactionEventItem[]>([]);
  const [alerts, setAlerts] = useState<FraudAlertItem[]>([]);
  const [metrics, setMetrics] = useState<StreamMetricsResponse | null>(null);
  const [lastEventTime, setLastEventTime] = useState<string | null>(null);

  const isMountedRef = useRef(true);

  useEffect(() => {
    isMountedRef.current = true;

    const loadSnapshot = async () => {
      try {
        const [metricData, eventData, alertData] = await Promise.all([
          fraudApi.getStreamMetrics().catch(() => null),
          fraudApi.getStreamEvents({ limit: 25, offset: 0 }).catch(() => null),
          fraudApi.getStreamAlerts({ limit: 20, offset: 0 }).catch(() => null),
        ]);

        if (!isMountedRef.current) return;
        if (metricData) setMetrics(metricData);
        if (eventData?.events) setTransactions(eventData.events);
        if (alertData?.alerts) setAlerts(alertData.alerts);
      } catch (err) {
        console.warn('Initial stream snapshot load failed:', err);
      }
    };

    loadSnapshot();

    const unsubscribe = wsClient.subscribe({
      onStatusChange: (newStatus) => {
        if (isMountedRef.current) {
          setStatus(newStatus);
          if (newStatus === 'connected') {
            loadSnapshot();
          }
        }
      },
      onTransaction: (txn) => {
        if (!isMountedRef.current) return;
        setTransactions((prev) => [txn, ...prev.slice(0, maxTransactions - 1)]);
        setLastEventTime(new Date().toLocaleTimeString());
      },
      onAlert: (alert) => {
        if (!isMountedRef.current) return;
        setAlerts((prev) => [alert, ...prev.slice(0, maxAlerts - 1)]);
      },
      onMetrics: (newMetrics) => {
        if (!isMountedRef.current) return;
        setMetrics(newMetrics);
      },
    });

    return () => {
      isMountedRef.current = false;
      unsubscribe();
    };
  }, [maxTransactions, maxAlerts]);

  const clearStreamHistory = () => {
    setTransactions([]);
    setAlerts([]);
  };

  return {
    status,
    transactions,
    alerts,
    metrics,
    lastEventTime,
    clearStreamHistory,
  };
}
