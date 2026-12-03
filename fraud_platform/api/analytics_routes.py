"""
FastAPI Routes for Phase 3 Analytics, Batch Scoring, Investigation,
Offline Evaluation, Feature Explainability, Graph Analytics, and Reports.
"""
import os
import asyncio
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Query, BackgroundTasks, Body
from fastapi.responses import FileResponse, JSONResponse, Response
from sqlalchemy.orm import Session

from ..db.session import get_db
from ..schemas.analytics import (
    PreflightReport,
    DatasetUploadResponse,
    DatasetSummary,
    BatchScoringRequest,
    BatchJobProgress,
    PaginatedScoredResultsResponse,
    TransactionFilterParams,
    TransactionDetailResponse,
    PaginatedTransactionsResponse,
    EvaluationRequest,
    EvaluationMetricResponse,
    TransactionExplanationResponse,
    GlobalImportanceResponse,
    GraphBuildRequest,
    GraphSummaryResponse,
    GraphNeighborhoodResponse,
    SuspiciousClustersResponse,
    GenerateReportRequest,
    GeneratedReportSummary,
    CreateCaseRequest,
    CaseTransitionRequest,
    CaseMetadataUpdateRequest,
    CaseNoteRequest,
    CaseEvidenceLinkRequest,
    CaseReportRequest,
)
from ..analytics.dataset_manager import DatasetManager, DatasetValidationError
from ..analytics.batch_scorer import BatchScorer
from ..analytics.investigation import InvestigationService
from ..analytics.evaluator import OfflineEvaluator, EvaluationError
from ..analytics.explainer import FeatureExplainer
from ..analytics.graph_analytics import GraphAnalyticsEngine
from ..analytics.reporter import ReportGenerator
from ..analytics.case_manager import CaseManager
from ..audit.logger import audit_logger
from .security import require_role

analytics_router = APIRouter(
    tags=["Phase 3 Analytics & Investigation"],
    dependencies=[Depends(require_role("viewer"))],
)

# Singletons for services
dataset_mgr = DatasetManager()
batch_scorer = BatchScorer()
investigation_svc = InvestigationService()
evaluator = OfflineEvaluator()
explainer = FeatureExplainer()
graph_engine = GraphAnalyticsEngine()
reporter = ReportGenerator()
case_mgr = CaseManager()

# ============================================================================
# 1. Dataset Management Endpoints
# ============================================================================

@analytics_router.post(
    "/datasets/upload",
    response_model=DatasetUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload CSV Dataset with Preflight Integrity Verification",
    dependencies=[Depends(require_role("analyst"))]
)
async def upload_dataset_endpoint(
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """
    Accepts CSV uploads, computes SHA-256 checksum, validates schema and categories,
    checks for missing/invalid values, and returns an extensive preflight report.
    """
    try:
        content = await file.read()
        res = dataset_mgr.upload_dataset(
            file_bytes=content,
            original_filename=file.filename or "dataset.csv",
            db=db
        )
        return res
    except DatasetValidationError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))
    except Exception as exc:
        audit_logger.error(f"Error processing dataset upload: {exc}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Dataset processing failure: {str(exc)}"
        )

@analytics_router.get(
    "/datasets",
    response_model=List[DatasetSummary],
    summary="List Uploaded Datasets"
)
def list_datasets_endpoint(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db)
):
    records = dataset_mgr.list_datasets(db, limit=limit, offset=offset)
    return [r.to_dict() for r in records]

@analytics_router.get(
    "/datasets/{dataset_id}",
    response_model=DatasetSummary,
    summary="Get Dataset Details and Preflight Summary"
)
def get_dataset_endpoint(
    dataset_id: str,
    db: Session = Depends(get_db)
):
    record = dataset_mgr.get_dataset(dataset_id, db)
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Dataset '{dataset_id}' not found.")
    return record.to_dict()

