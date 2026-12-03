"""
Phase 5 Performance & Latency Benchmark Script
Measures single inference latency percentiles, batch throughput, and dataset scoring performance.
"""
import time
import json
import statistics
import requests
import numpy as np

BASE_URL = "http://127.0.0.1:8000"

sample_tx = {
    "amount": 149.50,
    "hour": 15,
    "velocity_1h": 1.0,
    "velocity_24h": 3.0,
    "avg_txn_amount": 110.0,
    "amount_deviation": 1.35,
    "distinct_merchants_7d": 2.0,
    "foreign_txn": 0.0,
    "card_present": 1.0,
    "declined_prev_3": 0.0,
    "new_device": 0.0,
    "ip_country_match": 1.0,
    "time_since_last_txn_sec": 7200.0,
    "acc_out_degree": 2.0,
    "mer_in_degree": 10.0,
    "shared_neighbors": 0.0,
    "pagerank_score": 0.038,
    "community_id": 1.0,
    "neighborhood_fraud_ratio": 0.01,
    "flagged_in_fraud_ring": 0.0,
    "country": "US",
    "category": "grocery"
}

def benchmark_single_inference(n_samples=100):
    latencies = []
    # Warmup
    for _ in range(5):
        requests.post(f"{BASE_URL}/predict", json={"transaction": sample_tx})
    
    for _ in range(n_samples):
        t0 = time.perf_counter()
        r = requests.post(f"{BASE_URL}/predict", json={"transaction": sample_tx})
        t1 = time.perf_counter()
        assert r.status_code == 200
        latencies.append((t1 - t0) * 1000)
    
    latencies.sort()
    p50 = statistics.median(latencies)
    p95 = np.percentile(latencies, 95)
    p99 = np.percentile(latencies, 99)
    mean_lat = statistics.mean(latencies)
    return {
        "n_samples": n_samples,
        "mean_ms": round(mean_lat, 2),
        "p50_ms": round(p50, 2),
        "p95_ms": round(p95, 2),
        "p99_ms": round(p99, 2),
        "min_ms": round(min(latencies), 2),
        "max_ms": round(max(latencies), 2)
    }

def benchmark_batch_inference():
    results = {}
    for batch_size in [10, 50, 100]:
        payload = {"transactions": [sample_tx] * batch_size}
        latencies = []
        for _ in range(10):
            t0 = time.perf_counter()
            r = requests.post(f"{BASE_URL}/predict/batch", json=payload)
            t1 = time.perf_counter()
            assert r.status_code == 200
            latencies.append((t1 - t0) * 1000)
        mean_ms = statistics.mean(latencies)
        results[f"batch_{batch_size}"] = {
            "total_mean_ms": round(mean_ms, 2),
            "per_item_ms": round(mean_ms / batch_size, 2),
            "throughput_items_per_sec": round(batch_size / (mean_ms / 1000), 1)
        }
    return results

if __name__ == "__main__":
    print("Running Single Inference Latency Benchmark (100 samples)...")
    single_res = benchmark_single_inference(100)
    print("Single Inference:", json.dumps(single_res, indent=2))
    
    print("\nRunning Batch Inference Benchmark (10, 50, 100 rows)...")
    batch_res = benchmark_batch_inference()
    print("Batch Inference:", json.dumps(batch_res, indent=2))
    
    with open("benchmark_results.json", "w") as f:
        json.dump({"single": single_res, "batch": batch_res}, f, indent=2)
    print("\nSaved benchmark results to benchmark_results.json")
