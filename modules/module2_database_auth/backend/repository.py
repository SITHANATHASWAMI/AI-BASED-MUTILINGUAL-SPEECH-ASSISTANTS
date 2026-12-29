"""Repository layer for VoxTel with live MySQL 8.0 persistence and honest demo fallback."""

from __future__ import annotations

import copy
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional

from sqlalchemy import desc, select

from modules.module1_voice_ai.backend.config.settings import settings, write_module_output
from modules.module2_database_auth.backend.connection import get_db_session, is_mysql_connected
from modules.module2_database_auth.backend.models import (
    AuthSession,
    Base,
    Bill,
    Complaint,
    ConversationSession,
    ConversationTurn,
    Customer,
    CustomerSubscription,
    EmergencyAlert,
    HandoverTicket,
    KBDocument,
    ModuleOutputLog,
    ServicePackage,
    UserAccount,
)
from modules.module2_database_auth.backend.seed_data import (
    BILLS,
    COMPLAINTS,
    CUSTOMERS,
    KB_DOCUMENTS,
    SERVICE_PACKAGES,
    SUBSCRIPTIONS,
)


def _to_primitive(val: Any) -> Any:
    if isinstance(val, Decimal):
        return float(val)
    if isinstance(val, (datetime, date)):
        return val.isoformat()
    return val


def _row_to_dict(obj: Any) -> Dict[str, Any]:
    return {c.name: _to_primitive(getattr(obj, c.name)) for c in obj.__table__.columns}


class _InMemoryDemoStore:
    """Explicit demo mirror used only when MYSQL_PASSWORD is not yet set in .env."""

    def __init__(self) -> None:
        self.customers: List[Dict[str, Any]] = []
        for idx, c in enumerate(CUSTOMERS, start=1):
            row = copy.deepcopy(c)
            row["customer_id"] = idx
            row["created_at"] = datetime.now(timezone.utc).isoformat()
            self.customers.append(row)

        self.packages: List[Dict[str, Any]] = []
        for idx, p in enumerate(SERVICE_PACKAGES, start=1):
            row = copy.deepcopy(p)
            row["package_id"] = idx
            self.packages.append(row)

        acct_map = {c["account_number"]: c["customer_id"] for c in self.customers}
        pkg_map = {p["package_code"]: p["package_id"] for p in self.packages}

        self.subscriptions: List[Dict[str, Any]] = []
        for idx, s in enumerate(SUBSCRIPTIONS, start=1):
            self.subscriptions.append(
                {
                    "subscription_id": idx,
                    "customer_id": acct_map[s["account_number"]],
                    "package_id": pkg_map[s["package_code"]],
                    "status": s["status"],
                    "start_date": s["start_date"],
                    "renewal_date": s["renewal_date"],
                    "data_used_gb": s["data_used_gb"],
                }
            )

        self.bills: List[Dict[str, Any]] = []
        for idx, b in enumerate(BILLS, start=1):
            row = copy.deepcopy(b)
            row["bill_id"] = idx
            row["customer_id"] = acct_map[row.pop("account_number")]
            row["generated_at"] = datetime.now(timezone.utc).isoformat()
            self.bills.append(row)

        self.complaints: List[Dict[str, Any]] = []
        for idx, cmp_ in enumerate(COMPLAINTS, start=1):
            row = copy.deepcopy(cmp_)
            row["complaint_id"] = idx
            row["customer_id"] = acct_map[row.pop("account_number")]
            now = datetime.now(timezone.utc).isoformat()
            row["created_at"] = now
            row["updated_at"] = now
            self.complaints.append(row)

        self.kb_documents: List[Dict[str, Any]] = []
        for idx, doc in enumerate(KB_DOCUMENTS, start=1):
            row = copy.deepcopy(doc)
            row["doc_id"] = idx
            row["updated_at"] = datetime.now(timezone.utc).isoformat()
            self.kb_documents.append(row)

        self.sessions: Dict[str, Dict[str, Any]] = {}
        self.turns: List[Dict[str, Any]] = []
        self.handover_tickets: List[Dict[str, Any]] = []
        self.module_outputs: List[Dict[str, Any]] = []
        self.users: List[Dict[str, Any]] = []
        self.auth_sessions: Dict[str, Dict[str, Any]] = {}
        self.emergency_alerts: List[Dict[str, Any]] = []