@analytics_router.get(
    "/datasets/{dataset_id}/progress",
    summary="Get Batch Scoring Progress for Dataset"
)
def get_dataset_progress_endpoint(
    dataset_id: str,
    db: Session = Depends(get_db)
):
    from ..db.models import BatchScoringJob
    job = db.query(BatchScoringJob).filter(
        BatchScoringJob.dataset_id == dataset_id
    ).order_by(BatchScoringJob.created_at.desc()).first()

    if not job:
        return {
            "dataset_id": dataset_id,
            "has_job": False,
            "status": "NOT_STARTED",
            "progress_pct": 0.0
        }
    return {
        "dataset_id": dataset_id,
        "has_job": True,
        "job": job.to_dict()
    }

@analytics_router.post(
    "/datasets/{dataset_id}/score",
    response_model=BatchJobProgress,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Trigger Asynchronous Batch Scoring on Dataset",
    dependencies=[Depends(require_role("analyst"))]
)
async def score_dataset_endpoint(
    dataset_id: str,
    payload: BatchScoringRequest = BatchScoringRequest(),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    db: Session = Depends(get_db)
):
    """
    Initiates asynchronous chunked batch scoring using the verified model registry.
    """
    try:
        job = batch_scorer.create_job(
            dataset_id=dataset_id,
            model_id=payload.model_id,
            db=db
        )
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))

    # Schedule background processing
    batch_size = payload.batch_size or 1000
    background_tasks.add_task(batch_scorer.run_scoring_job, job.job_id, batch_size)

    return job.to_dict()

@analytics_router.get(
    "/datasets/{dataset_id}/results",
    response_model=PaginatedScoredResultsResponse,
    summary="Get Paginated Scored Results for Dataset"
)
def get_dataset_results_endpoint(
    dataset_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db)
):
    from ..db.models import BatchScoringJob
    job = db.query(BatchScoringJob).filter(
        BatchScoringJob.dataset_id == dataset_id
    ).order_by(BatchScoringJob.created_at.desc()).first()

    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"No scoring jobs found for dataset '{dataset_id}'.")

    return batch_scorer.get_paginated_results(job.job_id, db, page=page, page_size=page_size)

@analytics_router.get(
    "/datasets/{dataset_id}/download/scored-csv",
    summary="Download Sanitized Scored CSV for Dataset"
)
def download_dataset_scored_csv_endpoint(
    dataset_id: str,
    db: Session = Depends(get_db)
):
    from ..db.models import BatchScoringJob
    job = db.query(BatchScoringJob).filter(
        BatchScoringJob.dataset_id == dataset_id,
        BatchScoringJob.status.in_(["COMPLETED", "COMPLETED_WITH_ERRORS"])
    ).order_by(BatchScoringJob.created_at.desc()).first()

    if not job or not job.scored_file_path or not os.path.exists(job.scored_file_path):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scored CSV export not available for this dataset.")

    filename = os.path.basename(job.scored_file_path)
    return FileResponse(
        path=job.scored_file_path,
        filename=filename,
        media_type="text/csv"
    )

# ============================================================================
# 2. Batch Scoring Jobs Endpoints
# ============================================================================

@analytics_router.get(
    "/jobs",
    response_model=List[BatchJobProgress],
    summary="List Batch Scoring Jobs"
)
def list_jobs_endpoint(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db)
):
    jobs = batch_scorer.list_jobs(db, limit=limit, offset=offset)
    return [j.to_dict() for j in jobs]

@analytics_router.get(
    "/jobs/{job_id}",
    response_model=BatchJobProgress,
    summary="Get Batch Job Status and Progress"
)
def get_job_endpoint(
    job_id: str,
    db: Session = Depends(get_db)
):
    job = batch_scorer.get_job(job_id, db)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Job '{job_id}' not found.")
    return job.to_dict()

