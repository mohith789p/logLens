import io
import logging
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.logging import configure_logging, investigation_id_var, request_id_var
from app.database import session as db_session
from app.database.models import Investigation, LogEntry, User
from app.services.audit_service import AuditPersistenceError, get_investigation_audit_history, record_audit_event


def test_configure_logging_idempotent_and_correlates_context():
    logger1 = configure_logging(logging.INFO)
    logger2 = configure_logging(logging.INFO)
    assert logger1 is logger2
    handlers = [h for h in logger1.handlers if getattr(h, "_loglens_handler", False)]
    assert len(handlers) == 1
    assert logger1.propagate is False

    buf = io.StringIO()
    old_stream = handlers[0].setStream(buf)
    child = logging.getLogger("app.test_child")
    t_inv = investigation_id_var.set("inv-abc")
    t_req = request_id_var.set("req-123")
    try:
        child.info("Lifecycle step", extra={"event": "test_event", "stage": "parsing"})
    finally:
        investigation_id_var.reset(t_inv)
        request_id_var.reset(t_req)
        handlers[0].setStream(old_stream)

    out = buf.getvalue()
    assert "event=test_event" in out
    assert "investigation_id=inv-abc" in out
    assert "request_id=req-123" in out


def test_audit_idempotency_and_explicit_failure(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'audit.db'}", connect_args={"check_same_thread": False})
    Session = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    db_session.Base.metadata.create_all(bind=engine)
    monkeypatch.setattr(db_session, "SessionLocal", Session)

    with Session() as db:
        db.add(User(id="u1", email="a@b.com", password_hash="x"))
        db.add(Investigation(id="inv-1", user_id="u1", title="T"))
        db.add(LogEntry(investigation_id="inv-1", severity="INFO", service="s", message="m", source_file="f.log", line_number=1, raw="r"))
        db.commit()
        hist_entry = db.query(LogEntry).first()
        assert hist_entry.log_format is None and hist_entry.parse_status is None and hist_entry.end_line_number is None

    e1 = record_audit_event("inv-1", "file_detection", "detection", {"files": 1}, event_key="file_detection")
    e2 = record_audit_event("inv-1", "file_detection", "detection", {"files": 1}, event_key="file_detection")
    assert e1["id"] == e2["id"] and e1["seq"] == 1

    with Session() as db:
        assert len(get_investigation_audit_history(db, "inv-1")) == 1

    monkeypatch.setattr(db_session, "SessionLocal", lambda: (_ for _ in ()).throw(RuntimeError("DB down")))
    with pytest.raises(AuditPersistenceError):
        record_audit_event("inv-1", "parsing_normalization", "parsing", {})
