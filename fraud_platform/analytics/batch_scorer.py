"""
Batch Scorer
Asynchronous chunked batch inference pipeline with job lifecycle tracking,
cancellation support, DB persistence, and formula-injection-safe CSV export.
"""
import os
import csv
import time
import uuid
import asyncio
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List, Optional, Set
import pandas as pd
import numpy as np
from sqlalchemy.orm import Session

from ..config import settings
from ..db.session import SessionLocal
from ..db.models import DatasetRecord, BatchScoringJob, BatchScoringResult, utc_now
from ..models.registry import ModelRegistry
from ..preprocessing.preprocessor import TransactionPreprocessor, FeatureValidationError
from ..decision.risk_engine import DecisionEngine
from ..audit.logger import audit_logger

# Ensure export directory exists
settings.exports_dir.mkdir(parents=True, exist_ok=True)

def sanitize_csv_cell(value: Any) -> Any:
    """
    Guards against CSV formula injection (DDE/Formula Execution).
    Prepends a single quote to strings starting with '=', '+', '-', or '@'.
    """
    if isinstance(value, str):
        if len(value) > 0 and value[0] in ("=", "+", "-", "@", "\t", "\r"):
            return f"'{value}"
    return value

class BatchScorer:
    """Coordinates background batch scoring jobs on uploaded datasets."""
    def __init__(
        self,
        registry: Optional[ModelRegistry] = None,
        preprocessor: Optional[TransactionPreprocessor] = None,
        decision_engine: Optional[DecisionEngine] = None
    ):
        self.registry = registry or ModelRegistry()
        self.preprocessor = preprocessor or TransactionPreprocessor()
        self.decision_engine = decision_engine or DecisionEngine()
        self.exports_dir = settings.exports_dir
        self.exports_dir.mkdir(parents=True, exist_ok=True)
        # In-memory tracking of active cancellation requests
        self._cancellation_requests: Set[str] = set()
        # Active background tasks
        self._running_tasks: Dict[str, asyncio.Task] = {}

    def create_job(
        self,
        dataset_id: str,
        model_id: Optional[str],
        db: Session
    ) -> BatchScoringJob:
        """Initializes and persists a new BatchScoringJob record."""
        dataset = db.query(DatasetRecord).filter(DatasetRecord.dataset_id == dataset_id).first()
        if not dataset:
            raise ValueError(f"Dataset '{dataset_id}' not found.")

        chosen_model = model_id or settings.default_model_name
        # Validate that model exists in registry
        self.registry.get_model(chosen_model)

        job_id = f"job_{uuid.uuid4().hex[:12]}"
        job = BatchScoringJob(
            job_id=job_id,
            dataset_id=dataset_id,
            model_id=chosen_model,
            status="QUEUED",
            total_rows=dataset.row_count,
            processed_rows=0,
            failed_rows=0,
            progress_pct=0.0,
            throughput_ops_sec=0.0
        )
        db.add(job)
        db.commit()
        db.refresh(job)

        audit_logger.info(f"Created batch scoring job: id={job_id} dataset={dataset_id} model={chosen_model}")
        return job

    def cancel_job(self, job_id: str, db: Session) -> bool:
        """Requests cancellation of an ongoing or queued batch job."""
        job = db.query(BatchScoringJob).filter(BatchScoringJob.job_id == job_id).first()
        if not job:
            return False

        if job.status in ("COMPLETED", "COMPLETED_WITH_ERRORS", "FAILED", "CANCELLED"):
            return False

        self._cancellation_requests.add(job_id)
        job.status = "CANCELLED"
        job.end_time = utc_now()
        db.commit()
        audit_logger.info(f"Cancellation requested for job {job_id}")
        return True

    async def run_scoring_job(self, job_id: str, batch_size: int = 1000, db_session: Optional[Session] = None):
        """
        Background worker that streams CSV chunks through preprocessing and inference,
        persists BatchScoringResults, updates progress, and produces a sanitized CSV export.
        """
        close_db = False
        if db_session is not None:
            db = db_session
        else:
            db = SessionLocal()
            close_db = True
        try:
            job = db.query(BatchScoringJob).filter(BatchScoringJob.job_id == job_id).first()
            if not job:
                audit_logger.error(f"Cannot run job {job_id}: Job not found in database.")
                return

            dataset = db.query(DatasetRecord).filter(DatasetRecord.dataset_id == job.dataset_id).first()
            if not dataset or not os.path.exists(dataset.file_path):
                job.status = "FAILED"
                job.error_details = "Source dataset file is missing from filesystem."
                job.end_time = utc_now()
                db.commit()
                return

            # Check if cancelled before starting
            if job_id in self._cancellation_requests:
                job.status = "CANCELLED"
                job.end_time = utc_now()
                db.commit()
                return

            # Transition to VALIDATING then RUNNING
            job.status = "VALIDATING"
            job.start_time = utc_now()
            db.commit()

            model = self.registry.get_model(job.model_id)

            job.status = "RUNNING"
            db.commit()

            # Output export path
            export_filename = f"scored_{job.dataset_id}_{job.model_id}_{job_id}.csv"
            export_path = self.exports_dir / export_filename

            # Read source CSV in chunks to maintain bounded memory footprint
            total_processed = 0
            total_failed = 0
            job_start_clock = time.perf_counter()

            # Initialize CSV writer
            export_file = open(export_path, "w", newline="", encoding="utf-8")
            csv_writer = None

            chunk_iter = pd.read_csv(dataset.file_path, chunksize=batch_size, low_memory=False)

            for chunk_idx, raw_chunk in enumerate(chunk_iter):
                # Check cancellation request
                if job_id in self._cancellation_requests:
                    job.status = "CANCELLED"
                    job.end_time = utc_now()
                    db.commit()
                    export_file.close()
                    audit_logger.info(f"Batch scoring job {job_id} was successfully cancelled.")
                    return

                chunk_rows = len(raw_chunk)
                start_row_idx = chunk_idx * batch_size

                # Preprocess & Score
                chunk_scores = []
                chunk_decisions = []
                chunk_tiers = []
                chunk_latencies = []
                chunk_valid_mask = []

                # Vectorized or row-by-row fallback for chunk
                try:
                    features_df, meta_df = self.preprocessor.preprocess_batch(raw_chunk)
                    t0 = time.perf_counter()
                    scores = model.predict_scores(features_df)
                    score_latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
                    per_item_lat = round(score_latency_ms / max(1, len(scores)), 3)
                    decisions, tiers = self.decision_engine.classify_batch(scores)

                    results_to_insert = []
                    for i in range(chunk_rows):
                        global_row_idx = start_row_idx + i
                        score_val = float(scores[i])
                        dec_val = decisions[i]
                        tier_val = tiers[i]

                        # Extract metadata fields
                        source_id = str(raw_chunk.iloc[i].get("txn_id", f"txn_{global_row_idx}"))
                        acc_id = str(raw_chunk.iloc[i].get("account_id")) if pd.notna(raw_chunk.iloc[i].get("account_id")) else None
                        mer_id = str(raw_chunk.iloc[i].get("merchant_id")) if pd.notna(raw_chunk.iloc[i].get("merchant_id")) else None
                        amt_val = float(raw_chunk.iloc[i].get("amount", 0.0))
                        country_val = str(raw_chunk.iloc[i].get("country", "UNKNOWN"))
                        cat_val = str(raw_chunk.iloc[i].get("category", "UNKNOWN"))

                        # Evaluation ground truth if present
                        gt_label = None
                        for cand in ["is_fraud", "label", "fraud_label", "ground_truth"]:
                            if cand in raw_chunk.columns and pd.notna(raw_chunk.iloc[i].get(cand)):
                                try:
                                    gt_label = int(raw_chunk.iloc[i][cand])
                                except Exception:
                                    pass
                                break

                        # Historical score/decision if present
                        hist_score = None
                        if "fraud_score" in raw_chunk.columns and pd.notna(raw_chunk.iloc[i]["fraud_score"]):
                            try:
                                hist_score = float(raw_chunk.iloc[i]["fraud_score"])
                            except Exception:
                                pass

                        hist_dec = None
                        for cand in ["predicted_label", "decision"]:
                            if cand in raw_chunk.columns and pd.notna(raw_chunk.iloc[i][cand]):
                                hist_dec = str(raw_chunk.iloc[i][cand])
                                break

                        item_res = BatchScoringResult(
                            result_id=f"res_{uuid.uuid4().hex[:12]}",
                            job_id=job_id,
                            dataset_id=job.dataset_id,
                            row_index=global_row_idx,
                            source_txn_id=source_id,
                            account_id=acc_id,
                            merchant_id=mer_id,
                            amount=amt_val,
                            country=country_val,
                            category=cat_val,
                            score=score_val,
                            score_semantics=model.score_semantics,
                            decision=dec_val,
                            risk_tier=tier_val,
                            latency_ms=per_item_lat,
                            ground_truth_label=gt_label,
                            historical_score=hist_score,
                            historical_decision=hist_dec
                        )
                        results_to_insert.append(item_res)

                    # Bulk insert into DB
                    db.bulk_save_objects(results_to_insert)
                    db.commit()

                    total_processed += chunk_rows

                    # Prepare scored CSV rows
                    augmented_chunk = raw_chunk.copy()
                    augmented_chunk["model_id"] = model.model_id
                    augmented_chunk["model_score"] = [round(float(s), 6) for s in scores]
                    augmented_chunk["model_decision"] = decisions
                    augmented_chunk["model_risk_tier"] = tiers
                    augmented_chunk["scored_at"] = datetime.now(timezone.utc).isoformat()

                    # Write to sanitized CSV
                    if csv_writer is None:
                        # Write header
                        export_headers = list(augmented_chunk.columns)
                        csv_writer = csv.writer(export_file)
                        csv_writer.writerow(export_headers)

                    for row_dict in augmented_chunk.to_dict(orient="records"):
                        sanitized_row = [sanitize_csv_cell(row_dict[col]) for col in export_headers]
                        csv_writer.writerow(sanitized_row)

                except Exception as chunk_exc:
                    # Handle chunk-level errors gracefully
                    audit_logger.warning(f"Error scoring chunk {chunk_idx} of job {job_id}: {chunk_exc}")
                    total_failed += chunk_rows
                    job.error_details = f"Errors encountered in chunk {chunk_idx}: {str(chunk_exc)}"

                # Update progress in DB
                elapsed_sec = max(0.001, time.perf_counter() - job_start_clock)
                ops_sec = total_processed / elapsed_sec
                progress = min(100.0, ((total_processed + total_failed) / max(1, job.total_rows)) * 100.0)

                job.processed_rows = total_processed
                job.failed_rows = total_failed
                job.progress_pct = progress
                job.throughput_ops_sec = ops_sec
                job.updated_at = utc_now()
                db.commit()

                # Yield to event loop to allow other requests/cancellations
                await asyncio.sleep(0.01)

            export_file.close()

            # Mark completion
            job.end_time = utc_now()
            job.scored_file_path = str(export_path)
            if total_failed == 0:
                job.status = "COMPLETED"
            elif total_processed > 0:
                job.status = "COMPLETED_WITH_ERRORS"
            else:
                job.status = "FAILED"

            db.commit()
            audit_logger.info(
                f"Batch scoring job {job_id} finished with status={job.status}: "
                f"processed={total_processed} failed={total_failed} throughput={job.throughput_ops_sec:.1f} ops/s"
            )

        except Exception as e:
            audit_logger.error(f"Fatal error in batch scoring worker for job {job_id}: {e}", exc_info=True)
            try:
                job = db.query(BatchScoringJob).filter(BatchScoringJob.job_id == job_id).first()
                if job:
                    job.status = "FAILED"
                    job.error_details = str(e)
                    job.end_time = utc_now()
                    db.commit()
            except Exception:
                pass
        finally:
            self._cancellation_requests.discard(job_id)
            if job_id in self._running_tasks:
                del self._running_tasks[job_id]
            if close_db:
                db.close()

    def get_job(self, job_id: str, db: Session) -> Optional[BatchScoringJob]:
        return db.query(BatchScoringJob).filter(BatchScoringJob.job_id == job_id).first()

    def list_jobs(self, db: Session, limit: int = 50, offset: int = 0) -> List[BatchScoringJob]:
        return db.query(BatchScoringJob).order_by(BatchScoringJob.created_at.desc()).offset(offset).limit(limit).all()

    def get_paginated_results(
        self,
        job_id: str,
        db: Session,
        page: int = 1,
        page_size: int = 50
    ) -> Dict[str, Any]:
        """Fetches paginated results for a completed batch job."""
        query = db.query(BatchScoringResult).filter(BatchScoringResult.job_id == job_id)
        total = query.count()
        offset = (page - 1) * page_size
        items = query.order_by(BatchScoringResult.row_index.asc()).offset(offset).limit(page_size).all()
        total_pages = max(1, (total + page_size - 1) // page_size)

        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "items": [it.to_dict() for it in items]
        }