@analytics_router.post(
    "/jobs/{job_id}/cancel",
    summary="Cancel Ongoing Batch Scoring Job",
    dependencies=[Depends(require_role("analyst"))]
)
def cancel_job_endpoint(
    job_id: str,
    db: Session = Depends(get_db)
):
    success = batch_scorer.cancel_job(job_id, db)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Job '{job_id}' cannot be cancelled (either not found or already completed/failed)."
        )
    return {"job_id": job_id, "status": "CANCELLED", "message": "Cancellation request submitted."}

@analytics_router.get(
    "/jobs/{job_id}/results",
    response_model=PaginatedScoredResultsResponse,
    summary="Get Paginated Results for a Specific Job"
)
def get_job_results_endpoint(
    job_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db)
):
    job = batch_scorer.get_job(job_id, db)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Job '{job_id}' not found.")
    return batch_scorer.get_paginated_results(job_id, db, page=page, page_size=page_size)

# ============================================================================
# 3. Investigation Endpoints
# ============================================================================

@analytics_router.get(
    "/investigation/transactions",
    response_model=PaginatedTransactionsResponse,
    summary="Filter and Query Transactions Across Batch & Streaming Sources"
)
def query_transactions_endpoint(
    transaction_id: Optional[str] = None,
    dataset_id: Optional[str] = None,
    job_id: Optional[str] = None,
    session_id: Optional[str] = None,
    source: Optional[str] = Query("all", description="Source: 'batch', 'stream', or 'all'"),
    decision: Optional[str] = None,
    risk_tier: Optional[str] = None,
    review_status: Optional[str] = None,
    min_score: Optional[float] = None,
    max_score: Optional[float] = None,
    min_amount: Optional[float] = None,
    max_amount: Optional[float] = None,
    country: Optional[str] = None,
    category: Optional[str] = None,
    account_id: Optional[str] = None,
    merchant_id: Optional[str] = None,
    sort_by: Optional[str] = "score",
    sort_order: Optional[str] = "desc",
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    params = TransactionFilterParams(
        transaction_id=transaction_id,
        dataset_id=dataset_id,
        job_id=job_id,
        session_id=session_id,
        source=source,
        decision=decision,
        risk_tier=risk_tier,
        review_status=review_status,
        min_score=min_score,
        max_score=max_score,
        min_amount=min_amount,
        max_amount=max_amount,
        country=country,
        category=category,
        account_id=account_id,
        merchant_id=merchant_id,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size
    )
    return investigation_svc.query_transactions(params, db)

@analytics_router.get(
    "/investigation/transactions/{transaction_id}",
    response_model=TransactionDetailResponse,
    summary="Detailed Forensic Drilldown for Single Transaction"
)
def get_transaction_detail_endpoint(
    transaction_id: str,
    db: Session = Depends(get_db)
):
    detail = investigation_svc.get_transaction_detail(transaction_id, db)
    if not detail:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Transaction '{transaction_id}' not found.")
    
    # Optionally attach local explanation
    try:
        # Prepopulate features
        raw_feat = detail.get("raw_features", {})
        if raw_feat:
            # Add defaults for required features if missing in simple dict
            expl_res = explainer.explain_transaction(raw_feat, model_id=detail.get("model_id"))
            detail["explanation"] = expl_res
    except Exception:
        pass

    return detail

@analytics_router.get(
    "/investigation/cases",
    summary="List Review Cases"
)
def list_cases_endpoint(
    status: Optional[str] = None,
    priority: Optional[str] = None,
    assignee: Optional[str] = None,
    origin_type: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db)
):
    return case_mgr.list_cases(
        db=db,
        status=status,
        priority=priority,
        assignee=assignee,
        origin_type=origin_type,
        search=search,
        limit=limit,
        offset=offset,
    )

