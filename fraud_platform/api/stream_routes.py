"""
FastAPI Routes for Phase 2 Live Transaction Streaming and Monitoring
Includes lifecycle control, paginated event history, live metrics, alerts,
review state machine actions, and the /ws/stream WebSocket endpoint.
"""
from fastapi import APIRouter, HTTPException, Depends, Query, WebSocket, WebSocketDisconnect, status
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone

from ..db.session import get_db
from ..db.models import TransactionEvent, FraudAlert, ReviewCase, ReplaySession
from ..stream.replay_engine import replay_engine, ReplayEngine
from ..stream.websocket_hub import ws_hub
from ..stream.alert_manager import AlertManager, VALID_STATUSES
from .security import require_role, verify_websocket_principal
from ..schemas.stream import (
    StartReplayRequest,
    SpeedUpdateRequest,
    LimitUpdateRequest,
    ReplayStatusResponse,
    ReviewTransitionRequest,
    PaginatedEventsResponse,
    PaginatedAlertsResponse
)

stream_router = APIRouter(
    prefix="/stream",
    tags=["Streaming & Monitoring"],
    dependencies=[Depends(require_role("viewer"))],
)

# ============================================================================
# Replay Lifecycle Endpoints
# ============================================================================

@stream_router.get(
    "/status",
    response_model=ReplayStatusResponse,
    summary="Get current simulator lifecycle status"
)
def get_stream_status():
    """Returns simulator status, session identifier, progress, and connected client count."""
    return replay_engine.get_status()

@stream_router.post(
    "/start",
    response_model=ReplayStatusResponse,
    summary="Start a transaction replay session",
    dependencies=[Depends(require_role("analyst"))]
)
async def start_replay(payload: Optional[StartReplayRequest] = None):
    """Initiates a streaming replay session from the configured CSV."""
    req = payload or StartReplayRequest()
    try:
        return await replay_engine.start(
            dataset_path=req.dataset_path,
            rate=req.rate,
            max_events=req.max_events,
            model_name=req.model_name,
            continuous=req.continuous
        )
    except RuntimeError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

@stream_router.post(
    "/pause",
    response_model=ReplayStatusResponse,
    summary="Pause active replay session",
    dependencies=[Depends(require_role("analyst"))]
)
async def pause_replay():
    """Pauses the replay at the next safe event boundary."""
    try:
        return await replay_engine.pause()
    except RuntimeError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))

@stream_router.post(
    "/resume",
    response_model=ReplayStatusResponse,
    summary="Resume paused replay session",
    dependencies=[Depends(require_role("analyst"))]
)
async def resume_replay():
    """Resumes streaming from the paused position."""
    try:
        return await replay_engine.resume()
    except RuntimeError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))

@stream_router.post(
    "/stop",
    response_model=ReplayStatusResponse,
    summary="Stop replay session cleanly",
    dependencies=[Depends(require_role("analyst"))]
)
async def stop_replay():
    """Stops the replay session cleanly and finalizes session records in the database."""
    return await replay_engine.stop()

@stream_router.post(
    "/reset",
    response_model=ReplayStatusResponse,
    summary="Reset replay position",
    dependencies=[Depends(require_role("admin"))]
)
async def reset_replay():
    """
    Resets the internal streaming sequence to 0.
    Documented semantics: Historical records in the database are NEVER deleted.
    A new session ID is generated on subsequent start.
    """
    return await replay_engine.reset()

@stream_router.post(
    "/speed",
    response_model=ReplayStatusResponse,
    summary="Dynamically set replay speed",
    dependencies=[Depends(require_role("analyst"))]
)
async def update_speed(payload: SpeedUpdateRequest):
    """Adjusts the live transactions per second rate in real time."""
    try:
        return await replay_engine.set_speed(payload.rate)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))

