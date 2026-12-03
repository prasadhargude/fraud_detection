"""
Asynchronous Live Transaction Replay Engine
Simulates live streaming of transactions from CSV, executes Phase 1 model inference,
persists events and alerts, and broadcasts real-time events via WebSockets.
"""
import asyncio
import time
import uuid
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional
import pandas as pd

from ..config import settings
from ..db.session import SessionLocal, init_db
from ..db.models import ReplaySession, TransactionEvent
from ..api.service import InferenceService
from ..preprocessing.preprocessor import FeatureValidationError
from .metrics import IncrementalMetricsTracker
from .websocket_hub import ws_hub, WebSocketHub
from .alert_manager import AlertManager
from ..audit.logger import audit_logger

class ReplayEngine:
    """Manages transaction streaming lifecycle, rate pacing, and event delivery."""
    def __init__(
        self,
        service: Optional[InferenceService] = None,
        hub: Optional[WebSocketHub] = None,
        metrics: Optional[IncrementalMetricsTracker] = None,
        alert_manager: Optional[AlertManager] = None
    ):
        self.service = service or InferenceService()
        self.hub = hub or ws_hub
        self.metrics = metrics or IncrementalMetricsTracker()
        self.alert_manager = alert_manager or AlertManager()

        # Engine state
        self.status = "STOPPED"  # STOPPED, RUNNING, PAUSED, COMPLETED, FAILED
        self.rate = settings.default_replay_rate
        self.dataset_path = settings.test_dataset_path
        self.active_session_id: Optional[str] = None
        self.model_name = settings.default_model_name
        self.max_events: Optional[int] = None
        self.continuous = False

        # Internal task and synchronization
        self._replay_task: Optional[asyncio.Task] = None
        self._pause_event = asyncio.Event()
        self._pause_event.set() # Set means not paused
        self._stop_requested = False
        self._lock = asyncio.Lock()

        # Data buffer
        self._df: Optional[pd.DataFrame] = None
        self._current_index = 0
        self._total_rows = 0

        # Auto-initialize database tables if not existing
        init_db()
        self._recover_stale_sessions()

    def _recover_stale_sessions(self):
        """Recovers or marks previously interrupted running sessions as STOPPED on startup."""
        db = SessionLocal()
        try:
            stale = db.query(ReplaySession).filter(ReplaySession.status.in_(["RUNNING", "PAUSED"])).all()
            for s in stale:
                s.status = "STOPPED"
                s.end_time = datetime.now(timezone.utc)
                s.error_details = "Session marked STOPPED during engine restart recovery."
            db.commit()
        except Exception as e:
            audit_logger.warning(f"Error during stale session recovery: {e}")
        finally:
            db.close()

    def _load_dataset(self, path: Path) -> pd.DataFrame:
        """Loads and validates the transaction CSV without modifying original files."""
        if not path.exists():
            raise FileNotFoundError(f"Dataset CSV not found at {path}")
        df = pd.read_csv(path)
        if df.empty:
            raise ValueError(f"Dataset at {path} contains no records.")
        return df

    async def start(
        self,
        dataset_path: Optional[Path] = None,
        rate: Optional[float] = None,
        max_events: Optional[int] = None,
        model_name: Optional[str] = None,
        continuous: bool = False
    ) -> Dict[str, Any]:
        """Starts or restarts a simulation replay session."""
        async with self._lock:
            if self.status == "RUNNING":
                raise RuntimeError("A replay session is already RUNNING. Stop or pause it first.")

            # Validate parameters
            target_path = Path(dataset_path) if dataset_path else self.dataset_path
            target_rate = float(rate) if rate is not None else self.rate
            if target_rate <= 0 or target_rate > settings.max_replay_rate:
                raise ValueError(f"Rate must be between 0.1 and {settings.max_replay_rate} events/sec.")

            self.dataset_path = target_path
            self.rate = target_rate
            self.max_events = int(max_events) if max_events is not None else None
            self.continuous = continuous
            self.model_name = model_name or self.service.registry.default_model_name

            # Load dataset if not loaded or if path changed
            self._df = self._load_dataset(self.dataset_path)
            self._total_rows = len(self._df)
            self._current_index = 0
            self._stop_requested = False
            self._pause_event.set()

            # Create new persistent ReplaySession in DB
            self.active_session_id = f"SESS_{uuid.uuid4().hex[:12].upper()}"
            db = SessionLocal()
            try:
                session_obj = ReplaySession(
                    session_id=self.active_session_id,
                    dataset_name=self.dataset_path.name,
                    model_id=self.model_name,
                    status="RUNNING",
                    rate=self.rate,
                    total_rows=self.max_events or self._total_rows,
                    start_time=datetime.now(timezone.utc)
                )
                db.add(session_obj)
                db.commit()
            finally:
                db.close()

            self.status = "RUNNING"
            self.metrics.reset()

            # Launch background worker
            self._replay_task = asyncio.create_task(self._run_loop())

            audit_logger.info(
                f"Replay started: session={self.active_session_id} rate={self.rate}/s "
                f"max_events={self.max_events} continuous={self.continuous}"
            )
            await self.hub.broadcast("STATUS_CHANGE", self.get_status())
            return self.get_status()

    async def pause(self) -> Dict[str, Any]:
        """Pauses a currently running replay at a safe event boundary."""
        async with self._lock:
            if self.status != "RUNNING":
                raise RuntimeError(f"Cannot pause replay with status '{self.status}'. Must be RUNNING.")
            self._pause_event.clear()
            self.status = "PAUSED"

            # Update DB
            db = SessionLocal()
            try:
                s = db.query(ReplaySession).filter(ReplaySession.session_id == self.active_session_id).first()
                if s:
                    s.status = "PAUSED"
                    db.commit()
            finally:
                db.close()

            audit_logger.info(f"Replay paused at sequence {self._current_index}")
            await self.hub.broadcast("STATUS_CHANGE", self.get_status())
            return self.get_status()

    async def resume(self) -> Dict[str, Any]:
        """Resumes a paused replay."""
        async with self._lock:
            if self.status != "PAUSED":
                raise RuntimeError(f"Cannot resume replay with status '{self.status}'. Must be PAUSED.")
            self.status = "RUNNING"
            self._pause_event.set()

            # Update DB
            db = SessionLocal()
            try:
                s = db.query(ReplaySession).filter(ReplaySession.session_id == self.active_session_id).first()
                if s:
                    s.status = "RUNNING"
                    db.commit()
            finally:
                db.close()

            audit_logger.info(f"Replay resumed at sequence {self._current_index}")
            await self.hub.broadcast("STATUS_CHANGE", self.get_status())
            return self.get_status()

    async def stop(self) -> Dict[str, Any]:
        """Stops the active replay cleanly without corrupting the database."""
        async with self._lock:
            if self.status in ("STOPPED", "COMPLETED", "FAILED"):
                return self.get_status()

            self._stop_requested = True
            self._pause_event.set() # Unblock if paused to allow clean termination
            self.status = "STOPPED"

            if self._replay_task and not self._replay_task.done():
                try:
                    await asyncio.wait_for(asyncio.shield(self._replay_task), timeout=2.0)
                except (asyncio.TimeoutError, asyncio.CancelledError):
                    self._replay_task.cancel()

            # Update DB
            if self.active_session_id:
                db = SessionLocal()
                try:
                    s = db.query(ReplaySession).filter(ReplaySession.session_id == self.active_session_id).first()
                    if s:
                        s.status = "STOPPED"
                        s.end_time = datetime.now(timezone.utc)
                        s.processed_count = self._current_index
                        s.current_sequence = self._current_index
                        db.commit()
                finally:
                    db.close()

            audit_logger.info(f"Replay stopped at sequence {self._current_index}")
            await self.hub.broadcast("STATUS_CHANGE", self.get_status())
            return self.get_status()

    async def reset(self) -> Dict[str, Any]:
        """
        Resets replay sequence pointer. Explicit documented semantics:
        Never deletes historical database records; simply resets internal pointer
        and prepares for a fresh session ID on the next start.
        """
        await self.stop()
        async with self._lock:
            self._current_index = 0
            self.active_session_id = None
            self.metrics.reset()
            audit_logger.info("Replay position reset to 0. Historical data preserved in database.")
            await self.hub.broadcast("STATUS_CHANGE", self.get_status())
            return self.get_status()

    async def set_speed(self, new_rate: float) -> Dict[str, Any]:
        """Dynamically adjusts the transaction streaming rate in real time."""
        rate = float(new_rate)
        if rate <= 0 or rate > settings.max_replay_rate:
            raise ValueError(f"Rate must be between 0.1 and {settings.max_replay_rate} events/sec.")
        
        self.rate = rate
        if self.active_session_id:
            db = SessionLocal()
            try:
                s = db.query(ReplaySession).filter(ReplaySession.session_id == self.active_session_id).first()
                if s:
                    s.rate = rate
                    db.commit()
            finally:
                db.close()

        audit_logger.info(f"Replay rate updated dynamically to {rate} events/sec.")
        await self.hub.broadcast("STATUS_CHANGE", self.get_status())
        return self.get_status()

    async def set_limit(self, new_limit: Optional[int]) -> Dict[str, Any]:
        """Dynamically adjusts or removes the maximum transaction count limit."""
        if new_limit is not None and new_limit <= 0:
            raise ValueError("Limit must be a positive integer or None for unlimited.")
        self.max_events = new_limit
        audit_logger.info(f"Replay limit updated to {new_limit}")
        await self.hub.broadcast("STATUS_CHANGE", self.get_status())
        return self.get_status()

    async def step(self) -> Optional[Dict[str, Any]]:
        """Processes a single transaction synchronously for demonstration/debugging."""
        if self._df is None:
            self._df = self._load_dataset(self.dataset_path)
            self._total_rows = len(self._df)

        if not self.active_session_id:
            self.active_session_id = f"SESS_STEP_{uuid.uuid4().hex[:8].upper()}"
            db = SessionLocal()
            try:
                db.add(ReplaySession(
                    session_id=self.active_session_id,
                    dataset_name=self.dataset_path.name,
                    model_id=self.model_name,
                    status="RUNNING",
                    rate=1.0,
                    total_rows=self._total_rows,
                    start_time=datetime.now(timezone.utc)
                ))
                db.commit()
            finally:
                db.close()

        if self._current_index >= self._total_rows:
            return None

        event_data = await self._process_single_row(self._current_index)
        self._current_index += 1
        return event_data

    async def _run_loop(self):
        """Main replay coroutine executing paced event scoring and delivery."""
        try:
            sim_base_time = datetime.now(timezone.utc) - timedelta(hours=24)

            while not self._stop_requested:
                # Check for pause
                await self._pause_event.wait()
                if self._stop_requested:
                    break

                # Check completion conditions
                if self.max_events is not None and self._current_index >= self.max_events:
                    audit_logger.info(f"Reached configured limit of {self.max_events} events.")
                    break

                if self._current_index >= self._total_rows:
                    if self.continuous:
                        # Wrap around in continuous mode
                        self._current_index = 0
                        audit_logger.info("Continuous mode active: looping dataset from beginning.")
                    else:
                        audit_logger.info("Reached end of dataset CSV.")
                        break

                loop_start = time.perf_counter()

                # Process single row
                try:
                    await self._process_single_row(self._current_index, sim_base_time)
                except Exception as e:
                    self.metrics.record_error()
                    audit_logger.error(f"Error processing row index {self._current_index}: {e}")

                self._current_index += 1

                # Dynamic sleep interval to match target rate
                expected_interval = 1.0 / max(self.rate, 0.1)
                elapsed = time.perf_counter() - loop_start
                sleep_time = max(expected_interval - elapsed, 0.001)
                await asyncio.sleep(sleep_time)

            # Clean exit
            self.status = "COMPLETED" if not self._stop_requested else "STOPPED"
            db = SessionLocal()
            try:
                s = db.query(ReplaySession).filter(ReplaySession.session_id == self.active_session_id).first()
                if s:
                    s.status = self.status
                    s.end_time = datetime.now(timezone.utc)
                    s.processed_count = self._current_index
                    s.current_sequence = self._current_index
                    db.commit()
            finally:
                db.close()

            await self.hub.broadcast("STATUS_CHANGE", self.get_status())
            audit_logger.info(f"Replay loop finished with status: {self.status}")

        except asyncio.CancelledError:
            self.status = "STOPPED"
        except Exception as e:
            self.status = "FAILED"
            audit_logger.critical(f"Replay loop failed with unhandled exception: {e}", exc_info=True)
            db = SessionLocal()
            try:
                s = db.query(ReplaySession).filter(ReplaySession.session_id == self.active_session_id).first()
                if s:
                    s.status = "FAILED"
                    s.error_details = str(e)
                    s.end_time = datetime.now(timezone.utc)
                    db.commit()
            finally:
                db.close()
            await self.hub.broadcast("STATUS_CHANGE", self.get_status())

    async def _process_single_row(
        self,
        row_idx: int,
        sim_base_time: Optional[datetime] = None
    ) -> Optional[Dict[str, Any]]:
        """Processes, scores, persists, and publishes a single transaction row."""
        raw_row = self._df.iloc[row_idx].to_dict()

        # Extract isolated ground truth label if present
        ground_truth = int(raw_row["label"]) if "label" in raw_row and pd.notna(raw_row["label"]) else None

        # Clean payload for inference: remove target/prediction labels
        inference_payload = raw_row.copy()
        for k in ("label", "is_fraud", "fraud_label", "ground_truth", "fraud_score", "risk_tier", "predicted_label", "decision"):
            inference_payload.pop(k, None)

        # Persist full clean features (excluding evaluation/historical labels) for downstream TreeSHAP
        clean_features_snapshot = {}
        for k, v in inference_payload.items():
            if pd.notna(v):
                if hasattr(v, "item"):
                    clean_features_snapshot[k] = v.item()
                else:
                    clean_features_snapshot[k] = v

        # 1. Inference through Phase 1 Service
        pred_res = self.service.predict_single(inference_payload, model_name=self.model_name)

        # 2. Generate simulated timestamp
        now_utc = datetime.now(timezone.utc)
        hour_val = int(raw_row.get("hour", 0))
        if sim_base_time:
            # Anchor simulated time to original dataset hour
            sim_time = sim_base_time + timedelta(hours=hour_val, seconds=row_idx * 15)
        else:
            sim_time = now_utc

        event_id = f"EVT_{uuid.uuid4().hex[:12].upper()}"
        source_txn_id = str(raw_row.get("txn_id", f"TXN_{row_idx}"))
        account_id = str(raw_row.get("account_id", "")) if "account_id" in raw_row else None
        merchant_id = str(raw_row.get("merchant_id", "")) if "merchant_id" in raw_row else None
        amount = float(raw_row.get("amount", 0.0))
        country = str(raw_row.get("country", "US"))
        category = str(raw_row.get("category", "retail"))

        # 3. Persist Event to Database
        db = SessionLocal()
        alert_obj = None
        alert_dict = None
        try:
            event = TransactionEvent(
                event_id=event_id,
                session_id=self.active_session_id,
                sequence=row_idx + 1,
                source_txn_id=source_txn_id,
                account_id=account_id,
                merchant_id=merchant_id,
                amount=amount,
                hour=hour_val,
                country=country,
                category=category,
                simulation_timestamp=sim_time,
                ingestion_timestamp=now_utc,
                prediction_timestamp=now_utc,
                model_id=pred_res.model_id,
                score=pred_res.fraud_probability,
                score_semantics=pred_res.score_semantics,
                is_calibrated=pred_res.is_calibrated,
                decision=pred_res.decision,
                risk_tier=pred_res.risk_tier,
                latency_ms=pred_res.latency_ms,
                ground_truth_label=ground_truth,
                raw_metadata=json.dumps({"hour": hour_val, "category": category, "country": country}),
                full_features_json=json.dumps(clean_features_snapshot),
            )
            db.add(event)
            db.flush()

            # 4. Check & Generate Alert if triggered
            alert_obj = self.alert_manager.evaluate_and_create_alert(db, event)

            # Update session counter periodically
            if (row_idx + 1) % 50 == 0:
                s = db.query(ReplaySession).filter(ReplaySession.session_id == self.active_session_id).first()
                if s:
                    s.processed_count = row_idx + 1
                    s.current_sequence = row_idx + 1

            db.commit()
            db.refresh(event)
            if alert_obj:
                db.refresh(alert_obj)
                alert_dict = alert_obj.to_dict()
        finally:
            db.close()

        # 5. Update In-Memory Metrics
        is_alert = alert_obj is not None
        self.metrics.record_event(
            amount=amount,
            decision=pred_res.decision,
            risk_tier=pred_res.risk_tier,
            latency_ms=pred_res.latency_ms,
            is_alert=is_alert,
            ground_truth_label=ground_truth
        )

        # 6. Broadcast via WebSocket
        event_payload = {
            "event_id": event_id,
            "session_id": self.active_session_id,
            "sequence": row_idx + 1,
            "source_txn_id": source_txn_id,
            "account_id": account_id,
            "merchant_id": merchant_id,
            "amount": amount,
            "country": country,
            "category": category,
            "decision": pred_res.decision,
            "risk_tier": pred_res.risk_tier,
            "score": round(pred_res.fraud_probability, 4),
            "score_semantics": pred_res.score_semantics,
            "latency_ms": pred_res.latency_ms,
            "simulation_timestamp": sim_time.isoformat()
        }
        await self.hub.broadcast("TRANSACTION_EVENT", event_payload)

        if alert_dict:
            await self.hub.broadcast("FRAUD_ALERT", alert_dict)

        # Periodic metrics broadcast
        if (row_idx + 1) % 25 == 0:
            await self.hub.broadcast("METRICS_UPDATE", self.metrics.get_summary())

        return event_payload

    def get_status(self) -> Dict[str, Any]:
        """Returns the current replay engine state."""
        return {
            "status": self.status,
            "session_id": self.active_session_id,
            "dataset": self.dataset_path.name if self.dataset_path else None,
            "rate_events_per_sec": self.rate,
            "processed_count": self._current_index,
            "total_rows": self.max_events or self._total_rows,
            "model_id": self.model_name,
            "continuous": self.continuous,
            "connected_ws_clients": self.hub.get_connection_count()
        }

# Global replay engine singleton
replay_engine = ReplayEngine()
