import pandas as pd
import numpy as np
from pathlib import Path

class DriftMonitor:
    def __init__(self, reference_parquet: str = None, bins: int = 10):
        """
        Initializes the drift monitor by building the baseline distributions
        from the training set (Months 0-3).
        """
        if reference_parquet is None:
            project_root = Path(__file__).resolve().parent.parent.parent
            ref_path = project_root / 'data' / 'processed' / 'train.parquet'
            if not ref_path.exists():
                ref_path = Path('data/processed/train.parquet')
            reference_parquet = str(ref_path)
        self.bins = bins
        self.ref_data = pd.read_parquet(reference_parquet).drop(columns=['fraud_bool', 'month'])
        self.features = self.ref_data.columns.tolist()
        
        # Precompute bin edges for continuous features to speed up inference monitoring
        self.ref_distributions = {}
        for feat in self.features:
            # Check if categorical (e.g. fewer than 15 unique values or has _enc)
            is_cat = "_enc" in feat or self.ref_data[feat].nunique() < 15
            
            if is_cat:
                counts = self.ref_data[feat].value_counts(normalize=True).to_dict()
                self.ref_distributions[feat] = {'type': 'categorical', 'dist': counts}
            else:
                # Continuous: use quantiles to define bins
                try:
                    quantiles = np.linspace(0, 1, self.bins + 1)
                    bin_edges = np.unique(np.quantile(self.ref_data[feat].dropna(), quantiles))
                    if len(bin_edges) < 2:
                        bin_edges = np.array([self.ref_data[feat].min(), self.ref_data[feat].max()])
                except:
                    bin_edges = np.array([self.ref_data[feat].min(), self.ref_data[feat].max()])
                    
                counts, _ = np.histogram(self.ref_data[feat].dropna(), bins=bin_edges)
                expected_pct = counts / np.sum(counts)
                
                self.ref_distributions[feat] = {
                    'type': 'continuous',
                    'edges': bin_edges,
                    'dist': expected_pct
                }

    def _calculate_psi(self, expected, actual):
        # Add small epsilon to avoid division by zero
        expected = np.where(expected == 0, 0.0001, expected)
        actual = np.where(actual == 0, 0.0001, actual)
        
        expected = expected / np.sum(expected)
        actual = actual / np.sum(actual)
        
        psi_values = (actual - expected) * np.log(actual / expected)
        return np.sum(psi_values)

    def measure_drift(self, new_data: pd.DataFrame) -> dict:
        """
        Compares new_data against the Months 0-3 reference and returns PSI for each feature.
        """
        drift_report = {}
        
        for feat in self.features:
            if feat not in new_data.columns:
                continue
                
            ref_info = self.ref_distributions[feat]
            
            if ref_info['type'] == 'categorical':
                ref_dist = ref_info['dist']
                # Get new distribution for same keys
                new_counts = new_data[feat].value_counts(normalize=True).to_dict()
                
                all_keys = set(ref_dist.keys()).union(set(new_counts.keys()))
                expected = np.array([ref_dist.get(k, 0.0) for k in all_keys])
                actual = np.array([new_counts.get(k, 0.0) for k in all_keys])
                
                psi = self._calculate_psi(expected, actual)
                
            else:
                # Continuous
                bin_edges = ref_info['edges']
                expected = ref_info['dist']
                actual_counts, _ = np.histogram(new_data[feat].dropna(), bins=bin_edges)
                
                if np.sum(actual_counts) == 0:
                    psi = 0.0 # No data in range
                else:
                    actual = actual_counts / np.sum(actual_counts)
                    psi = self._calculate_psi(expected, actual)
                    
            status = "No notable change"
            if psi > 0.20:
                status = "Investigate"
            elif psi > 0.10:
                status = "Moderate change"
                
            drift_report[feat] = {
                'psi': float(psi),
                'status': status
            }
            
        return drift_report