@stream_router.post(
    "/limit",
    response_model=ReplayStatusResponse,
    summary="Dynamically set or remove event count limit"
)
async def update_limit(payload: LimitUpdateRequest):
    """Adjusts the maximum transaction cap or removes it (limit=None)."""
    try:
        return await replay_engine.set_limit(payload.limit)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))

@stream_router.post(
    "/step",
    summary="Step forward single transaction (Demo mode)"
)
async def step_replay():
    """Advances and processes exactly one transaction row."""
    event = await replay_engine.step()
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="End of dataset reached.")
    return event

# ============================================================================
# Metrics & Historical Query Endpoints
# ============================================================================

@stream_router.get(
    "/metrics",
    summary="Get live operational and simulation oracle metrics"
)
def get_stream_metrics():
    """Returns incremental real-time metrics, percentiles, and isolated oracle evaluation."""
    return replay_engine.metrics.get_summary()

@stream_router.get(
    "/events",
    response_model=PaginatedEventsResponse,
    summary="Query persisted transaction events"
)
def get_persisted_events(
    session_id: Optional[str] = Query(None, description="Filter by replay session"),
    decision: Optional[str] = Query(None, description="Filter by decision: REAL, UNCERTAIN, FRAUD"),
    risk_tier: Optional[str] = Query(None, description="Filter by risk tier"),
    min_score: Optional[float] = Query(None, ge=0.0, le=1.0, description="Minimum fraud score"),
    limit: int = Query(50, ge=1, le=500, description="Page size"),
    offset: int = Query(0, ge=0, description="Offset"),
    db: Session = Depends(get_db)
):
    """Returns paginated transaction events from persistent SQLite database."""
    query = db.query(TransactionEvent)
    if session_id:
        query = query.filter(TransactionEvent.session_id == session_id)
    if decision:
        query = query.filter(TransactionEvent.decision == decision.upper())
    if risk_tier:
        query = query.filter(TransactionEvent.risk_tier == risk_tier.lower())
    if min_score is not None:
        query = query.filter(TransactionEvent.score >= min_score)

    total = query.count()
    records = query.order_by(TransactionEvent.ingestion_timestamp.desc()).offset(offset).limit(limit).all()
    return PaginatedEventsResponse(
        total=total,
        limit=limit,
        offset=offset,
        events=[r.to_dict() for r in records]
    )

@stream_router.get(
    "/alerts",
    response_model=PaginatedAlertsResponse,
    summary="Query triggered fraud alerts"
)
def get_alerts(
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by alert status"),
    severity: Optional[str] = Query(None, description="Filter by severity: MEDIUM, HIGH, CRITICAL"),
    decision: Optional[str] = Query(None, description="Filter by decision"),
    min_score: Optional[float] = Query(None, ge=0.0, le=1.0),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db)
):
    """Returns paginated fraud alerts with linked transaction details."""
    query = db.query(FraudAlert)
    if status_filter:
        query = query.filter(FraudAlert.status == status_filter.upper())
    if severity:
        query = query.filter(FraudAlert.severity == severity.upper())
    if decision:
        query = query.filter(FraudAlert.decision == decision.upper())
    if min_score is not None:
        query = query.filter(FraudAlert.score >= min_score)

    total = query.count()
    alerts = query.order_by(FraudAlert.created_at.desc()).offset(offset).limit(limit).all()
    return PaginatedAlertsResponse(
        total=total,
        limit=limit,
        offset=offset,
        alerts=[a.to_dict() for a in alerts]
    )

@stream_router.post(
    "/alerts/{alert_id}/review",
    summary="Transition review case status",
    dependencies=[Depends(require_role("analyst"))]
)
def review_alert(
    alert_id: str,
    payload: ReviewTransitionRequest,
    db: Session = Depends(get_db)
):
    """
    Executes a formal state machine transition on a fraud alert/case.
    Allowed transitions:
      - PENDING_REVIEW -> INVESTIGATING, CONFIRMED_FRAUD, CLEARED
      - INVESTIGATING -> CONFIRMED_FRAUD, CLEARED, PENDING_REVIEW
      - CONFIRMED_FRAUD -> CLEARED (appeal)
      - CLEARED -> INVESTIGATING (reopened)
    """
    try:
        alert, case = replay_engine.alert_manager.transition_case_status(
            db=db,
            alert_id=alert_id,
            new_status=payload.status,
            actor=payload.actor,
            notes=payload.notes
        )
        return {
            "alert": alert.to_dict(),
            "case": case.to_dict(),
            "message": f"Successfully transitioned alert to '{payload.status}'"
        }
    except KeyError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

