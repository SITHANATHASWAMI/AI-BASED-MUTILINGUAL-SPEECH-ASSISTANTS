"""MySQL 8.0 connection manager, health check, and session factory."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Optional

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from modules.module1_voice_ai.backend.config.settings import IS_SERVERLESS, settings, write_module_output

_engine: Optional[Engine] = None
_SessionLocal: Optional[sessionmaker] = None
_last_error: Optional[str] = None
_mysql_available: bool = False


def get_mysql_connect_args(timeout: int = 8) -> Dict[str, Any]:
    """Return PyMySQL connect_args with TLS/SSL enabled for cloud MySQL (TiDB/Aiven/RDS)."""
    args: Dict[str, Any] = {"connect_timeout": timeout}
    if settings.mysql_ssl:
        import ssl

        args["ssl"] = ssl.create_default_context()
    return args


def test_mysql_connection(include_db: bool = True) -> Dict[str, Any]:
    """Probe MySQL connectivity without masking credential or server errors."""
    global _last_error, _mysql_available

    # Only skip to demo mode if: serverless AND host is localhost AND no password set
    # If MYSQL_HOST is set to a remote host, always try to connect
    is_localhost = settings.mysql_host in {"localhost", "127.0.0.1", ""}
    has_password = bool(settings.mysql_password)

    if (
        IS_SERVERLESS
        and settings.allow_unconnected_demo
        and is_localhost
        and not has_password
    ):
        _mysql_available = False
        _last_error = "Localhost MySQL is unavailable on serverless runtime; running in demo_memory mode."
        status = {
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "connected": False,
            "engine": "mysql",
            "version": None,
            "host": settings.mysql_host,
            "port": settings.mysql_port,
            "database": settings.mysql_database,
            "mode": "demo_memory",
            "error": _last_error,
            "setup_hint": "Set MYSQL_HOST/MYSQL_USER/MYSQL_PASSWORD/MYSQL_DATABASE in Vercel env vars for live MySQL.",
        }
        write_module_output("module2_database_auth", "db_health.json", status)
        return status

    url = settings.mysql_url if include_db else settings.mysql_server_url
    try:
        probe_engine = create_engine(
            url,
            pool_pre_ping=True,
            connect_args=get_mysql_connect_args(timeout=6),
        )
        with probe_engine.connect() as conn:
            version = conn.execute(text("SELECT VERSION()")).scalar()
            current_db = conn.execute(text("SELECT DATABASE()")).scalar() if include_db else None
        probe_engine.dispose()
        _last_error = None
        _mysql_available = True
        status = {
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "connected": True,
            "engine": "mysql",
            "version": version,
            "host": settings.mysql_host,
            "port": settings.mysql_port,
            "database": current_db or settings.mysql_database,
            "mode": "mysql_live",
            "error": None,
            "setup_hint": None,
        }
    except Exception as exc:
        _mysql_available = False
        _last_error = str(exc)
        hint = (
            "Set MYSQL_USER and MYSQL_PASSWORD in .env, ensure MySQL 8.0 is running, "
            "and run: python modules/module2_database_auth/init_db.py"
        )
        status = {
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "connected": False,
            "engine": "mysql",
            "version": None,
            "host": settings.mysql_host,
            "port": settings.mysql_port,
            "database": settings.mysql_database,
            "mode": "demo_memory" if settings.allow_unconnected_demo else "disconnected",
            "error": _last_error,
            "setup_hint": hint,
        }

    write_module_output("module2_database_auth", "db_health.json", status)
    return status


def get_engine() -> Optional[Engine]:
    global _engine, _SessionLocal
    if _engine is not None:
        return _engine
    probe = test_mysql_connection(include_db=True)
    if not probe["connected"]:
        return None
    _engine = create_engine(
        settings.mysql_url,
        pool_pre_ping=True,
        pool_recycle=1800,
        pool_size=5,
        max_overflow=10,
        connect_args=get_mysql_connect_args(timeout=8),
    )
    _SessionLocal = sessionmaker(bind=_engine, autoflush=False, autocommit=False)
    return _engine


def reset_engine() -> None:
    """Force re-probing MySQL (used after updating .env or initializing DB)."""
    global _engine, _SessionLocal
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _SessionLocal = None


def get_db_session() -> Optional[Session]:
    """Return a SQLAlchemy session connected to MySQL, or None if unavailable."""
    if _SessionLocal is None:
        if get_engine() is None:
            return None
    return _SessionLocal() if _SessionLocal else None


def is_mysql_connected() -> bool:
    return _mysql_available


def get_last_mysql_error() -> Optional[str]:
    return _last_error
