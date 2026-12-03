import json
import pandas as pd
import numpy as np
from pathlib import Path

# Paths to frozen artifacts
PROJECT_ROOT = Path(__file__).resolve().parent.parent
PHASE3_DIR = PROJECT_ROOT / 'PHASE3_FINAL' if (PROJECT_ROOT / 'PHASE3_FINAL').exists() else Path('PHASE3_FINAL')
ENCODING_PATH = PHASE3_DIR / 'categorical_encodings.json'
IMPUTATION_PATH = PHASE3_DIR / 'imputation_values.json'
METADATA_PATH = PHASE3_DIR / 'model_metadata.json'

class FraudPreprocessor:
    def __init__(self):
        # Load Phase 3 locked configurations
        with open(ENCODING_PATH, 'r') as f:
            self.encodings = json.load(f)
            
        with open(IMPUTATION_PATH, 'r') as f:
            self.imputations = json.load(f)
            
        with open(METADATA_PATH, 'r') as f:
            self.metadata = json.load(f)
            
        self.expected_features = self.metadata['features']

    def preprocess(self, raw_data) -> pd.DataFrame:
        """
        Transforms a raw dictionary or DataFrame into the exact 
        32-feature DataFrame expected by the Phase 3 LightGBM model.
        """
        # Convert single dict to DataFrame if needed
        if isinstance(raw_data, dict):
            df = pd.DataFrame([raw_data])
        else:
            df = raw_data.copy()
        
        # 1. Handle Sentinels & Missing Indicators
        # 'prev_address_months_count'
        df['prev_address_missing'] = (df['prev_address_months_count'] == -1).astype(int)
        
        # 'bank_months_count'
        df['bank_history_missing'] = (df['bank_months_count'] == -1).astype(int)
        
        # 'device_distinct_emails_8w' (some missing -1 handled in phase 2)
        df['device_email_history_missing'] = (df['device_distinct_emails_8w'] == -1).astype(int)

        # 2. Imputation
        for col, imp_val in self.imputations.items():
            if col in df.columns:
                df.loc[df[col] == -1, col] = imp_val
                
        # 3. Categorical Encoding
        for col, mapping in self.encodings.items():
            if col in df.columns:
                # Map using the exact frozen mapping
                enc_col = col + "_enc"
                # If category is unknown, map to -1 (or handle safely)
                df[enc_col] = df[col].map(mapping).fillna(-1).astype(int)
                
        # 4. Construct Final Feature Vector
        # Ensure all columns exist and are strictly ordered
        for feat in self.expected_features:
            if feat not in df.columns:
                df[feat] = 0  # Fallback safety, though validation should catch this
                
        # Return exact shape and order
        return df[self.expected_features].astype(float)