@analytics_router.post(
    "/investigation/cases",
    status_code=status.HTTP_201_CREATED,
    summary="Create Investigation Case from Alert(s), Transaction, Graph Cluster, or Manual Triage",
    dependencies=[Depends(require_role("analyst"))]
)
def create_case_endpoint(
    payload: CreateCaseRequest,
    db: Session = Depends(get_db)
):
    try:
        return case_mgr.create_case(
            db=db,
            title=payload.title,
            summary=payload.summary,
            origin_type=payload.origin_type,
            origin_ref=payload.origin_ref,
            priority=payload.priority,
            assignee=payload.assignee,
            actor=payload.actor,
            alert_ids=payload.alert_ids,
            transaction_ids=payload.transaction_ids,
            account_ids=payload.account_ids,
            merchant_ids=payload.merchant_ids,
            cluster_id=payload.cluster_id,
            cluster_metadata=payload.cluster_metadata,
            initial_note=payload.initial_note,
        )
    except KeyError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@analytics_router.get(
    "/investigation/cases/{case_id}",
    summary="Get Investigation Case Details, Evidence, Notes, and History"
)
def get_case_detail_endpoint(
    case_id: str,
    db: Session = Depends(get_db)
):
    try:
        return case_mgr.get_case_detail(case_id, db)
    except KeyError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

@analytics_router.post(
    "/investigation/cases/{case_id}/transition",
    summary="Transition Case Status Through Validated Lifecycle",
    dependencies=[Depends(require_role("analyst"))]
)
def transition_case_endpoint(
    case_id: str,
    payload: CaseTransitionRequest,
    db: Session = Depends(get_db)
):
    try:
        return case_mgr.transition_case(
            db=db,
            case_id=case_id,
            new_status=payload.status,
            actor=payload.actor,
            notes=payload.notes,
            disposition=payload.disposition,
        )
    except KeyError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@analytics_router.patch(
    "/investigation/cases/{case_id}",
    summary="Update Case Priority, Assignee, Summary, or Disposition",
    dependencies=[Depends(require_role("analyst"))]
)
def update_case_metadata_endpoint(
    case_id: str,
    payload: CaseMetadataUpdateRequest,
    db: Session = Depends(get_db)
):
    try:
        return case_mgr.update_case_metadata(
            db=db,
            case_id=case_id,
            actor=payload.actor,
            priority=payload.priority,
            assignee=payload.assignee,
            title=payload.title,
            summary=payload.summary,
            disposition=payload.disposition,
        )
    except KeyError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@analytics_router.post(
    "/investigation/cases/{case_id}/notes",
    status_code=status.HTTP_201_CREATED,
    summary="Add Investigation Note to Case",
    dependencies=[Depends(require_role("analyst"))]
)
def add_case_note_endpoint(
    case_id: str,
    payload: CaseNoteRequest,
    db: Session = Depends(get_db)
):
    try:
        return case_mgr.add_note(db=db, case_id=case_id, content=payload.content, author=payload.author)
    except KeyError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@analytics_router.post(
    "/investigation/cases/{case_id}/evidence",
    status_code=status.HTTP_201_CREATED,
    summary="Link Evidence (Alert, Transaction, Account, Merchant, Cluster) to Case",
    dependencies=[Depends(require_role("analyst"))]
)
def link_case_evidence_endpoint(
    case_id: str,
    payload: CaseEvidenceLinkRequest,
    db: Session = Depends(get_db)
):
    try:
        return case_mgr.link_evidence(
            db=db,
            case_id=case_id,
            evidence_type=payload.evidence_type,
            reference_id=payload.reference_id,
            title=payload.title,
            details=payload.details,
            actor=payload.actor,
        )
    except KeyError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@analytics_router.delete(
    "/investigation/cases/{case_id}/evidence/{evidence_id}",
    summary="Unlink Evidence from Case (Audited)",
    dependencies=[Depends(require_role("analyst"))]
)
def unlink_case_evidence_endpoint(
    case_id: str,
    evidence_id: str,
    actor: str = Query("analyst"),
    db: Session = Depends(get_db)
):
    try:
        return case_mgr.unlink_evidence(db=db, case_id=case_id, evidence_id=evidence_id, actor=actor)
    except KeyError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

