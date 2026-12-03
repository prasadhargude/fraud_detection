"""
Deterministic Preprocessing Pipeline for Fraud Detection
Enforces strict schema validation, feature ordering, non-finite checks,
and category/country encoding consistency.
"""
from typing import Dict, Any, List, Union, Tuple, Optional
import pandas as pd
import numpy as np
import math

from .schema import (
    FEATURE_COLUMNS,
    EXPECTED_FEATURE_COUNT,
    RAW_CATEGORICAL_MAP,
    METADATA_COLUMNS,
    EVALUATION_COLUMNS
)
from .encoders import EncoderManager, UnknownCategoryError, UnknownCountryError

class FeatureValidationError(ValueError):
    """Raised when an input fails schema, nullity, or range validations."""
    pass

class TransactionPreprocessor:
    """Preprocesses and validates raw transaction inputs into the 22-feature matrix."""
    def __init__(self, encoder_manager: Optional[EncoderManager] = None):
        self.encoders = encoder_manager or EncoderManager()
        self.feature_columns = FEATURE_COLUMNS

    def preprocess_single(
        self,
        record: Dict[str, Any]
    ) -> Tuple[pd.DataFrame, Dict[str, Any]]:
        """
        Validates and transforms a single transaction dictionary.
        Returns:
            (feature_df, metadata_dict)
            feature_df: 1-row DataFrame containing the strictly ordered 22 features
            metadata_dict: decoupled metadata / tracking identifiers
        """
        if not isinstance(record, dict) or not record:
            raise FeatureValidationError("Transaction record must be a non-empty dictionary.")

        # 1. Extract metadata and tracking fields
        metadata = {}
        for col in METADATA_COLUMNS:
            if col in record:
                metadata[col] = record[col]
        # Check for evaluation fields to explicitly document they are NOT fed to model
        for col in EVALUATION_COLUMNS:
            if col in record:
                metadata[f"ignored_{col}"] = record[col]

        # 2. Process categorical values
        feature_dict = {}

        # Handle country
        has_raw_country = "country" in record and record["country"] is not None
        has_enc_country = "country_enc" in record and record["country_enc"] is not None

        if not has_raw_country and not has_enc_country:
            raise FeatureValidationError("Missing required feature: 'country' or 'country_enc'.")

        if has_raw_country:
            enc_country_val = self.encoders.encode_country(record["country"])
            if has_enc_country:
                # Consistency check
                provided_enc = int(record["country_enc"])
                if provided_enc != enc_country_val:
                    raise FeatureValidationError(
                        f"Inconsistent country encoding: country='{record['country']}' encodes to {enc_country_val}, "
                        f"but country_enc={provided_enc} was supplied."
                    )
            feature_dict["country_enc"] = enc_country_val
        else:
            feature_dict["country_enc"] = self.encoders.encode_country(record["country_enc"])

        # Handle category
        has_raw_cat = "category" in record and record["category"] is not None
        has_enc_cat = "category_enc" in record and record["category_enc"] is not None

        if not has_raw_cat and not has_enc_cat:
            raise FeatureValidationError("Missing required feature: 'category' or 'category_enc'.")

        if has_raw_cat:
            enc_cat_val = self.encoders.encode_category(record["category"])
            if has_enc_cat:
                provided_enc = int(record["category_enc"])
                if provided_enc != enc_cat_val:
                    raise FeatureValidationError(
                        f"Inconsistent category encoding: category='{record['category']}' encodes to {enc_cat_val}, "
                        f"but category_enc={provided_enc} was supplied."
                    )
            feature_dict["category_enc"] = enc_cat_val
        else:
            feature_dict["category_enc"] = self.encoders.encode_category(record["category_enc"])

        # 3. Populate and validate all other features
        missing_features = []
        for feat in self.feature_columns:
            if feat in ("country_enc", "category_enc"):
                continue
            if feat not in record or record[feat] is None:
                missing_features.append(feat)
            else:
                val = record[feat]
                # Type and finite check
                try:
                    num_val = float(val)
                except (ValueError, TypeError):
                    raise FeatureValidationError(
                        f"Feature '{feat}' must be a finite numeric value, got: '{val}'"
                    )
                if not math.isfinite(num_val):
                    raise FeatureValidationError(
                        f"Feature '{feat}' contains non-finite value: {num_val}"
                    )
                feature_dict[feat] = num_val

        if missing_features:
            raise FeatureValidationError(
                f"Missing required features: {missing_features}"
            )

        # 4. Construct strictly ordered DataFrame
        df = pd.DataFrame([[feature_dict[col] for col in self.feature_columns]], columns=self.feature_columns)
        return df, metadata

    def preprocess_batch(
        self,
        batch_df: pd.DataFrame
    ) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """
        Validates and transforms a batch DataFrame.
        Returns:
            (features_df, metadata_df)
        """
        if not isinstance(batch_df, pd.DataFrame) or batch_df.empty:
            raise FeatureValidationError("Batch input must be a non-empty DataFrame.")

        df = batch_df.copy()

        # Decouple metadata
        meta_cols = [c for c in METADATA_COLUMNS.union(EVALUATION_COLUMNS) if c in df.columns]
        metadata_df = df[meta_cols].copy() if meta_cols else pd.DataFrame(index=df.index)

        # Country handling
        has_raw_country = "country" in df.columns
        has_enc_country = "country_enc" in df.columns

        if not has_raw_country and not has_enc_country:
            raise FeatureValidationError("Batch missing required feature: 'country' or 'country_enc'.")

        if has_raw_country:
            encoded_country = self.encoders.encode_country_series(df["country"])
            if has_enc_country:
                mismatches = df[df["country_enc"] != encoded_country]
                if not mismatches.empty:
                    first_idx = mismatches.index[0]
                    raise FeatureValidationError(
                        f"Inconsistent country encoding at row {first_idx}: "
                        f"country='{mismatches.loc[first_idx, 'country']}' vs country_enc={mismatches.loc[first_idx, 'country_enc']}"
                    )
            df["country_enc"] = encoded_country
        else:
            df["country_enc"] = self.encoders.encode_country_series(df["country_enc"])

        # Category handling
        has_raw_cat = "category" in df.columns
        has_enc_cat = "category_enc" in df.columns

        if not has_raw_cat and not has_enc_cat:
            raise FeatureValidationError("Batch missing required feature: 'category' or 'category_enc'.")

        if has_raw_cat:
            encoded_cat = self.encoders.encode_category_series(df["category"])
            if has_enc_cat:
                mismatches = df[df["category_enc"] != encoded_cat]
                if not mismatches.empty:
                    first_idx = mismatches.index[0]
                    raise FeatureValidationError(
                        f"Inconsistent category encoding at row {first_idx}: "
                        f"category='{mismatches.loc[first_idx, 'category']}' vs category_enc={mismatches.loc[first_idx, 'category_enc']}"
                    )
            df["category_enc"] = encoded_cat
        else:
            df["category_enc"] = self.encoders.encode_category_series(df["category_enc"])

        # Check all required features
        missing = [f for f in self.feature_columns if f not in df.columns]
        if missing:
            raise FeatureValidationError(f"Batch missing required feature columns: {missing}")

        # Check for nulls and non-finite values across feature columns
        feature_subset = df[self.feature_columns]
        null_counts = feature_subset.isnull().sum()
        if null_counts.sum() > 0:
            null_cols = null_counts[null_counts > 0].to_dict()
            raise FeatureValidationError(f"Null or missing values detected in features: {null_cols}")

        # Ensure all columns are numeric
        for col in self.feature_columns:
            if not pd.api.types.is_numeric_dtype(feature_subset[col]):
                try:
                    feature_subset[col] = pd.to_numeric(feature_subset[col])
                except Exception:
                    raise FeatureValidationError(f"Column '{col}' contains non-numeric data.")

        # Check for non-finite values
        numeric_vals = feature_subset.values
        if not np.all(np.isfinite(numeric_vals)):
            raise FeatureValidationError("Feature matrix contains non-finite values (inf or -inf).")

        return feature_subset[self.feature_columns], metadata_df
