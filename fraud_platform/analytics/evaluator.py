"""
Offline Model Evaluation Engine
Rigorous offline evaluation on explicitly verified ground truth labels.
Computes comprehensive discrimination metrics, calibration curves,
threshold sweeps, and reproducible evaluation runs.
"""
import math
import json
import uuid
from typing import Dict, Any, List, Optional, Tuple
import numpy as np
import pandas as pd
from sqlalchemy.orm import Session
from sklearn.metrics import roc_auc_score, average_precision_score

from ..config import settings
from ..db.models import DatasetRecord, BatchScoringJob, BatchScoringResult, EvaluationRun, utc_now
from ..audit.logger import audit_logger

class EvaluationError(ValueError):
    """Raised when ground truth is missing, ambiguous, or invalid."""
    pass

class OfflineEvaluator:
    """Computes offline performance and calibration metrics on scored datasets."""

    def run_evaluation(
        self,
        dataset_id: str,
        label_column: str,
        threshold: float = 0.6,
        dataset_provenance: str = "unverified_synthetic",
        job_id: Optional[str] = None,
        db: Optional[Session] = None
    ) -> Dict[str, Any]:
        """
        Executes offline model evaluation using verified ground truth labels.
        Requires explicit specification of label_column.
        """
        if db is None:
            raise ValueError("Database session required for evaluation run.")

        dataset = db.query(DatasetRecord).filter(DatasetRecord.dataset_id == dataset_id).first()
        if not dataset:
            raise EvaluationError(f"Dataset '{dataset_id}' not found.")

        # Find batch scoring job and results (avoid mixing multiple scoring jobs on the same dataset)
        if not job_id:
            latest_job = db.query(BatchScoringJob).filter(
                BatchScoringJob.dataset_id == dataset_id,
                BatchScoringJob.status.in_(["COMPLETED", "COMPLETED_WITH_ERRORS"])
            ).order_by(BatchScoringJob.created_at.desc()).first()
            if latest_job:
                job_id = latest_job.job_id

        q_results = db.query(BatchScoringResult).filter(BatchScoringResult.dataset_id == dataset_id)
        if job_id:
            q_results = q_results.filter(BatchScoringResult.job_id == job_id)

        results = q_results.order_by(BatchScoringResult.row_index.asc()).all()

        # If no results in DB, check if dataset CSV has ground truth and we need to score or pull labels
        if not results:
            raise EvaluationError(
                f"No batch scoring results found for dataset '{dataset_id}'. "
                "Execute batch scoring before running evaluation."
            )

        # Guard: Ground truth can NEVER be inferred from prediction columns
        forbidden_infer_cols = {"fraud_score", "predicted_label", "risk_tier", "decision", "model_score"}
        if label_column.lower() in forbidden_infer_cols:
            raise EvaluationError(
                f"Column '{label_column}' is a model prediction or risk tier output! "
                "Ground truth labels must NEVER be inferred from model outputs or decision tiers."
            )

        # Read source CSV to get ground truth labels directly and securely
        source_df = pd.read_csv(dataset.file_path, low_memory=False)
        if label_column not in source_df.columns:
            raise EvaluationError(
                f"Specified ground truth column '{label_column}' does not exist in dataset. "
                f"Available columns: {list(source_df.columns)}"
            )

        # Extract y_true and y_scores aligned by row index
        y_true_raw = source_df[label_column].values
        # Ensure binary numeric
        try:
            y_true = np.array([int(v) for v in y_true_raw])
        except Exception:
            raise EvaluationError(f"Ground truth column '{label_column}' contains non-binary or non-integer values.")

        unique_labels = np.unique(y_true)
        if not set(unique_labels).issubset({0, 1}):
            raise EvaluationError(
                f"Ground truth column '{label_column}' contains invalid values {unique_labels}. "
                "Only binary labels {0, 1} are supported."
            )

        # Extract model scores from results aligned by row_index
        job_rec = db.query(BatchScoringJob).filter(BatchScoringJob.job_id == job_id).first() if job_id else None
        model_id = job_rec.model_id if job_rec else "calibrated_model"
        n_rows = len(source_df)
        if len(results) != n_rows:
            audit_logger.warning(
                f"Result count ({len(results)}) differs from source row count ({n_rows}). "
                "Matching available results by row_index."
            )
            score_map = {r.row_index: r.score for r in results}
            valid_indices = [idx for idx in range(n_rows) if idx in score_map]
            y_true = y_true[valid_indices]
            y_scores = np.array([score_map[idx] for idx in valid_indices], dtype=float)
        else:
            y_scores = np.array([r.score for r in results], dtype=float)

        # 1. Confusion Matrix at specified threshold
        y_pred = (y_scores >= threshold).astype(int)

        tp = int(np.sum((y_pred == 1) & (y_true == 1)))
        fp = int(np.sum((y_pred == 1) & (y_true == 0)))
        tn = int(np.sum((y_pred == 0) & (y_true == 0)))
        fn = int(np.sum((y_pred == 0) & (y_true == 1)))

        total_samples = len(y_true)
        pos_samples = int(np.sum(y_true == 1))
        neg_samples = int(np.sum(y_true == 0))
        prevalence = round((pos_samples / max(1, total_samples)) * 100.0, 2)

        # 2. Comprehensive Classification Metrics
        accuracy = round(float((tp + tn) / max(1, total_samples)), 4)
        precision = round(float(tp / (tp + fp)), 4) if (tp + fp) > 0 else 0.0
        recall = round(float(tp / (tp + fn)), 4) if (tp + fn) > 0 else 0.0
        specificity = round(float(tn / (tn + fp)), 4) if (tn + fp) > 0 else 0.0
        fpr = round(float(fp / (fp + tn)), 4) if (fp + tn) > 0 else 0.0
        fnr = round(float(fn / (tp + fn)), 4) if (tp + fn) > 0 else 0.0
        
        if (precision + recall) > 0:
            f1 = round(float(2 * precision * recall / (precision + recall)), 4)
        else:
            f1 = 0.0

        balanced_acc = round(float((recall + specificity) / 2.0), 4)

        # Matthews Correlation Coefficient
        mcc_denom = math.sqrt(float((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn)))
        if mcc_denom > 0:
            mcc = round(float(((tp * tn) - (fp * fn)) / mcc_denom), 4)
        else:
            mcc = 0.0

        # 3. Curve Metrics (ROC-AUC & PR-AUC)
        roc_auc = None
        pr_auc = None
        if len(unique_labels) > 1:
            try:
                roc_auc = round(float(roc_auc_score(y_true, y_scores)), 4)
            except Exception:
                pass
            try:
                pr_auc = round(float(average_precision_score(y_true, y_scores)), 4)
            except Exception:
                pass

        # 4. Calibration Curve (Reliability Bins across 10 deciles)
        calibration_bins = []
        bin_edges = np.linspace(0.0, 1.0, 11)
        for b_idx in range(10):
            low, high = bin_edges[b_idx], bin_edges[b_idx + 1]
            if b_idx == 9:
                mask = (y_scores >= low) & (y_scores <= high)
            else:
                mask = (y_scores >= low) & (y_scores < high)

            count = int(np.sum(mask))
            if count > 0:
                mean_pred = round(float(np.mean(y_scores[mask])), 4)
                empirical_rate = round(float(np.mean(y_true[mask])), 4)
            else:
                mean_pred = round(float((low + high) / 2.0), 4)
                empirical_rate = 0.0

            calibration_bins.append({
                "bin_index": b_idx,
                "bin_low": round(float(low), 2),
                "bin_high": round(float(high), 2),
                "sample_count": count,
                "mean_predicted_probability": mean_pred,
                "empirical_positive_rate": empirical_rate
            })

        # 5. Threshold Sweep (19 points from 0.05 to 0.95 in 0.05 increments)
        threshold_sweep = []
        for th in np.arange(0.05, 0.96, 0.05):
            th_round = round(float(th), 2)
            preds = (y_scores >= th_round).astype(int)
            sw_tp = int(np.sum((preds == 1) & (y_true == 1)))
            sw_fp = int(np.sum((preds == 1) & (y_true == 0)))
            sw_tn = int(np.sum((preds == 0) & (y_true == 0)))
            sw_fn = int(np.sum((preds == 0) & (y_true == 1)))

            sw_prec = round(float(sw_tp / (sw_tp + sw_fp)), 4) if (sw_tp + sw_fp) > 0 else 0.0
            sw_rec = round(float(sw_tp / (sw_tp + sw_fn)), 4) if (sw_tp + sw_fn) > 0 else 0.0
            sw_f1 = round(float(2 * sw_prec * sw_rec / (sw_prec + sw_rec)), 4) if (sw_prec + sw_rec) > 0 else 0.0
            sw_fpr = round(float(sw_fp / (sw_fp + sw_tn)), 4) if (sw_fp + sw_tn) > 0 else 0.0

            threshold_sweep.append({
                "threshold": th_round,
                "tp": sw_tp,
                "fp": sw_fp,
                "tn": sw_tn,
                "fn": sw_fn,
                "precision": sw_prec,
                "recall": sw_rec,
                "f1_score": sw_f1,
                "false_positive_rate": sw_fpr,
                "flagged_fraud_count": sw_tp + sw_fp
            })

        # 6. Sampled Curve Points for Frontend Visualizations
        roc_curve_points = []
        pr_curve_points = []
        for sw in threshold_sweep:
            roc_curve_points.append({
                "threshold": sw["threshold"],
                "fpr": sw["false_positive_rate"],
                "tpr": sw["recall"]
            })
            pr_curve_points.append({
                "threshold": sw["threshold"],
                "recall": sw["recall"],
                "precision": sw["precision"]
            })

        # 7. Methodology Caveats
        caveats = [
            f"Dataset provenance declared as '{dataset_provenance}'.",
            "Threshold sweep evaluates operational operating points without model retraining or parameter fitting.",
            "Historical prediction columns and risk tiers from input CSV were strictly isolated from evaluation ground truth."
        ]
        if "synthetic" in dataset_provenance.lower() or "test_synthetic" in dataset.filename.lower():
            caveats.append(
                "NOTICE: This dataset contains synthetic transactions. Reported performance metrics are illustrative "
                "of synthetic pattern detection and must NOT be cited as evidence of real-world banking generalization."
            )

        metrics_dict = {
            "accuracy": accuracy,
            "precision": precision,
            "recall": recall,
            "specificity": specificity,
            "f1_score": f1,
            "false_positive_rate": fpr,
            "false_negative_rate": fnr,
            "balanced_accuracy": balanced_acc,
            "matthews_corrcoef": mcc,
            "roc_auc": roc_auc,
            "pr_auc": pr_auc
        }

        confusion_matrix = {
            "true_positives": tp,
            "false_positives": fp,
            "true_negatives": tn,
            "false_negatives": fn
        }

        # Persist EvaluationRun in Database
        eval_id = f"eval_{uuid.uuid4().hex[:12]}"
        eval_record = EvaluationRun(
            eval_id=eval_id,
            dataset_id=dataset_id,
            job_id=job_id,
            model_id=model_id,
            threshold=threshold,
            dataset_provenance=dataset_provenance,
            metrics_json=json.dumps(metrics_dict),
            confusion_matrix_json=json.dumps(confusion_matrix),
            pr_curve_json=json.dumps(pr_curve_points),
            roc_curve_json=json.dumps(roc_curve_points),
            calibration_json=json.dumps(calibration_bins),
            threshold_sweep_json=json.dumps(threshold_sweep)
        )
        db.add(eval_record)
        db.commit()
        db.refresh(eval_record)

        audit_logger.info(
            f"Completed evaluation run: id={eval_id} dataset={dataset_id} threshold={threshold} "
            f"F1={f1} ROC-AUC={roc_auc} PR-AUC={pr_auc}"
        )

        return {
            "eval_id": eval_id,
            "dataset_id": dataset_id,
            "job_id": job_id,
            "model_id": model_id,
            "threshold": threshold,
            "dataset_provenance": dataset_provenance,
            "total_samples": total_samples,
            "positive_samples": pos_samples,
            "negative_samples": neg_samples,
            "positive_prevalence_pct": prevalence,
            "metrics": metrics_dict,
            "confusion_matrix": confusion_matrix,
            "pr_curve": pr_curve_points,
            "roc_curve": roc_curve_points,
            "calibration": calibration_bins,
            "threshold_sweep": threshold_sweep,
            "methodology_caveats": caveats,
            "created_at": eval_record.created_at.isoformat() if eval_record.created_at else None
        }

    def get_evaluation(self, eval_id: str, db: Session) -> Optional[EvaluationRun]:
        return db.query(EvaluationRun).filter(EvaluationRun.eval_id == eval_id).first()

    def list_evaluations(self, db: Session, limit: int = 50, offset: int = 0) -> List[EvaluationRun]:
        return db.query(EvaluationRun).order_by(EvaluationRun.created_at.desc()).offset(offset).limit(limit).all()