@analytics_router.post(
    "/investigation/cases/{case_id}/report",
    response_model=GeneratedReportSummary,
    status_code=status.HTTP_201_CREATED,
    summary="Export Case Investigation HTML Report",
    dependencies=[Depends(require_role("analyst"))]
)
def export_case_report_endpoint(
    case_id: str,
    payload: Optional[CaseReportRequest] = Body(None),
    db: Session = Depends(get_db)
):
    try:
        detail = case_mgr.get_case_detail(case_id, db)
        rep = reporter.generate_case_report(
            case_detail=detail,
            report_title=payload.report_title if payload else None,
            db=db,
        )
        return {
            "report_id": rep.report_id,
            "dataset_id": rep.dataset_id,
            "job_id": rep.job_id,
            "eval_id": rep.eval_id,
            "case_id": rep.case_id,
            "report_type": rep.report_type or "case",
            "report_title": rep.report_title,
            "html_url": f"/reports/{rep.report_id}/download/html",
            "csv_export_url": None,
            "summary": rep.to_dict()["summary"],
            "created_at": rep.created_at.isoformat() if rep.created_at else None,
        }
    except KeyError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

# ============================================================================
# 4. Offline Model Evaluation Endpoints
# ============================================================================

@analytics_router.post(
    "/evaluation/run",
    response_model=EvaluationMetricResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Execute Offline Model Evaluation on Verified Ground Truth",
    dependencies=[Depends(require_role("analyst"))]
)
def run_evaluation_endpoint(
    payload: EvaluationRequest,
    db: Session = Depends(get_db)
):
    try:
        return evaluator.run_evaluation(
            dataset_id=payload.dataset_id,
            label_column=payload.label_column,
            threshold=payload.threshold or 0.6,
            dataset_provenance=payload.dataset_provenance or "unverified_synthetic",
            job_id=payload.job_id,
            db=db
        )
    except EvaluationError as ee:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ee))
    except Exception as exc:
        audit_logger.error(f"Error in evaluation execution: {exc}", exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))

@analytics_router.get(
    "/evaluation/runs",
    summary="List Offline Evaluation Runs"
)
def list_evaluations_endpoint(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db)
):
    runs = evaluator.list_evaluations(db, limit=limit, offset=offset)
    return [r.to_dict() for r in runs]

@analytics_router.get(
    "/evaluation/runs/{eval_id}",
    response_model=EvaluationMetricResponse,
    summary="Get Evaluation Run Metrics, Confusion Matrix, and Calibration Data"
)
def get_evaluation_endpoint(
    eval_id: str,
    db: Session = Depends(get_db)
):
    run = evaluator.get_evaluation(eval_id, db)
    if not run:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Evaluation run '{eval_id}' not found.")
    
    d = run.to_dict()
    return {
        "eval_id": d["eval_id"],
        "dataset_id": d["dataset_id"],
        "job_id": d["job_id"],
        "model_id": d["model_id"],
        "threshold": d["threshold"],
        "dataset_provenance": d["dataset_provenance"],
        "total_samples": d["total_samples"],
        "positive_samples": d["positive_samples"],
        "negative_samples": d["negative_samples"],
        "positive_prevalence_pct": d["positive_prevalence_pct"],
        "metrics": d["metrics"],
        "confusion_matrix": d["confusion_matrix"],
        "pr_curve": d["pr_curve"],
        "roc_curve": d["roc_curve"],
        "calibration": d["calibration"],
        "threshold_sweep": d["threshold_sweep"],
        "methodology_caveats": d["methodology_caveats"],
        "created_at": d["created_at"]
    }

# ============================================================================
# 5. Feature Explainability Endpoints
# ============================================================================

