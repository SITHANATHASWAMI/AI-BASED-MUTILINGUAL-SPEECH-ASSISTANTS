"""Initialize the MySQL 8.0 VoxTel database, create tables, seed sample data, and write report."""

from __future__ import annotations

import shutil
import sys
from datetime import date, datetime, timezone
from pathlib import Path

from sqlalchemy import create_engine, select, text

ROOT_DIR = Path(__file__).resolve().parents[3]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from modules.module1_voice_ai.backend.config.settings import ensure_output_dirs, get_module_output_dir, settings, write_module_output
from modules.module2_database_auth.backend.connection import get_mysql_connect_args, reset_engine, test_mysql_connection
from modules.module2_database_auth.backend.models import (
    Base,
    Bill,
    Complaint,
    Customer,
    CustomerSubscription,
    KBDocument,
    ServicePackage,
)
from modules.module2_database_auth.backend.seed_data import (
    BILLS,
    COMPLAINTS,
    CUSTOMERS,
    KB_DOCUMENTS,
    SERVICE_PACKAGES,
    SUBSCRIPTIONS,
)


def init_mysql_database() -> dict:
    """Create the MySQL database if absent, build all tables, and seed telecom records."""
    ensure_output_dirs()
    out_dir = get_module_output_dir("module2_database_auth")

    # Always copy schema.sql to module output folder as documented artifact
    schema_src = Path(__file__).parent.parent / "schema.sql"
    schema_dst = out_dir / "schema_export.sql"
    if schema_src.exists():
        shutil.copyfile(schema_src, schema_dst)

    server_check = test_mysql_connection(include_db=False)
    if not server_check["connected"]:
        report = {
            "initialized_at": datetime.now(timezone.utc).isoformat(),
            "success": False,
            "mode": "mysql_unreachable",
            "error": server_check["error"],
            "setup_hint": server_check["setup_hint"],
            "schema_export": str(schema_dst),
        }
        write_module_output("module2_database_auth", "db_init_report.json", report)
        return report

    # Create database
    server_engine = create_engine(
        settings.mysql_server_url,
        pool_pre_ping=True,
        connect_args=get_mysql_connect_args(timeout=10),
    )
    with server_engine.connect() as conn:
        conn.execute(
            text(
                f"CREATE DATABASE IF NOT EXISTS `{settings.mysql_database}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
        )
        conn.commit()
    server_engine.dispose()

    # Create tables via SQLAlchemy ORM metadata
    db_engine = create_engine(
        settings.mysql_url,
        pool_pre_ping=True,
        connect_args=get_mysql_connect_args(timeout=10),
    )
    Base.metadata.create_all(db_engine)

    from sqlalchemy.orm import sessionmaker

    Session = sessionmaker(bind=db_engine)
    seeded = {"customers": 0, "packages": 0, "subscriptions": 0, "bills": 0, "complaints": 0, "kb_documents": 0}

    with Session() as session:
        # Customers
        for c in CUSTOMERS:
            exists = session.execute(
                select(Customer).where(Customer.account_number == c["account_number"])
            ).scalars().first()
            if not exists:
                session.add(Customer(**c))
                seeded["customers"] += 1
        session.commit()

        # Service Packages
        for p in SERVICE_PACKAGES:
            exists = session.execute(
                select(ServicePackage).where(ServicePackage.package_code == p["package_code"])
            ).scalars().first()
            if not exists:
                session.add(ServicePackage(**p))
                seeded["packages"] += 1
        session.commit()

        acct_map = {
            c.account_number: c.customer_id for c in session.execute(select(Customer)).scalars().all()
        }
        pkg_map = {
            p.package_code: p.package_id for p in session.execute(select(ServicePackage)).scalars().all()
        }

        # Subscriptions
        if not session.execute(select(CustomerSubscription)).scalars().first():
            for s in SUBSCRIPTIONS:
                session.add(
                    CustomerSubscription(
                        customer_id=acct_map[s["account_number"]],
                        package_id=pkg_map[s["package_code"]],
                        status=s["status"],
                        start_date=date.fromisoformat(s["start_date"]),
                        renewal_date=date.fromisoformat(s["renewal_date"]),
                        data_used_gb=s["data_used_gb"],
                    )
                )
                seeded["subscriptions"] += 1
            session.commit()

        # Bills
        for b in BILLS:
            exists = session.execute(
                select(Bill).where(Bill.bill_number == b["bill_number"])
            ).scalars().first()
            if not exists:
                data = dict(b)
                acct = data.pop("account_number")
                data["customer_id"] = acct_map[acct]
                data["due_date"] = date.fromisoformat(data["due_date"])
                session.add(Bill(**data))
                seeded["bills"] += 1
        session.commit()

        # Complaints
        for cmp_ in COMPLAINTS:
            exists = session.execute(
                select(Complaint).where(Complaint.ticket_number == cmp_["ticket_number"])
            ).scalars().first()
            if not exists:
                data = dict(cmp_)
                acct = data.pop("account_number")
                data["customer_id"] = acct_map[acct]
                session.add(Complaint(**data))
                seeded["complaints"] += 1
        session.commit()

        # KB Documents
        for doc in KB_DOCUMENTS:
            exists = session.execute(
                select(KBDocument).where(KBDocument.doc_key == doc["doc_key"])
            ).scalars().first()
            if not exists:
                session.add(KBDocument(**doc))
                seeded["kb_documents"] += 1
        session.commit()

    db_engine.dispose()
    reset_engine()
    test_mysql_connection(include_db=True)

    report = {
        "initialized_at": datetime.now(timezone.utc).isoformat(),
        "success": True,
        "database": settings.mysql_database,
        "host": settings.mysql_host,
        "port": settings.mysql_port,
        "tables_created": list(Base.metadata.tables.keys()),
        "rows_seeded_this_run": seeded,
        "schema_export": str(schema_dst),
    }
    write_module_output("module2_database_auth", "db_init_report.json", report)
    return report


if __name__ == "__main__":
    import json

    result = init_mysql_database()
    print(json.dumps(result, indent=2))
    if not result["success"]:
        sys.exit(1)
