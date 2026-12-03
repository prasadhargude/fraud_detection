"""
Dataset Manager
Secure CSV ingestion, integrity verification, path traversal prevention,
and comprehensive preflight validation.
"""
import os
import re
import io
import json
import uuid
import hashlib
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
import pandas as pd
import numpy as np
from sqlalchemy.orm import Session

from ..config import settings
from ..preprocessing.schema import (
    FEATURE_COLUMNS,
    RAW_CATEGORICAL_MAP,
    METADATA_COLUMNS,
    EVALUATION_COLUMNS
)
from ..preprocessing.encoders import EncoderManager
from ..db.models import DatasetRecord
from ..audit.logger import audit_logger

# Ensure upload directory exists
settings.uploads_dir.mkdir(parents=True, exist_ok=True)

class DatasetValidationError(ValueError):
    """Raised when an uploaded file violates security or format constraints."""
    pass

def sanitize_filename(filename: str) -> str:
    """Strips path traversal components and unsafe characters from filenames."""
    # Extract only the base name
    base_name = os.path.basename(filename)
    # Remove any directory separators that might have slipped through
    clean_name = re.sub(r"[\\/]", "", base_name)
    # Strip dangerous characters, allowing alphanumeric, dots, underscores, hyphens, and spaces
    clean_name = re.sub(r"[^a-zA-Z0-9._\-\s]", "_", clean_name).strip()
    if not clean_name or clean_name == ".." or clean_name == ".":
        clean_name = "dataset.csv"
    return clean_name