@analytics_router.post(
    "/explain/transaction",
    response_model=TransactionExplanationResponse,
    summary="Compute Local TreeSHAP Feature Attributions for Transaction Payload"
)
def explain_transaction_payload_endpoint(
    record: Dict[str, Any],
    model_id: Optional[str] = Query(None, description="Model ID to explain")
):
    try:
        return explainer.explain_transaction(record, model_id=model_id)
    except Exception as exc:
        audit_logger.error(f"Error computing transaction explanation: {exc}", exc_info=True)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

@analytics_router.get(
    "/explain/transaction/{transaction_id}",
    response_model=TransactionExplanationResponse,
    summary="Compute or Retrieve Explanation for Existing Transaction by ID"
)
def explain_transaction_by_id_endpoint(
    transaction_id: str,
    db: Session = Depends(get_db)
):
    detail = investigation_svc.get_transaction_detail(transaction_id, db)
    if not detail:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Transaction '{transaction_id}' not found.")
    
    raw_features = detail.get("raw_features", {})
    if not raw_features:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No feature matrix found for this transaction.")

    try:
        res = explainer.explain_transaction(raw_features, model_id=detail.get("model_id"))
        res["transaction_id"] = transaction_id
        return res
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))

@analytics_router.get(
    "/explain/global",
    response_model=GlobalImportanceResponse,
    summary="Global Feature Importance Summary"
)
def get_global_importance_endpoint(
    model_id: Optional[str] = Query(None, description="Model ID")
):
    return explainer.get_global_importance(model_id=model_id)

# ============================================================================
# 6. Graph Analytics Endpoints
# ============================================================================

@analytics_router.post(
    "/graph/build",
    response_model=GraphSummaryResponse,
    summary="Build Scoped Account-Merchant Bipartite Graph",
    dependencies=[Depends(require_role("analyst"))]
)
def build_graph_endpoint(
    dataset_id: Optional[str] = Query(None, description="Dataset ID (legacy/query param)"),
    scope_type: Optional[str] = Query(None, description="Scope: dataset, job, stream, case"),
    scope_id: Optional[str] = Query(None, description="Target scope identifier"),
    payload: Optional[GraphBuildRequest] = Body(None),
    db: Session = Depends(get_db)
):
    try:
        resolved_scope_type = (payload.scope_type if payload else None) or scope_type or "dataset"
        resolved_job_id = payload.job_id if payload else None
        resolved_scope_id = (
            (payload.scope_id if payload else None)
            or scope_id
            or (payload.dataset_id if payload else None)
            or (payload.job_id if payload else None)
            or (payload.case_id if payload else None)
            or dataset_id
        )
        if resolved_scope_type == "stream" and not resolved_scope_id:
            resolved_scope_id = "all"
        if not resolved_scope_id:
            raise ValueError("Must specify dataset_id or scope_id to build graph.")

        graph_engine.build_graph(
            scope_type=resolved_scope_type,
            scope_id=resolved_scope_id,
            db=db,
            job_id=resolved_job_id,
            persist_record=True,
        )
        return graph_engine.get_summary()
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

