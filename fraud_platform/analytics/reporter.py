"""
Report Generation and Export Engine
Produces reproducible HTML analytical reports with embedded responsive styling,
print formatting, strict XSS escaping, and formula-injection-safe CSV exports.
"""
import os
import html
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session

from ..config import settings
from ..db.models import DatasetRecord, BatchScoringJob, BatchScoringResult, EvaluationRun, GeneratedReport, utc_now
from ..audit.logger import audit_logger

settings.reports_dir.mkdir(parents=True, exist_ok=True)

class ReportGenerator:
    """Generates comprehensive investigative and evaluation audit reports."""

    def __init__(self):
        self.reports_dir = settings.reports_dir
        self.reports_dir.mkdir(parents=True, exist_ok=True)

    def generate_report(
        self,
        dataset_id: str,
        job_id: Optional[str] = None,
        eval_id: Optional[str] = None,
        report_title: str = "Fraud Intelligence Investigation & Evaluation Audit Report",
        db: Optional[Session] = None
    ) -> GeneratedReport:
        """
        Synthesizes dataset metadata, batch predictions, evaluation metrics,
        and high-risk explanations into an archival HTML report.
        """
        if db is None:
            raise ValueError("Database session required for report generation.")

        dataset = db.query(DatasetRecord).filter(DatasetRecord.dataset_id == dataset_id).first()
        if not dataset:
            raise ValueError(f"Dataset '{dataset_id}' not found.")

        # Batch scoring job
        q_job = db.query(BatchScoringJob).filter(BatchScoringJob.dataset_id == dataset_id)
        if job_id:
            q_job = q_job.filter(BatchScoringJob.job_id == job_id)
        job = q_job.order_by(BatchScoringJob.created_at.desc()).first()

        # Batch scoring results
        q_results = db.query(BatchScoringResult).filter(BatchScoringResult.dataset_id == dataset_id)
        if job:
            q_results = q_results.filter(BatchScoringResult.job_id == job.job_id)
        results = q_results.all()

        # Offline evaluation run
        q_eval = db.query(EvaluationRun).filter(EvaluationRun.dataset_id == dataset_id)
        if eval_id:
            q_eval = q_eval.filter(EvaluationRun.eval_id == eval_id)
        eval_run = q_eval.order_by(EvaluationRun.created_at.desc()).first()

        report_id = f"rep_{uuid.uuid4().hex[:12]}"
        now_dt = datetime.now(timezone.utc)
        timestamp_str = now_dt.strftime("%Y-%m-%d %H:%M:%S UTC")

        # Compile summaries
        total_scored = len(results)
        decision_counts = {"REAL": 0, "UNCERTAIN": 0, "FRAUD": 0}
        tier_counts = {"very_low": 0, "low": 0, "medium": 0, "high": 0, "very_high": 0}
        total_amount = 0.0

        for r in results:
            decision_counts[r.decision] = decision_counts.get(r.decision, 0) + 1
            tier_counts[r.risk_tier] = tier_counts.get(r.risk_tier, 0) + 1
            total_amount += r.amount

        # Top high-risk transactions
        high_risk_sample = sorted(
            [r for r in results if r.score >= settings.fraud_threshold],
            key=lambda x: x.score,
            reverse=True
        )[:10]

        # Generate HTML content with strict escaping
        html_content = self._render_html_report(
            report_id=report_id,
            timestamp_str=timestamp_str,
            report_title=report_title,
            dataset=dataset,
            job=job,
            eval_run=eval_run,
            total_scored=total_scored,
            total_amount=total_amount,
            decision_counts=decision_counts,
            tier_counts=tier_counts,
            high_risk_sample=high_risk_sample
        )

        html_filename = f"{report_id}.html"
        html_path = self.reports_dir / html_filename
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(html_content)

        summary_payload = {
            "total_scored": total_scored,
            "total_amount": round(total_amount, 2),
            "decisions": decision_counts,
            "risk_tiers": tier_counts,
            "has_evaluation": eval_run is not None,
            "scored_csv_export": job.scored_file_path if job else None
        }

        report_record = GeneratedReport(
            report_id=report_id,
            dataset_id=dataset_id,
            job_id=job.job_id if job else None,
            eval_id=eval_run.eval_id if eval_run else None,
            report_title=report_title,
            html_path=str(html_path),
            csv_export_path=job.scored_file_path if job else None,
            summary_json=json.dumps(summary_payload)
        )
        db.add(report_record)
        db.commit()
        db.refresh(report_record)

        audit_logger.info(f"Generated compliance report: id={report_id} dataset={dataset_id}")
        return report_record

    def _render_html_report(
        self,
        report_id: str,
        timestamp_str: str,
        report_title: str,
        dataset: DatasetRecord,
        job: Optional[BatchScoringJob],
        eval_run: Optional[EvaluationRun],
        total_scored: int,
        total_amount: float,
        decision_counts: Dict[str, int],
        tier_counts: Dict[str, int],
        high_risk_sample: List[BatchScoringResult]
    ) -> str:
        """Renders self-contained, XSS-safe, print-ready HTML report."""
        # Helper to escape untrusted strings
        esc = html.escape

        eval_section_html = ""
        if eval_run:
            m = eval_run.to_dict()["metrics"]
            cm = eval_run.to_dict()["confusion_matrix"]
            cal = eval_run.to_dict()["calibration"]
            
            cal_rows = ""
            for b in cal:
                cal_rows += f"""
                <tr>
                    <td>[{b.get('bin_low')}, {b.get('bin_high')})</td>
                    <td>{b.get('sample_count', 0)}</td>
                    <td>{b.get('mean_predicted_probability', 0.0):.4f}</td>
                    <td>{b.get('empirical_positive_rate', 0.0):.4f}</td>
                </tr>
                """

            eval_section_html = f"""
            <section class="card">
                <h2>4. Offline Model Evaluation & Calibration</h2>
                <div class="meta-grid">
                    <div><strong>Evaluation ID:</strong> {esc(eval_run.eval_id)}</div>
                    <div><strong>Decision Threshold:</strong> {eval_run.threshold}</div>
                    <div><strong>Provenance:</strong> <span class="badge warning">{esc(eval_run.dataset_provenance)}</span></div>
                </div>

                <h3>Classification Performance Metrics</h3>
                <table class="data-table">
                    <thead>
                        <tr><th>Metric</th><th>Score</th><th>Metric</th><th>Score</th></tr>
                    </thead>
                    <tbody>
                        <tr>
                            <td><strong>Accuracy</strong></td><td>{m.get('accuracy', 'N/A')}</td>
                            <td><strong>Balanced Accuracy</strong></td><td>{m.get('balanced_accuracy', 'N/A')}</td>
                        </tr>
                        <tr>
                            <td><strong>Precision</strong></td><td>{m.get('precision', 'N/A')}</td>
                            <td><strong>Recall / Sensitivity</strong></td><td>{m.get('recall', 'N/A')}</td>
                        </tr>
                        <tr>
                            <td><strong>F1 Score</strong></td><td><strong>{m.get('f1_score', 'N/A')}</strong></td>
                            <td><strong>Specificity</strong></td><td>{m.get('specificity', 'N/A')}</td>
                        </tr>
                        <tr>
                            <td><strong>ROC-AUC</strong></td><td>{m.get('roc_auc', 'N/A')}</td>
                            <td><strong>PR-AUC / Avg Precision</strong></td><td>{m.get('pr_auc', 'N/A')}</td>
                        </tr>
                        <tr>
                            <td><strong>False Positive Rate</strong></td><td>{m.get('false_positive_rate', 'N/A')}</td>
                            <td><strong>Matthews Corr (MCC)</strong></td><td>{m.get('matthews_corrcoef', 'N/A')}</td>
                        </tr>
                    </tbody>
                </table>

                <h3>Confusion Matrix</h3>
                <div class="cm-grid">
                    <div class="cm-box green"><strong>True Negatives (TN)</strong><br>{cm.get('true_negatives', 0)}</div>
                    <div class="cm-box orange"><strong>False Positives (FP)</strong><br>{cm.get('false_positives', 0)}</div>
                    <div class="cm-box orange"><strong>False Negatives (FN)</strong><br>{cm.get('false_negatives', 0)}</div>
                    <div class="cm-box red"><strong>True Positives (TP)</strong><br>{cm.get('true_positives', 0)}</div>
                </div>

                <h3>Reliability & Calibration Deciles</h3>
                <table class="data-table">
                    <thead>
                        <tr><th>Probability Bin</th><th>Count</th><th>Mean Predicted Prob</th><th>Empirical Fraud Rate</th></tr>
                    </thead>
                    <tbody>
                        {cal_rows}
                    </tbody>
                </table>
            </section>
            """

        high_risk_rows = ""
        for hr in high_risk_sample:
            high_risk_rows += f"""
            <tr>
                <td><code>{esc(str(hr.source_txn_id))}</code></td>
                <td>{esc(str(hr.account_id or 'N/A'))}</td>
                <td>{esc(str(hr.merchant_id or 'N/A'))}</td>
                <td>${hr.amount:,.2f}</td>
                <td><strong>{hr.score:.4f}</strong></td>
                <td><span class="badge danger">{esc(hr.risk_tier)}</span></td>
                <td>{esc(hr.country)} / {esc(hr.category)}</td>
            </tr>
            """

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{esc(report_title)} - {esc(report_id)}</title>
    <style>
        :root {{
            --bg: #0f172a;
            --surface: #1e293b;
            --border: #334155;
            --text: #f8fafc;
            --text-dim: #94a3b8;
            --primary: #38bdf8;
            --danger: #ef4444;
            --warning: #f59e0b;
            --success: #10b981;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            background-color: var(--bg);
            color: var(--text);
            margin: 0;
            padding: 30px;
            line-height: 1.5;
        }}
        .container {{
            max-width: 1100px;
            margin: 0 auto;
        }}
        header {{
            border-bottom: 2px solid var(--border);
            padding-bottom: 20px;
            margin-bottom: 30px;
        }}
        h1 {{
            margin: 0 0 10px 0;
            color: var(--primary);
            font-size: 26px;
        }}
        h2 {{
            color: #e2e8f0;
            font-size: 20px;
            border-bottom: 1px solid var(--border);
            padding-bottom: 8px;
            margin-top: 0;
        }}
        h3 {{
            font-size: 16px;
            color: #cbd5e1;
            margin-top: 20px;
        }}
        .card {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 8px;
            padding: 24px;
            margin-bottom: 24px;
        }}
        .meta-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
            gap: 16px;
            margin-bottom: 16px;
            font-size: 14px;
        }}
        .stat-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 16px;
        }}
        .stat-box {{
            background: #0f172a;
            border: 1px solid var(--border);
            border-radius: 6px;
            padding: 16px;
            text-align: center;
        }}
        .stat-value {{
            font-size: 24px;
            font-weight: 700;
            margin-top: 8px;
        }}
        .stat-value.danger {{ color: var(--danger); }}
        .stat-value.warning {{ color: var(--warning); }}
        .stat-value.success {{ color: var(--success); }}
        .stat-value.primary {{ color: var(--primary); }}
        .data-table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 14px;
            margin-top: 12px;
        }}
        .data-table th, .data-table td {{
            padding: 10px 14px;
            border: 1px solid var(--border);
            text-align: left;
        }}
        .data-table th {{
            background: #0f172a;
            color: var(--text-dim);
        }}
        .badge {{
            display: inline-block;
            padding: 3px 8px;
            border-radius: 4px;
            font-size: 12px;
            font-weight: 600;
        }}
        .badge.danger {{ background: rgba(239, 68, 68, 0.2); color: #fca5a5; border: 1px solid #ef4444; }}
        .badge.warning {{ background: rgba(245, 158, 11, 0.2); color: #fde68a; border: 1px solid #f59e0b; }}
        .badge.success {{ background: rgba(16, 185, 129, 0.2); color: #6ee7b7; border: 1px solid #10b981; }}
        .cm-grid {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 12px;
            max-width: 400px;
            margin: 16px 0;
        }}
        .cm-box {{
            padding: 16px;
            border-radius: 6px;
            text-align: center;
            border: 1px solid var(--border);
            font-size: 14px;
        }}
        .cm-box.green {{ background: rgba(16, 185, 129, 0.1); color: #34d399; }}
        .cm-box.orange {{ background: rgba(245, 158, 11, 0.1); color: #fbbf24; }}
        .cm-box.red {{ background: rgba(239, 68, 68, 0.1); color: #f87171; }}
        .caveat-box {{
            background: rgba(245, 158, 11, 0.08);
            border-left: 4px solid var(--warning);
            padding: 16px;
            font-size: 13px;
            color: #fde68a;
            margin-top: 24px;
            border-radius: 0 4px 4px 0;
        }}
        @media print {{
            body {{ background: #fff; color: #000; padding: 10px; }}
            .card {{ border: 1px solid #ccc; background: #fff; color: #000; page-break-inside: avoid; }}
            .stat-box {{ border: 1px solid #ccc; background: #fafafa; color: #000; }}
            .data-table th {{ background: #f0f0f0; color: #000; }}
            .data-table th, .data-table td {{ border: 1px solid #ccc; color: #000; }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>{esc(report_title)}</h1>
            <div class="meta-grid">
                <div><strong>Report ID:</strong> <code>{esc(report_id)}</code></div>
                <div><strong>Generated At:</strong> {timestamp_str}</div>
                <div><strong>System:</strong> Fraud Intelligence Platform v1.0 (Phase 3)</div>
            </div>
        </header>

        <!-- 1. Dataset Provenance -->
        <section class="card">
            <h2>1. Dataset Ingestion & Integrity Provenance</h2>
            <div class="meta-grid">
                <div><strong>Dataset ID:</strong> {esc(dataset.dataset_id)}</div>
                <div><strong>Source Filename:</strong> {esc(dataset.filename)}</div>
                <div><strong>File Size:</strong> {dataset.file_size_bytes:,} bytes</div>
                <div><strong>Total Ingested Rows:</strong> {dataset.row_count:,}</div>
                <div><strong>Total Columns:</strong> {dataset.column_count}</div>
                <div><strong>SHA-256 Checksum:</strong> <br><code>{esc(dataset.sha256_checksum)}</code></div>
            </div>
        </section>

        <!-- 2. Model & Decision Configuration -->
        <section class="card">
            <h2>2. Model Architecture & Decision Parameters</h2>
            <div class="meta-grid">
                <div><strong>Active Model:</strong> <code>{esc(job.model_id if job else 'calibrated_model')}</code></div>
                <div><strong>Score Semantics:</strong> Calibrated Posterior Fraud Probability [0.0, 1.0]</div>
                <div><strong>Input Feature Schema:</strong> 22 Verified Features (Locked Schema)</div>
                <div><strong>Decision Rule:</strong> Score &ge; 0.60 &rarr; FRAUD | Score &le; 0.40 &rarr; REAL | (0.40, 0.60) &rarr; UNCERTAIN</div>
            </div>
        </section>

        <!-- 3. Operational Scoring Breakdown -->
        <section class="card">
            <h2>3. Batch Scoring Operational Summary</h2>
            <div class="stat-grid">
                <div class="stat-box">
                    <div>Total Transactions Scored</div>
                    <div class="stat-value primary">{total_scored:,}</div>
                </div>
                <div class="stat-box">
                    <div>Classified REAL</div>
                    <div class="stat-value success">{decision_counts.get('REAL', 0):,}</div>
                </div>
                <div class="stat-box">
                    <div>Classified UNCERTAIN</div>
                    <div class="stat-value warning">{decision_counts.get('UNCERTAIN', 0):,}</div>
                </div>
                <div class="stat-box">
                    <div>Classified FRAUD</div>
                    <div class="stat-value danger">{decision_counts.get('FRAUD', 0):,}</div>
                </div>
                <div class="stat-box">
                    <div>Total Transaction Volume</div>
                    <div class="stat-value primary">${total_amount:,.2f}</div>
                </div>
            </div>
        </section>

        <!-- 4. Offline Model Evaluation (If available) -->
        {eval_section_html}

        <!-- 5. Top High-Risk Transactions -->
        <section class="card">
            <h2>5. High-Risk Transaction Forensic Drilldown (Sample)</h2>
            <table class="data-table">
                <thead>
                    <tr>
                        <th>Transaction ID</th>
                        <th>Account ID</th>
                        <th>Merchant ID</th>
                        <th>Amount</th>
                        <th>Score</th>
                        <th>Risk Tier</th>
                        <th>Country / Category</th>
                    </tr>
                </thead>
                <tbody>
                    {high_risk_rows if high_risk_rows else '<tr><td colspan="7">No high-risk transactions detected.</td></tr>'}
                </tbody>
            </table>
        </section>

        <!-- 6. Regulatory & Synthetic Disclosures -->
        <div class="caveat-box">
            <strong>REGULATORY AND METHODOLOGICAL AUDIT DISCLOSURES:</strong>
            <ul>
                <li><strong>Synthetic Data Disclosure:</strong> Test datasets containing synthetic transactions illustrate algorithmic scoring and do not reflect audited financial institution loss metrics.</li>
                <li><strong>Non-Causal Feature Attributions:</strong> Feature contributions computed via TreeSHAP explain statistical model mechanics and do NOT constitute causal proof of fraudulent intent.</li>
                <li><strong>Graph Topology Signals:</strong> Account-merchant bipartite graph structures are exploratory topological associations and do not represent verified criminal syndicates without corroborated human investigator confirmation.</li>
                <li><strong>Reproducibility:</strong> All metrics, threshold sweeps, and predictions are cryptographically linked to dataset SHA-256 checksum <code>{esc(dataset.sha256_checksum[:16])}...</code>.</li>
            </ul>
        </div>
    </div>
</body>
</html>"""

    def generate_case_report(
        self,
        case_detail: Dict[str, Any],
        report_title: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> GeneratedReport:
        """Generates an archival, XSS-safe HTML dossier for an investigation case."""
        if db is None:
            raise ValueError("Database session required for case report generation.")

        esc = html.escape
        case_id = case_detail["case_id"]
        case_ref = case_detail.get("case_reference", case_id)
        title = report_title or f"Case Investigation Dossier — {case_ref}"
        report_id = f"rep_{uuid.uuid4().hex[:12]}"
        timestamp_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

        alerts_rows = ""
        for al in case_detail.get("alerts", []):
            alerts_rows += (
                f"<tr><td><code>{esc(str(al.get('alert_id', '')))}</code></td>"
                f"<td>{esc(str(al.get('severity', '')))}</td>"
                f"<td>{float(al.get('score', 0.0)):.4f}</td>"
                f"<td>{esc(str(al.get('decision', '')))}</td>"
                f"<td>{esc(str(al.get('status', '')))}</td></tr>"
            )

        txns_rows = ""
        for tx in case_detail.get("transactions", []):
            txns_rows += (
                f"<tr><td><code>{esc(str(tx.get('source_txn_id') or tx.get('transaction_id', '')))}</code></td>"
                f"<td>{esc(str(tx.get('account_id') or 'N/A'))}</td>"
                f"<td>{esc(str(tx.get('merchant_id') or 'N/A'))}</td>"
                f"<td>${float(tx.get('amount') or 0.0):,.2f}</td>"
                f"<td>{float(tx.get('score') or 0.0):.4f}</td>"
                f"<td>{esc(str(tx.get('decision') or 'N/A'))}</td></tr>"
            )

        history_rows = ""
        for h in case_detail.get("history", []):
            history_rows += (
                f"<tr><td>{esc(str(h.get('timestamp', '')))}</td>"
                f"<td>{esc(str(h.get('event_type', 'STATUS_CHANGE')))}</td>"
                f"<td>{esc(str(h.get('old_status', '')))} &rarr; {esc(str(h.get('new_status', '')))}</td>"
                f"<td>{esc(str(h.get('actor', '')))}</td>"
                f"<td>{esc(str(h.get('notes') or ''))}</td></tr>"
            )

        notes_rows = ""
        for n in case_detail.get("notes_list", []):
            notes_rows += (
                f"<li><strong>{esc(str(n.get('author', 'analyst')))}</strong> "
                f"({esc(str(n.get('created_at', '')))}): {esc(str(n.get('content', '')))}</li>"
            )

        accounts_list = ", ".join(esc(str(a.get("entity_id", ""))) for a in case_detail.get("accounts", [])) or "None"
        merchants_list = ", ".join(esc(str(m.get("entity_id", ""))) for m in case_detail.get("merchants", [])) or "None"
        clusters_list = ", ".join(esc(str(c.get("entity_id", ""))) for c in case_detail.get("graph_clusters", [])) or "None"

        html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>{esc(title)} - {esc(report_id)}</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #0f172a; color: #f8fafc; padding: 30px; line-height: 1.5; }}
        .container {{ max-width: 1100px; margin: 0 auto; }}
        .card {{ background: #1e293b; border: 1px solid #334155; border-radius: 8px; padding: 20px; margin-bottom: 20px; }}
        h1 {{ color: #38bdf8; margin-top: 0; }}
        h2 {{ color: #e2e8f0; border-bottom: 1px solid #334155; padding-bottom: 6px; font-size: 18px; }}
        .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; font-size: 14px; }}
        table {{ width: 100%; border-collapse: collapse; font-size: 13px; margin-top: 10px; }}
        th, td {{ padding: 8px 10px; border: 1px solid #334155; text-align: left; }}
        th {{ background: #0f172a; color: #94a3b8; }}
        @media print {{ body {{ background: #fff; color: #000; }} .card {{ background: #fff; border-color: #ccc; }} th {{ background: #f0f0f0; color: #000; }} th, td {{ border-color: #ccc; }} }}
    </style>
</head>
<body>
<div class="container">
    <div class="card">
        <h1>{esc(title)}</h1>
        <div class="grid">
            <div><strong>Report ID:</strong> <code>{esc(report_id)}</code></div>
            <div><strong>Case Reference:</strong> <code>{esc(str(case_ref))}</code></div>
            <div><strong>Case ID:</strong> <code>{esc(case_id)}</code></div>
            <div><strong>Status:</strong> {esc(str(case_detail.get('status', '')))}</div>
            <div><strong>Priority:</strong> {esc(str(case_detail.get('priority', 'MEDIUM')))}</div>
            <div><strong>Assignee:</strong> {esc(str(case_detail.get('assignee') or 'Unassigned'))}</div>
            <div><strong>Origin:</strong> {esc(str(case_detail.get('origin_type', 'ALERT')))} ({esc(str(case_detail.get('origin_ref') or ''))})</div>
            <div><strong>Disposition:</strong> {esc(str(case_detail.get('disposition') or 'Open / Pending'))}</div>
            <div><strong>Generated At:</strong> {timestamp_str}</div>
        </div>
        <p style="margin-top:12px;"><strong>Summary:</strong> {esc(str(case_detail.get('summary') or case_detail.get('notes') or 'N/A'))}</p>
    </div>

    <div class="card">
        <h2>Linked Entities</h2>
        <p><strong>Accounts:</strong> {accounts_list}</p>
        <p><strong>Merchants:</strong> {merchants_list}</p>
        <p><strong>Graph Clusters:</strong> {clusters_list}</p>
    </div>

    <div class="card">
        <h2>Linked Alerts ({len(case_detail.get('alerts', []))})</h2>
        <table>
            <thead><tr><th>Alert ID</th><th>Severity</th><th>Score</th><th>Decision</th><th>Status</th></tr></thead>
            <tbody>{alerts_rows or '<tr><td colspan="5">No alerts linked.</td></tr>'}</tbody>
        </table>
    </div>

    <div class="card">
        <h2>Linked Transactions ({len(case_detail.get('transactions', []))})</h2>
        <table>
            <thead><tr><th>Transaction ID</th><th>Account</th><th>Merchant</th><th>Amount</th><th>Score</th><th>Decision</th></tr></thead>
            <tbody>{txns_rows or '<tr><td colspan="6">No transactions linked.</td></tr>'}</tbody>
        </table>
    </div>

    <div class="card">
        <h2>Investigator Notes</h2>
        <ul>{notes_rows or '<li>No investigator notes recorded.</li>'}</ul>
    </div>

    <div class="card">
        <h2>Immutable Case Audit Timeline</h2>
        <table>
            <thead><tr><th>Timestamp</th><th>Action</th><th>Transition</th><th>Actor</th><th>Notes</th></tr></thead>
            <tbody>{history_rows or '<tr><td colspan="5">No history entries.</td></tr>'}</tbody>
        </table>
    </div>
</div>
</body>
</html>"""

        html_path = self.reports_dir / f"{report_id}.html"
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(html_content)

        summary_payload = {
            "case_id": case_id,
            "case_reference": case_ref,
            "status": case_detail.get("status"),
            "alerts_count": len(case_detail.get("alerts", [])),
            "transactions_count": len(case_detail.get("transactions", [])),
            "accounts_count": len(case_detail.get("accounts", [])),
            "merchants_count": len(case_detail.get("merchants", [])),
        }

        report_record = GeneratedReport(
            report_id=report_id,
            dataset_id=f"case:{case_id}",
            case_id=case_id,
            report_type="case",
            report_title=title,
            html_path=str(html_path),
            csv_export_path=None,
            summary_json=json.dumps(summary_payload),
        )
        db.add(report_record)
        db.commit()
        db.refresh(report_record)
        return report_record

    def get_report(self, report_id: str, db: Session) -> Optional[GeneratedReport]:
        return db.query(GeneratedReport).filter(GeneratedReport.report_id == report_id).first()

    def list_reports(self, db: Session, limit: int = 50, offset: int = 0) -> List[GeneratedReport]:
        return db.query(GeneratedReport).order_by(GeneratedReport.created_at.desc()).offset(offset).limit(limit).all()