@stream_router.get(
    "/demo",
    response_class=HTMLResponse,
    summary="Interactive Developer Stream Testing Console"
)
def stream_demo_page():
    """Serves a lightweight real-time test console to test streaming, WebSocket feeds, and alert review."""
    html = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Fraud Intelligence Platform — Live Stream Console</title>
    <style>
        :root { --bg: #0f172a; --panel: #1e293b; --border: #334155; --text: #f8fafc; --accent: #38bdf8; --fraud: #ef4444; --warn: #f59e0b; --real: #10b981; }
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: var(--bg); color: var(--text); padding: 20px; }
        .header { display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid var(--border); padding-bottom: 12px; margin-bottom: 20px; }
        .badge { padding: 4px 10px; border-radius: 9999px; font-weight: bold; font-size: 12px; }
        .badge.online { background: rgba(16, 185, 129, 0.2); color: var(--real); border: 1px solid var(--real); }
        .badge.offline { background: rgba(239, 68, 68, 0.2); color: var(--fraud); border: 1px solid var(--fraud); }
        .controls { display: flex; gap: 10px; flex-wrap: wrap; background: var(--panel); padding: 15px; border-radius: 8px; border: 1px solid var(--border); margin-bottom: 20px; align-items: center; }
        button { background: #2563eb; color: #fff; border: none; padding: 8px 16px; border-radius: 6px; cursor: pointer; font-weight: 600; font-size: 13px; }
        button:hover { opacity: 0.9; }
        button.pause { background: #d97706; }
        button.stop { background: #dc2626; }
        button.step { background: #475569; }
        input, select { background: #0f172a; color: #fff; border: 1px solid var(--border); padding: 7px 10px; border-radius: 6px; }
        .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 15px; margin-bottom: 20px; }
        .card { background: var(--panel); border: 1px solid var(--border); border-radius: 8px; padding: 15px; }
        .card h4 { color: #94a3b8; font-size: 12px; margin-bottom: 6px; text-transform: uppercase; }
        .card .val { font-size: 24px; font-weight: 700; color: var(--accent); }
        .tables-grid { display: grid; grid-template-columns: 2fr 1.2fr; gap: 20px; }
        table { width: 100%; border-collapse: collapse; font-size: 13px; text-align: left; }
        th, td { padding: 8px 12px; border-bottom: 1px solid var(--border); }
        th { color: #94a3b8; font-weight: 600; }
        .tag { padding: 2px 6px; border-radius: 4px; font-size: 11px; font-weight: 700; }
        .tag.FRAUD { background: rgba(239, 68, 68, 0.2); color: var(--fraud); }
        .tag.UNCERTAIN { background: rgba(245, 158, 11, 0.2); color: var(--warn); }
        .tag.REAL { background: rgba(16, 185, 129, 0.2); color: var(--real); }
        .scrollbox { max-height: 480px; overflow-y: auto; background: var(--panel); border: 1px solid var(--border); border-radius: 8px; }
    </style>
</head>
<body>
    <div class="header">
        <div>
            <h2>🛡️ Fraud Intelligence — Real-Time Replay Console</h2>
            <p style="color: #94a3b8; font-size: 13px;">Phase 2 Persistent Transaction Streaming & Live Monitoring</p>
        </div>
        <div>
            <span id="wsStatus" class="badge offline">WS Disconnected</span>
            <span id="sessionStatus" class="badge" style="background: #334155; margin-left: 8px;">STOPPED</span>
        </div>
    </div>

    <div class="controls">
        <label>Rate (t/s):</label>
        <input type="number" id="rateInput" value="10" min="1" max="100" style="width: 70px;">
        <label>Limit:</label>
        <input type="number" id="limitInput" placeholder="All" style="width: 80px;">
        <label><input type="checkbox" id="continuousCheck"> Continuous Loop</label>
        <button onclick="startReplay()">▶ Start</button>
        <button class="pause" onclick="pauseReplay()">⏸ Pause</button>
        <button onclick="resumeReplay()">⏯ Resume</button>
        <button class="stop" onclick="stopReplay()">⏹ Stop</button>
        <button class="step" onclick="stepReplay()">⏭ Step</button>
        <button onclick="updateSpeed()">Update Speed</button>
        <button onclick="resetReplay()">Reset</button>
    </div>

    <div class="grid">
        <div class="card"><h4>Processed</h4><div class="val" id="statProcessed">0</div></div>
        <div class="card"><h4>Throughput (ops/s)</h4><div class="val" id="statRate">0.0</div></div>
        <div class="card"><h4>Total Amount ($)</h4><div class="val" id="statAmount">$0</div></div>
        <div class="card"><h4>Total Alerts</h4><div class="val" id="statAlerts" style="color: var(--fraud);">0</div></div>
        <div class="card"><h4>P95 Latency</h4><div class="val" id="statP95">0.0 ms</div></div>
    </div>

    <div class="tables-grid">
        <div>
            <h3 style="margin-bottom: 10px;">Live Transaction Stream</h3>
            <div class="scrollbox">
                <table>
                    <thead>
                        <tr>
                            <th>Seq</th><th>Txn ID</th><th>Amount</th><th>Country</th><th>Category</th><th>Score</th><th>Decision</th><th>Latency</th>
                        </tr>
                    </thead>
                    <tbody id="txnTableBody"></tbody>
                </table>
            </div>
        </div>
        <div>
            <h3 style="margin-bottom: 10px;">Triggered Fraud Alerts</h3>
            <div class="scrollbox">
                <table>
                    <thead>
                        <tr>
                            <th>Alert ID</th><th>Severity</th><th>Score</th><th>Status</th>
                        </tr>
                    </thead>
                    <tbody id="alertTableBody"></tbody>
                </table>
            </div>
        </div>
    </div>

    <script>
        const wsProto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const wsUrl = `${wsProto}//${window.location.host}/ws/stream`;
        let ws;

        function connectWS() {
            ws = new WebSocket(wsUrl);
            ws.onopen = () => {
                document.getElementById('wsStatus').className = 'badge online';
                document.getElementById('wsStatus').innerText = 'WS Connected';
            };
            ws.onclose = () => {
                document.getElementById('wsStatus').className = 'badge offline';
                document.getElementById('wsStatus').innerText = 'WS Disconnected';
                setTimeout(connectWS, 2000);
            };
            ws.onmessage = (e) => {
                const msg = JSON.parse(e.data);
                if (msg.type === 'INITIAL_SNAPSHOT') {
                    updateStatusBadge(msg.data.status);
                    updateMetricsCards(msg.data.metrics);
                } else if (msg.type === 'TRANSACTION_EVENT') {
                    prependTxnRow(msg.data);
                } else if (msg.type === 'FRAUD_ALERT') {
                    prependAlertRow(msg.data);
                } else if (msg.type === 'STATUS_CHANGE') {
                    updateStatusBadge(msg.data);
                } else if (msg.type === 'METRICS_UPDATE') {
                    updateMetricsCards(msg.data);
                }
            };
        }

        function updateStatusBadge(status) {
            const el = document.getElementById('sessionStatus');
            el.innerText = `${status.status} (${status.rate_events_per_sec || 0}/s)`;
            document.getElementById('statProcessed').innerText = status.processed_count || 0;
        }

        function updateMetricsCards(metrics) {
            if (!metrics || !metrics.operational_metrics) return;
            const op = metrics.operational_metrics;
            document.getElementById('statProcessed').innerText = op.total_processed;
            document.getElementById('statRate').innerText = op.events_per_second_rolling_60s || op.events_per_second_overall;
            document.getElementById('statAmount').innerText = '$' + op.total_amount.toLocaleString();
            document.getElementById('statAlerts').innerText = op.total_alerts;
            document.getElementById('statP95').innerText = `${op.latency_stats_ms.p95} ms`;
        }

        function prependTxnRow(t) {
            const tbody = document.getElementById('txnTableBody');
            const row = document.createElement('tr');
            row.innerHTML = `<td>${t.sequence}</td><td><code>${t.source_txn_id}</code></td><td>$${t.amount.toFixed(2)}</td><td>${t.country}</td><td>${t.category}</td><td><strong>${t.score.toFixed(4)}</strong></td><td><span class="tag ${t.decision}">${t.decision}</span></td><td>${t.latency_ms.toFixed(1)}ms</td>`;
            tbody.insertBefore(row, tbody.firstChild);
            if (tbody.children.length > 50) tbody.removeChild(tbody.lastChild);
        }

        function prependAlertRow(a) {
            const tbody = document.getElementById('alertTableBody');
            const row = document.createElement('tr');
            row.innerHTML = `<td><code>${a.alert_id}</code></td><td><span class="tag ${a.decision}">${a.severity}</span></td><td>${a.score.toFixed(4)}</td><td>${a.status}</td>`;
            tbody.insertBefore(row, tbody.firstChild);
            if (tbody.children.length > 50) tbody.removeChild(tbody.lastChild);
        }

        async function startReplay() {
            const rate = parseFloat(document.getElementById('rateInput').value) || 10;
            const limitVal = document.getElementById('limitInput').value;
            const max_events = limitVal ? parseInt(limitVal) : null;
            const continuous = document.getElementById('continuousCheck').checked;
            await fetch('/stream/start', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({ rate, max_events, continuous })
            });
        }
        async function pauseReplay() { await fetch('/stream/pause', { method: 'POST' }); }
        async function resumeReplay() { await fetch('/stream/resume', { method: 'POST' }); }
        async function stopReplay() { await fetch('/stream/stop', { method: 'POST' }); }
        async function resetReplay() { await fetch('/stream/reset', { method: 'POST' }); }
        async function stepReplay() { await fetch('/stream/step', { method: 'POST' }); }
        async function updateSpeed() {
            const rate = parseFloat(document.getElementById('rateInput').value) || 10;
            await fetch('/stream/speed', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({ rate })
            });
        }

        connectWS();
    </script>
</body>
</html>"""
    return HTMLResponse(content=html)

# ============================================================================
# WebSocket Endpoint
# ============================================================================

ws_router = APIRouter(tags=["WebSocket Stream"])

@ws_router.websocket("/ws/stream")
@ws_router.websocket("/ws/transactions")
async def websocket_stream(websocket: WebSocket):
    """
    Real-time WebSocket event feed.
    Pushes:
      - TRANSACTION_EVENT: real-time scores, latencies, and metadata
      - FRAUD_ALERT: triggered alerts and severity
      - STATUS_CHANGE: engine status updates
      - METRICS_UPDATE: periodic aggregate metric snapshots
    Slow consumers are protected by bounded queues to prevent ingestion stalls.
    """
    principal = await verify_websocket_principal(websocket)
    if principal is None:
        return
    initial_snapshot = {
        "status": replay_engine.get_status(),
        "metrics": replay_engine.metrics.get_summary()
    }
    await ws_hub.connect(websocket, initial_snapshot=initial_snapshot)
    try:
        while True:
            # Keep connection alive; accept any incoming ping/message
            data = await websocket.receive_text()
    except WebSocketDisconnect:
        await ws_hub.disconnect(websocket)
    except Exception:
        await ws_hub.disconnect(websocket)