@analytics_router.get(
    "/graph/builds",
    summary="List Persisted Graph Build Lineage Records"
)
def list_graph_builds_endpoint(
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    return graph_engine.list_builds(db, limit=limit)

@analytics_router.get(
    "/graph/summary",
    response_model=GraphSummaryResponse,
    summary="Get Active Graph Structural Metrics"
)
def get_graph_summary_endpoint(db: Session = Depends(get_db)):
    graph_engine.ensure_graph_loaded(db)
    return graph_engine.get_summary()

@analytics_router.get(
    "/graph/search",
    summary="Search Accounts and Merchants in Active Graph"
)
def search_graph_nodes_endpoint(
    q: str = Query("", description="Search substring for account/merchant ID or label"),
    node_type: Optional[str] = Query(None, description="Filter: 'account' or 'merchant'"),
    min_risk_score: Optional[float] = Query(None, ge=0.0, le=1.0),
    limit: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db)
):
    if node_type and node_type.strip().lower() not in ("account", "merchant"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid node_type. Must be 'account' or 'merchant'.")
    graph_engine.ensure_graph_loaded(db)
    return {"items": graph_engine.search_nodes(q, node_type=node_type, min_risk_score=min_risk_score, limit=limit)}

@analytics_router.get(
    "/graph/subgraph",
    summary="Retrieve Filtered & Bounded Subgraph for Interactive Canvas"
)
def get_graph_subgraph_endpoint(
    node_type: Optional[str] = None,
    min_score: Optional[float] = Query(None, ge=0.0, le=1.0),
    min_amount: Optional[float] = Query(None, ge=0.0),
    decision: Optional[str] = None,
    community_id: Optional[int] = None,
    component_id: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    only_high_risk: bool = False,
    max_nodes: int = Query(180, ge=10, le=500),
    db: Session = Depends(get_db)
):
    if node_type and node_type.strip().lower() not in ("account", "merchant"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid node_type. Must be 'account' or 'merchant'.")
    if decision and decision.strip().upper() not in ("REAL", "UNCERTAIN", "FRAUD", "UNSCORED"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid decision filter.")
    graph_engine.ensure_graph_loaded(db)
    return graph_engine.get_subgraph(
        node_type=node_type,
        min_score=min_score,
        min_amount=min_amount,
        decision=decision,
        community_id=community_id,
        component_id=component_id,
        start_date=start_date,
        end_date=end_date,
        only_high_risk=only_high_risk,
        max_nodes=max_nodes,
    )

@analytics_router.get(
    "/graph/nodes/{node_id}/neighborhood",
    response_model=GraphNeighborhoodResponse,
    summary="Extract Ego-Network Subgraph for Account or Merchant"
)
def get_node_neighborhood_endpoint(
    node_id: str,
    hop_depth: int = Query(1, ge=1, le=3),
    min_score: Optional[float] = Query(None, ge=0.0, le=1.0),
    decision: Optional[str] = None,
    max_nodes: int = Query(250, ge=10, le=500),
    db: Session = Depends(get_db)
):
    if decision and decision.strip().upper() not in ("REAL", "UNCERTAIN", "FRAUD", "UNSCORED"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid decision filter.")
    graph_engine.ensure_graph_loaded(db)
    return graph_engine.get_node_neighborhood(
        node_id,
        hop_depth=hop_depth,
        min_score=min_score,
        decision=decision,
        max_nodes=max_nodes,
        db=db,
    )

@analytics_router.get(
    "/graph/path",
    summary="Find Shortest Transaction Path Between Two Entities"
)
def find_graph_path_endpoint(
    source_id: str = Query(...),
    target_id: str = Query(...),
    db: Session = Depends(get_db)
):
    graph_engine.ensure_graph_loaded(db)
    return graph_engine.find_shortest_path(source_id, target_id)

@analytics_router.get(
    "/graph/components",
    summary="List Connected Components in Active Graph"
)
def get_graph_components_endpoint(
    limit: int = Query(30, ge=1, le=100),
    db: Session = Depends(get_db)
):
    graph_engine.ensure_graph_loaded(db)
    return {"items": graph_engine.get_components(limit=limit)}

@analytics_router.get(
    "/graph/communities",
    summary="List Detected Graph Communities"
)
def get_graph_communities_endpoint(
    limit: int = Query(30, ge=1, le=100),
    db: Session = Depends(get_db)
):
    graph_engine.ensure_graph_loaded(db)
    return {"items": graph_engine.get_communities(limit=limit)}

@analytics_router.get(
    "/graph/suspicious-clusters",
    response_model=SuspiciousClustersResponse,
    summary="Detect Candidate Fraud Rings & Suspicious Network Components"
)
def get_suspicious_clusters_endpoint(
    min_cluster_size: int = Query(3, ge=2),
    min_fraud_ratio: float = Query(0.2, ge=0.0, le=1.0),
    db: Session = Depends(get_db)
):
    graph_engine.ensure_graph_loaded(db)
    return graph_engine.find_suspicious_clusters(
        min_cluster_size=min_cluster_size,
        min_fraud_ratio=min_fraud_ratio,
        db=db,
    )

@analytics_router.get(
    "/graph/export",
    summary="Export Active Graph (JSON, Sanitized CSV, or GraphML)"
)
def export_graph_endpoint(
    format: str = Query("json", pattern="^(json|csv|graphml)$"),
    db: Session = Depends(get_db)
):
    graph_engine.ensure_graph_loaded(db)
    try:
        content, media_type, filename = graph_engine.export_graph(fmt=format)
        return Response(
            content=content,
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))

# ============================================================================
# 7. Report Generation & Exports Endpoints
# ============================================================================

@analytics_router.post(
    "/reports/generate",
    response_model=GeneratedReportSummary,
    status_code=status.HTTP_201_CREATED,
    summary="Generate Archival HTML Compliance and Evaluation Report",
    dependencies=[Depends(require_role("analyst"))]
)
def generate_report_endpoint(
    payload: GenerateReportRequest,
    db: Session = Depends(get_db)
):
    try:
        rep = reporter.generate_report(
            dataset_id=payload.dataset_id,
            job_id=payload.job_id,
            eval_id=payload.eval_id,
            report_title=payload.report_title or "Fraud Intelligence Investigation & Evaluation Audit Report",
            db=db
        )
        return {
            "report_id": rep.report_id,
            "dataset_id": rep.dataset_id,
            "job_id": rep.job_id,
            "eval_id": rep.eval_id,
            "report_title": rep.report_title,
            "html_url": f"/reports/{rep.report_id}/download/html",
            "csv_export_url": f"/reports/{rep.report_id}/download/csv" if rep.csv_export_path else None,
            "summary": rep.to_dict()["summary"],
            "created_at": rep.created_at.isoformat() if rep.created_at else None
        }
    except Exception as exc:
        audit_logger.error(f"Failed to generate report: {exc}", exc_info=True)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

@analytics_router.get(
    "/reports",
    summary="List Generated Reports"
)
def list_reports_endpoint(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db)
):
    reports = reporter.list_reports(db, limit=limit, offset=offset)
    return [r.to_dict() for r in reports]

@analytics_router.get(
    "/reports/{report_id}",
    summary="Get Report Metadata"
)
def get_report_endpoint(
    report_id: str,
    db: Session = Depends(get_db)
):
    rep = reporter.get_report(report_id, db)
    if not rep:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Report '{report_id}' not found.")
    return rep.to_dict()

@analytics_router.get(
    "/reports/{report_id}/download/html",
    summary="Download HTML Report"
)
def download_report_html_endpoint(
    report_id: str,
    db: Session = Depends(get_db)
):
    rep = reporter.get_report(report_id, db)
    if not rep or not os.path.exists(rep.html_path):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report HTML file not found.")

    return FileResponse(
        path=rep.html_path,
        filename=f"{report_id}.html",
        media_type="text/html"
    )

@analytics_router.get(
    "/reports/{report_id}/download/csv",
    summary="Download Sanitized Scored CSV Linked to Report"
)
def download_report_csv_endpoint(
    report_id: str,
    db: Session = Depends(get_db)
):
    rep = reporter.get_report(report_id, db)
    if not rep or not rep.csv_export_path or not os.path.exists(rep.csv_export_path):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Linked Scored CSV not found.")

    filename = os.path.basename(rep.csv_export_path)
    return FileResponse(
        path=rep.csv_export_path,
        filename=filename,
        media_type="text/csv"
    )