_demo_store = _InMemoryDemoStore()


class TelecomRepository:
    """Unified repository targeting MySQL 8.0, falling back to labeled demo store if configured."""

    def _session_or_none(self):
        return get_db_session()

    def active_storage_mode(self) -> str:
        session = self._session_or_none()
        if session is not None:
            session.close()
            return "mysql_live"
        return "demo_memory" if settings.allow_unconnected_demo else "disconnected"

    def list_customers(self) -> List[Dict[str, Any]]:
        session = self._session_or_none()
        if session:
            try:
                rows = session.execute(select(Customer).order_by(Customer.customer_id)).scalars().all()
                return [_row_to_dict(r) for r in rows]
            finally:
                session.close()
        return copy.deepcopy(_demo_store.customers)

    def get_customer(self, customer_id: int) -> Optional[Dict[str, Any]]:
        session = self._session_or_none()
        if session:
            try:
                row = session.get(Customer, customer_id)
                return _row_to_dict(row) if row else None
            finally:
                session.close()
        return next((copy.deepcopy(c) for c in _demo_store.customers if c["customer_id"] == customer_id), None)

    def list_packages(self, category: Optional[str] = None) -> List[Dict[str, Any]]:
        session = self._session_or_none()
        if session:
            try:
                stmt = select(ServicePackage).where(ServicePackage.is_active.is_(True))
                if category:
                    stmt = stmt.where(ServicePackage.category == category)
                rows = session.execute(stmt.order_by(ServicePackage.monthly_price)).scalars().all()
                return [_row_to_dict(r) for r in rows]
            finally:
                session.close()
        rows = [p for p in _demo_store.packages if p["is_active"]]
        if category:
            rows = [p for p in rows if p["category"].lower() == category.lower()]
        return sorted(copy.deepcopy(rows), key=lambda x: x["monthly_price"])

    def get_customer_subscription(self, customer_id: int) -> Optional[Dict[str, Any]]:
        session = self._session_or_none()
        if session:
            try:
                sub = session.execute(
                    select(CustomerSubscription)
                    .where(CustomerSubscription.customer_id == customer_id)
                    .order_by(desc(CustomerSubscription.subscription_id))
                ).scalars().first()
                if not sub:
                    return None
                pkg = session.get(ServicePackage, sub.package_id)
                data = _row_to_dict(sub)
                data["package"] = _row_to_dict(pkg) if pkg else None
                return data
            finally:
                session.close()
        sub = next((s for s in _demo_store.subscriptions if s["customer_id"] == customer_id), None)
        if not sub:
            return None
        pkg = next((p for p in _demo_store.packages if p["package_id"] == sub["package_id"]), None)
        data = copy.deepcopy(sub)
        data["package"] = copy.deepcopy(pkg)
        return data

    def get_customer_bills(self, customer_id: int) -> List[Dict[str, Any]]:
        session = self._session_or_none()
        if session:
            try:
                rows = (
                    session.execute(
                        select(Bill)
                        .where(Bill.customer_id == customer_id)
                        .order_by(desc(Bill.due_date))
                    )
                    .scalars()
                    .all()
                )
                return [_row_to_dict(r) for r in rows]
            finally:
                session.close()
        rows = [b for b in _demo_store.bills if b["customer_id"] == customer_id]
        return sorted(copy.deepcopy(rows), key=lambda x: x["due_date"], reverse=True)

    def get_customer_complaints(self, customer_id: int) -> List[Dict[str, Any]]:
        session = self._session_or_none()
        if session:
            try:
                rows = (
                    session.execute(
                        select(Complaint)
                        .where(Complaint.customer_id == customer_id)
                        .order_by(desc(Complaint.created_at))
                    )
                    .scalars()
                    .all()
                )
                return [_row_to_dict(r) for r in rows]
            finally:
                session.close()
        rows = [c for c in _demo_store.complaints if c["customer_id"] == customer_id]
        return sorted(copy.deepcopy(rows), key=lambda x: x["created_at"], reverse=True)

    def create_complaint(
        self,
        customer_id: int,
        category: str,
        subject: str,
        description: str,
        priority: str = "medium",
    ) -> Dict[str, Any]:
        import random

        ticket_number = f"CMP-{random.randint(45000, 99999)}"
        session = self._session_or_none()
        if session:
            try:
                item = Complaint(
                    ticket_number=ticket_number,
                    customer_id=customer_id,
                    category=category,
                    subject=subject[:160],
                    description=description,
                    status="open",
                    priority=priority,
                    assigned_team=f"{category} Support Desk",
                )
                session.add(item)
                session.commit()
                session.refresh(item)
                return _row_to_dict(item)
            finally:
                session.close()

        now = datetime.now(timezone.utc).isoformat()
        row = {
            "complaint_id": len(_demo_store.complaints) + 1,
            "ticket_number": ticket_number,
            "customer_id": customer_id,
            "category": category,
            "subject": subject[:160],
            "description": description,
            "status": "open",
            "priority": priority,
            "assigned_team": f"{category} Support Desk",
            "resolution_note": "Logged via VoxTel voice assistant; awaiting triage.",
            "created_at": now,
            "updated_at": now,
        }
        _demo_store.complaints.insert(0, row)
        return copy.deepcopy(row)

    def list_kb_documents(self) -> List[Dict[str, Any]]:
        session = self._session_or_none()
        if session:
            try:
                rows = session.execute(select(KBDocument).order_by(KBDocument.doc_id)).scalars().all()
                return [_row_to_dict(r) for r in rows]
            finally:
                session.close()
        return copy.deepcopy(_demo_store.kb_documents)

    def ensure_session(self, session_id: str, customer_id: int, detected_language: str = "en-IN") -> Dict[str, Any]:
        session = self._session_or_none()
        if session:
            try:
                existing = session.get(ConversationSession, session_id)
                if existing:
                    existing.detected_language = detected_language
                    session.commit()
                    session.refresh(existing)
                    return _row_to_dict(existing)
                obj = ConversationSession(
                    session_id=session_id,
                    customer_id=customer_id,
                    channel="web_voice",
                    detected_language=detected_language,
                    status="active",
                )
                session.add(obj)
                session.commit()
                session.refresh(obj)
                return _row_to_dict(obj)
            finally:
                session.close()

        now = datetime.now(timezone.utc).isoformat()
        if session_id not in _demo_store.sessions:
            _demo_store.sessions[session_id] = {
                "session_id": session_id,
                "customer_id": customer_id,
                "channel": "web_voice",
                "detected_language": detected_language,
                "status": "active",
                "started_at": now,
                "updated_at": now,
            }
        else:
            _demo_store.sessions[session_id]["detected_language"] = detected_language
            _demo_store.sessions[session_id]["updated_at"] = now
        return copy.deepcopy(_demo_store.sessions[session_id])

    def save_turn(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        session = self._session_or_none()
        if session:
            try:
                obj = ConversationTurn(**payload)
                session.add(obj)
                session.commit()
                session.refresh(obj)
                return _row_to_dict(obj)
            finally:
                session.close()

        row = copy.deepcopy(payload)
        row["turn_id"] = len(_demo_store.turns) + 1
        row["created_at"] = datetime.now(timezone.utc).isoformat()
        _demo_store.turns.append(row)
        return copy.deepcopy(row)

    def get_session_turns(self, session_id: str) -> List[Dict[str, Any]]:
        session = self._session_or_none()
        if session:
            try:
                rows = (
                    session.execute(
                        select(ConversationTurn)
                        .where(ConversationTurn.session_id == session_id)
                        .order_by(ConversationTurn.turn_id)
                    )
                    .scalars()
                    .all()
                )
                return [_row_to_dict(r) for r in rows]
            finally:
                session.close()
        return [copy.deepcopy(t) for t in _demo_store.turns if t["session_id"] == session_id]

    def create_handover_ticket(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        session = self._session_or_none()
        if session:
            try:
                obj = HandoverTicket(**payload)
                session.add(obj)
                # Mark session as escalated
                sess_row = session.get(ConversationSession, payload["session_id"])
                if sess_row:
                    sess_row.status = "escalated"
                session.commit()
                session.refresh(obj)
                return _row_to_dict(obj)
            finally:
                session.close()

        now = datetime.now(timezone.utc).isoformat()
        row = copy.deepcopy(payload)
        row["handover_id"] = len(_demo_store.handover_tickets) + 1
        row["created_at"] = now
        row["resolved_at"] = None
        _demo_store.handover_tickets.insert(0, row)
        if payload["session_id"] in _demo_store.sessions:
            _demo_store.sessions[payload["session_id"]]["status"] = "escalated"
        return copy.deepcopy(row)

    def list_handover_tickets(self) -> List[Dict[str, Any]]:
        session = self._session_or_none()
        if session:
            try:
                rows = (
                    session.execute(select(HandoverTicket).order_by(desc(HandoverTicket.created_at)))
                    .scalars()
                    .all()
                )
                return [_row_to_dict(r) for r in rows]
            finally:
                session.close()
        return copy.deepcopy(_demo_store.handover_tickets)

    def update_handover_ticket(
        self,
        ticket_code: str,
        status: str,
        assigned_agent: Optional[str],
        agent_note: Optional[str],
        transcript_json: Optional[List[Dict[str, Any]]] = None,
    ) -> Optional[Dict[str, Any]]:
        session = self._session_or_none()
        if session:
            try:
                obj = session.execute(
                    select(HandoverTicket).where(HandoverTicket.ticket_code == ticket_code)
                ).scalars().first()
                if not obj:
                    return None
                obj.status = status
                if assigned_agent is not None:
                    obj.assigned_agent = assigned_agent
                if agent_note is not None:
                    obj.agent_note = agent_note
                if transcript_json is not None:
                    obj.transcript_json = transcript_json
                if status in {"resolved", "rejected"}:
                    obj.resolved_at = datetime.now(timezone.utc)
                session.commit()
                session.refresh(obj)
                return _row_to_dict(obj)
            finally:
                session.close()

        for row in _demo_store.handover_tickets:
            if row["ticket_code"] == ticket_code:
                row["status"] = status
                if assigned_agent is not None:
                    row["assigned_agent"] = assigned_agent
                if agent_note is not None:
                    row["agent_note"] = agent_note
                if transcript_json is not None:
                    row["transcript_json"] = copy.deepcopy(transcript_json)
                if status in {"resolved", "rejected"}:
                    row["resolved_at"] = datetime.now(timezone.utc).isoformat()
                return copy.deepcopy(row)
        return None

    def log_module_output(
        self,
        module_name: str,
        artifact_type: str,
        artifact_path: str,
        trace_id: Optional[str] = None,
        summary_json: Optional[dict] = None,
    ) -> None:
        session = self._session_or_none()
        if session:
            try:
                obj = ModuleOutputLog(
                    module_name=module_name,
                    artifact_type=artifact_type,
                    artifact_path=artifact_path,
                    trace_id=trace_id,
                    summary_json=summary_json,
                )
                session.add(obj)
                session.commit()
                return
            except Exception:
                session.rollback()
            finally:
                session.close()
        _demo_store.module_outputs.insert(
            0,
            {
                "output_id": len(_demo_store.module_outputs) + 1,
                "module_name": module_name,
                "artifact_type": artifact_type,
                "artifact_path": artifact_path,
                "trace_id": trace_id,
                "summary_json": summary_json,
                "created_at": datetime.now(timezone.utc).isoformat(),
            },
        )

    def get_customer_context(self, customer_id: int) -> Dict[str, Any]:
        """Aggregate live account snapshot for RAG grounding and response generation."""
        customer = self.get_customer(customer_id)
        if not customer:
            return {}
        return {
            "customer": customer,
            "subscription": self.get_customer_subscription(customer_id),
            "bills": self.get_customer_bills(customer_id),
            "complaints": self.get_customer_complaints(customer_id),
            "storage_mode": "mysql_live" if is_mysql_connected() else self.active_storage_mode(),
        }

    def export_snapshot_to_output(self) -> str:
        """Export current database state summary into m01_database/output/."""
        snapshot = {
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "storage_mode": self.active_storage_mode(),
            "counts": {
                "customers": len(self.list_customers()),
                "service_packages": len(self.list_packages()),
                "kb_documents": len(self.list_kb_documents()),
                "handover_tickets": len(self.list_handover_tickets()),
                "users": len(_demo_store.users) if not is_mysql_connected() else -1,
                "emergency_alerts": len(self.list_emergency_alerts()),
            },
            "customers": self.list_customers(),
            "service_packages": self.list_packages(),
        }
        path = write_module_output("module2_database_auth", "db_snapshots/latest_snapshot.json", snapshot)
        return str(path)

    # --- Users & Auth Sessions ---
    def create_user(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        session = self._session_or_none()
        if session:
            try:
                obj = UserAccount(**payload)
                session.add(obj)
                session.commit()
                session.refresh(obj)
                return _row_to_dict(obj)
            finally:
                session.close()
        row = copy.deepcopy(payload)
        row["user_id"] = len(_demo_store.users) + 1
        row["created_at"] = datetime.now(timezone.utc).isoformat()
        _demo_store.users.append(row)
        return copy.deepcopy(row)

    def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        clean = email.strip().lower()
        session = self._session_or_none()
        if session:
            try:
                obj = session.execute(
                    select(UserAccount).where(UserAccount.email == clean)
                ).scalars().first()
                return _row_to_dict(obj) if obj else None
            finally:
                session.close()
        return next((copy.deepcopy(u) for u in _demo_store.users if u["email"] == clean), None)

    def get_user_by_id(self, user_id: int) -> Optional[Dict[str, Any]]:
        session = self._session_or_none()
        if session:
            try:
                obj = session.get(UserAccount, user_id)
                return _row_to_dict(obj) if obj else None
            finally:
                session.close()
        return next((copy.deepcopy(u) for u in _demo_store.users if u["user_id"] == user_id), None)

    def create_auth_session(self, token: str, user_id: int, expires_at: str) -> Dict[str, Any]:
        session = self._session_or_none()
        if session:
            try:
                dt = datetime.fromisoformat(expires_at.replace("Z", "+00:00")).replace(tzinfo=None)
                obj = AuthSession(token=token, user_id=user_id, expires_at=dt)
                session.add(obj)
                session.commit()
                session.refresh(obj)
                return _row_to_dict(obj)
            finally:
                session.close()
        rec = {"token": token, "user_id": user_id, "expires_at": expires_at}
        _demo_store.auth_sessions[token] = rec
        return copy.deepcopy(rec)

    def get_auth_session(self, token: str) -> Optional[Dict[str, Any]]:
        session = self._session_or_none()
        if session:
            try:
                obj = session.get(AuthSession, token)
                if not obj:
                    return None
                if obj.expires_at < datetime.utcnow():
                    session.delete(obj)
                    session.commit()
                    return None
                return _row_to_dict(obj)
            finally:
                session.close()
        rec = _demo_store.auth_sessions.get(token)
        if not rec:
            return None
        return copy.deepcopy(rec)

    def delete_auth_session(self, token: str) -> None:
        session = self._session_or_none()
        if session:
            try:
                obj = session.get(AuthSession, token)
                if obj:
                    session.delete(obj)
                    session.commit()
                return
            finally:
                session.close()
        _demo_store.auth_sessions.pop(token, None)

    # --- Emergency Alerts ---
    def create_emergency_alert(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        session = self._session_or_none()
        if session:
            try:
                clean = {k: v for k, v in payload.items() if k != "created_at"}
                obj = EmergencyAlert(**clean)
                session.add(obj)
                session.commit()
                session.refresh(obj)
                return _row_to_dict(obj)
            finally:
                session.close()
        row = copy.deepcopy(payload)
        row["alert_id"] = len(_demo_store.emergency_alerts) + 1
        row.setdefault("created_at", datetime.now(timezone.utc).isoformat())
        _demo_store.emergency_alerts.insert(0, row)
        return copy.deepcopy(row)

    def list_emergency_alerts(self) -> List[Dict[str, Any]]:
        session = self._session_or_none()
        if session:
            try:
                rows = (
                    session.execute(select(EmergencyAlert).order_by(desc(EmergencyAlert.created_at)))
                    .scalars()
                    .all()
                )
                return [_row_to_dict(r) for r in rows]
            finally:
                session.close()
        return copy.deepcopy(_demo_store.emergency_alerts)


repo = TelecomRepository()