class DatasetManager:
    """Manages CSV uploads, preflight integrity verification, and dataset tracking."""
    def __init__(self, encoder_manager: Optional[EncoderManager] = None):
        self.encoders = encoder_manager or EncoderManager()
        self.uploads_dir = settings.uploads_dir
        self.uploads_dir.mkdir(parents=True, exist_ok=True)

    def calculate_sha256(self, content_bytes: bytes) -> str:
        """Computes SHA-256 digest over binary content."""
        return hashlib.sha256(content_bytes).hexdigest()

    def upload_dataset(
        self,
        file_bytes: bytes,
        original_filename: str,
        db: Session
    ) -> Dict[str, Any]:
        """
        Validates, saves, and creates a preflight report for an uploaded CSV.
        """
        if not file_bytes:
            raise DatasetValidationError("Uploaded file is empty (0 bytes).")

        if len(file_bytes) > settings.max_upload_size_bytes:
            raise DatasetValidationError(
                f"File size ({len(file_bytes)} bytes) exceeds configured limit of {settings.max_upload_size_bytes} bytes."
            )

        safe_name = sanitize_filename(original_filename)
        if not safe_name.lower().endswith(".csv"):
            raise DatasetValidationError("Only CSV (.csv) files are supported for ingestion.")

        checksum = self.calculate_sha256(file_bytes)
        dataset_id = f"ds_{uuid.uuid4().hex[:12]}"
        stored_filename = f"{dataset_id}_{safe_name}"
        stored_path = self.uploads_dir / stored_filename

        # Write to secure controlled uploads directory
        with open(stored_path, "wb") as f:
            f.write(file_bytes)

        # Execute comprehensive preflight validation
        try:
            preflight = self.run_preflight_validation(stored_path, dataset_id, safe_name, checksum, len(file_bytes))
        except Exception as e:
            # Clean up on fatal parse error
            if stored_path.exists():
                stored_path.unlink()
            raise DatasetValidationError(f"Failed to parse CSV file: {str(e)}")

        # Persist record in database
        has_labels = bool(preflight["label_availability"]["has_label_column"])
        has_hist = len(preflight["historical_output_columns"]) > 0

        dataset_record = DatasetRecord(
            dataset_id=dataset_id,
            filename=safe_name,
            file_path=str(stored_path),
            sha256_checksum=checksum,
            file_size_bytes=len(file_bytes),
            row_count=preflight["row_count"],
            column_count=preflight["column_count"],
            columns=json.dumps(preflight["columns"]),
            has_labels=has_labels,
            has_historical_predictions=has_hist,
            preflight_summary=json.dumps(preflight)
        )
        db.add(dataset_record)
        db.commit()
        db.refresh(dataset_record)

        audit_logger.info(
            f"Dataset ingested: id={dataset_id} rows={preflight['row_count']} status={preflight['schema_status']} "
            f"checksum={checksum[:10]}..."
        )

        return {
            "dataset_id": dataset_id,
            "filename": safe_name,
            "sha256_checksum": checksum,
            "file_size_bytes": len(file_bytes),
            "row_count": preflight["row_count"],
            "column_count": preflight["column_count"],
            "preflight": preflight
        }

    def run_preflight_validation(
        self,
        file_path: Path,
        dataset_id: str,
        filename: str,
        checksum: str,
        file_size_bytes: int
    ) -> Dict[str, Any]:
        """
        Runs exhaustive preflight validation on the saved CSV file.
        """
        # Read CSV with pandas
        try:
            df = pd.read_csv(file_path, low_memory=False)
        except Exception as exc:
            raise DatasetValidationError(f"Invalid or corrupted CSV syntax: {exc}")

        total_rows = len(df)
        if total_rows == 0:
            raise DatasetValidationError("The uploaded CSV has a valid header but contains zero data rows.")

        if total_rows > settings.max_upload_rows:
            raise DatasetValidationError(
                f"Row count ({total_rows}) exceeds configured ceiling of {settings.max_upload_rows} rows."
            )

        columns = list(df.columns)
        total_cols = len(columns)
        warnings: List[str] = []

        # 1. Schema matching: Check for required 22 features
        # Note: 'country' or 'country_enc', 'category' or 'category_enc' are acceptable
        required_numeric = [
            f for f in FEATURE_COLUMNS if f not in ("country_enc", "category_enc")
        ]
        missing_features = []
        for feat in required_numeric:
            if feat not in df.columns:
                missing_features.append(feat)

        has_country = ("country" in df.columns) or ("country_enc" in df.columns)
        has_category = ("category" in df.columns) or ("category_enc" in df.columns)

        if not has_country:
            missing_features.append("country/country_enc")
        if not has_category:
            missing_features.append("category/category_enc")

        # Check for encoding conflicts if both raw and encoded exist
        if "country" in df.columns and "country_enc" in df.columns:
            warnings.append("Dataset supplies both raw 'country' and 'country_enc'. Values will be verified for strict consistency.")
        if "category" in df.columns and "category_enc" in df.columns:
            warnings.append("Dataset supplies both raw 'category' and 'category_enc'. Values will be verified for strict consistency.")

        # 2. Missingness analysis
        missingness = {}
        total_null_cells = int(df.isnull().sum().sum())
        for col in columns:
            null_count = int(df[col].isnull().sum())
            if null_count > 0:
                missingness[col] = {
                    "null_count": null_count,
                    "null_percentage": round((null_count / total_rows) * 100.0, 2)
                }

        # 3. Invalid values check (numeric features)
        invalid_values = {}
        for col in required_numeric:
            if col in df.columns:
                series = df[col]
                # Check for non-numeric or inf
                try:
                    num_series = pd.to_numeric(series, errors="coerce")
                    nan_count = int(num_series.isnull().sum())
                    inf_count = int(np.isinf(num_series).sum()) if hasattr(num_series, "values") else 0
                    if nan_count > 0 or inf_count > 0:
                        invalid_values[col] = {
                            "non_numeric_count": nan_count,
                            "infinite_count": inf_count
                        }
                    # Negative amount check
                    if col == "amount":
                        neg_count = int((num_series < 0).sum())
                        if neg_count > 0:
                            invalid_values["amount_negative"] = neg_count
                    # Hour boundary check [0, 23]
                    if col == "hour":
                        out_bounds = int(((num_series < 0) | (num_series > 23)).sum())
                        if out_bounds > 0:
                            invalid_values["hour_out_of_bounds"] = out_bounds
                except Exception:
                    invalid_values[col] = {"error": "Failed numeric conversion"}

        # 4. Categorical coverage against Phase 1 encoders
        category_coverage = {"status": "not_applicable"}
        if "category" in df.columns:
            cat_series = df["category"].dropna().astype(str)
            known_cats = set(self.encoders.category_encoder.classes_)
            unknown_cats = set(cat_series) - known_cats
            unknown_rows = int(cat_series.isin(unknown_cats).sum())
            category_coverage = {
                "known_categories_count": len(known_cats),
                "unique_categories_in_data": int(cat_series.nunique()),
                "unknown_categories": list(unknown_cats),
                "unknown_rows_count": unknown_rows,
                "coverage_pct": round(((len(cat_series) - unknown_rows) / max(1, len(cat_series))) * 100.0, 2)
            }
            if unknown_rows > 0:
                warnings.append(
                    f"Found {len(unknown_cats)} unseen transaction categories ({unknown_rows} rows). "
                    f"These will be rejected during scoring according to strict security policy."
                )

        country_coverage = {"status": "not_applicable"}
        if "country" in df.columns:
            country_series = df["country"].dropna().astype(str)
            known_countries = set(self.encoders.country_encoder.classes_)
            unknown_countries = set(country_series) - known_countries
            unknown_rows = int(country_series.isin(unknown_countries).sum())
            country_coverage = {
                "known_countries_count": len(known_countries),
                "unique_countries_in_data": int(country_series.nunique()),
                "unknown_countries": list(unknown_countries),
                "unknown_rows_count": unknown_rows,
                "coverage_pct": round(((len(country_series) - unknown_rows) / max(1, len(country_series))) * 100.0, 2)
            }
            if unknown_rows > 0:
                warnings.append(
                    f"Found {len(unknown_countries)} unseen countries ({unknown_rows} rows). "
                    f"These will be rejected during scoring according to strict security policy."
                )

        # 5. Duplicate Transaction IDs
        duplicate_txn_ids = {"checked": False}
        if "txn_id" in df.columns:
            dup_count = int(df["txn_id"].duplicated().sum())
            duplicate_txn_ids = {
                "checked": True,
                "duplicate_count": dup_count,
                "has_duplicates": dup_count > 0
            }
            if dup_count > 0:
                sample_dups = list(df[df["txn_id"].duplicated()]["txn_id"].head(5).astype(str))
                duplicate_txn_ids["sample_duplicate_ids"] = sample_dups
                warnings.append(f"Detected {dup_count} duplicate 'txn_id' values in uploaded dataset.")

        # 6. Label Availability
        label_col = None
        for candidate in ["is_fraud", "label", "fraud_label", "ground_truth"]:
            if candidate in df.columns:
                label_col = candidate
                break

        label_avail = {
            "has_label_column": label_col is not None,
            "label_column_name": label_col
        }
        if label_col:
            val_counts = df[label_col].value_counts().to_dict()
            label_avail["distribution"] = {str(k): int(v) for k, v in val_counts.items()}
            warnings.append(
                f"Ground truth column '{label_col}' detected. This column will be strictly isolated from model features "
                f"and used exclusively for authorized offline evaluation."
            )

        # 7. Historical output columns
        historical_cols = [c for c in ["fraud_score", "predicted_label", "risk_tier", "decision"] if c in df.columns]
        if historical_cols:
            warnings.append(
                f"Historical output columns detected ({historical_cols}). These are retained for comparative audit "
                f"only and are strictly excluded from model inference inputs."
            )

        # 8. Compute overall status
        can_score = len(missing_features) == 0 and total_null_cells == 0
        if not can_score:
            if len(missing_features) > 0:
                schema_status = "INVALID"
                warnings.append(f"Missing mandatory features for inference: {missing_features}")
            else:
                schema_status = "INVALID"
                warnings.append("Dataset contains null cells in feature columns.")
        elif len(warnings) > 0:
            schema_status = "VALID_WITH_WARNINGS"
        else:
            schema_status = "VALID"

        return {
            "dataset_id": dataset_id,
            "filename": filename,
            "sha256_checksum": checksum,
            "file_size_bytes": file_size_bytes,
            "row_count": total_rows,
            "column_count": total_cols,
            "columns": columns,
            "missingness": missingness,
            "invalid_values": invalid_values,
            "category_coverage": category_coverage,
            "country_coverage": country_coverage,
            "duplicate_txn_ids": duplicate_txn_ids,
            "label_availability": label_avail,
            "historical_output_columns": historical_cols,
            "schema_status": schema_status,
            "warnings": warnings,
            "can_score": can_score
        }

    def get_dataset(self, dataset_id: str, db: Session) -> Optional[DatasetRecord]:
        return db.query(DatasetRecord).filter(DatasetRecord.dataset_id == dataset_id).first()

    def list_datasets(self, db: Session, limit: int = 50, offset: int = 0) -> List[DatasetRecord]:
        return db.query(DatasetRecord).order_by(DatasetRecord.created_at.desc()).offset(offset).limit(limit).all()
