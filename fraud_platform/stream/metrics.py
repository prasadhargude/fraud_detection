"""
Real-time Incremental Metrics Tracker
Maintains live operational metrics, rolling window statistics,
latency percentiles (avg, p50, p95, p99), and isolated simulation oracle metrics.
"""
import time
from collections import deque
from typing import Dict, Any, List, Optional
import numpy as np

class IncrementalMetricsTracker:
    """Computes and updates metrics in memory with low overhead."""
    def __init__(self, window_size: int = 1000):
        self.window_size = window_size
        self.reset()

    def reset(self):
        """Resets all metrics counters."""
        self.start_time = time.time()
        self.last_event_time = self.start_time
        self.total_processed = 0
        self.total_amount = 0.0
        self.error_count = 0
        self.skipped_count = 0
        
        # Decision counts
        self.decision_counts = {"REAL": 0, "UNCERTAIN": 0, "FRAUD": 0}
        
        # Risk tier counts
        self.tier_counts = {
            "very_low": 0,
            "low": 0,
            "medium": 0,
            "high": 0,
            "very_high": 0
        }
        
        # Alerts count
        self.total_alerts = 0
        
        # Rolling window for latencies and timestamps
        self.latencies = deque(maxlen=self.window_size)
        self.recent_events = deque(maxlen=self.window_size) # stores (timestamp, amount, decision, is_alert)
        
        # Simulation Oracle metrics (strictly isolated from operational metrics)
        self.oracle_total = 0
        self.oracle_tp = 0
        self.oracle_fp = 0
        self.oracle_tn = 0
        self.oracle_fn = 0

    def record_event(
        self,
        amount: float,
        decision: str,
        risk_tier: str,
        latency_ms: float,
        is_alert: bool = False,
        ground_truth_label: Optional[int] = None
    ):
        """Updates metrics with a single processed transaction event."""
        now = time.time()
        self.last_event_time = now
        self.total_processed += 1
        self.total_amount += amount
        
        self.decision_counts[decision] = self.decision_counts.get(decision, 0) + 1
        self.tier_counts[risk_tier] = self.tier_counts.get(risk_tier, 0) + 1
        
        if is_alert:
            self.total_alerts += 1
            
        self.latencies.append(latency_ms)
        self.recent_events.append((now, amount, decision, is_alert))
        
        # Oracle metrics update if ground truth is supplied (isolated evaluation)
        if ground_truth_label is not None:
            self.oracle_total += 1
            predicted_fraud = 1 if decision == "FRAUD" else 0
            if ground_truth_label == 1:
                if predicted_fraud == 1:
                    self.oracle_tp += 1
                else:
                    self.oracle_fn += 1
            else:
                if predicted_fraud == 1:
                    self.oracle_fp += 1
                else:
                    self.oracle_tn += 1

    def record_error(self):
        """Increments failed/invalid row counter."""
        self.error_count += 1

    def record_skipped(self):
        """Increments skipped row counter."""
        self.skipped_count += 1

    def get_summary(self) -> Dict[str, Any]:
        """Returns structured real-time operational and oracle metrics."""
        now = time.time()
        elapsed = max(now - self.start_time, 0.001)
        events_per_sec = round(self.total_processed / elapsed, 2)
        
        # Rolling 60-second rate calculation
        sixty_sec_ago = now - 60.0
        rolling_count = sum(1 for t, _, _, _ in self.recent_events if t >= sixty_sec_ago)
        rolling_rate = round(rolling_count / min(elapsed, 60.0), 2)
        rolling_alerts = sum(1 for t, _, _, is_al in self.recent_events if t >= sixty_sec_ago and is_al)
        
        # Latency statistics
        if self.latencies:
            lat_arr = np.array(self.latencies)
            avg_lat = round(float(np.mean(lat_arr)), 3)
            p50_lat = round(float(np.percentile(lat_arr, 50)), 3)
            p95_lat = round(float(np.percentile(lat_arr, 95)), 3)
            p99_lat = round(float(np.percentile(lat_arr, 99)), 3)
        else:
            avg_lat = p50_lat = p95_lat = p99_lat = 0.0

        avg_amount = round(self.total_amount / max(self.total_processed, 1), 2)

        # Build isolated oracle metrics summary
        oracle_metrics = None
        if self.oracle_total > 0:
            oracle_prec = round(self.oracle_tp / max(self.oracle_tp + self.oracle_fp, 1), 4)
            oracle_rec = round(self.oracle_tp / max(self.oracle_tp + self.oracle_fn, 1), 4)
            oracle_metrics = {
                "disclaimer": "Oracle evaluation metrics based strictly on synthetic dataset ground-truth labels. Kept isolated from operational prediction logic.",
                "total_evaluated": self.oracle_total,
                "confusion_matrix": {
                    "tp": self.oracle_tp,
                    "fp": self.oracle_fp,
                    "tn": self.oracle_tn,
                    "fn": self.oracle_fn
                },
                "precision": oracle_prec,
                "recall": oracle_rec
            }

        return {
            "operational_metrics": {
                "total_processed": self.total_processed,
                "total_amount": round(self.total_amount, 2),
                "avg_amount": avg_amount,
                "events_per_second_overall": events_per_sec,
                "events_per_second_rolling_60s": rolling_rate,
                "rolling_alerts_60s": rolling_alerts,
                "total_alerts": self.total_alerts,
                "error_count": self.error_count,
                "skipped_count": self.skipped_count,
                "latency_stats_ms": {
                    "sample_size": len(self.latencies),
                    "mean": avg_lat,
                    "p50": p50_lat,
                    "p95": p95_lat,
                    "p99": p99_lat
                },
                "decision_distribution": self.decision_counts,
                "risk_tier_distribution": self.tier_counts,
                "uptime_seconds": round(elapsed, 1)
            },
            "simulation_oracle_metrics": oracle_metrics
        }
