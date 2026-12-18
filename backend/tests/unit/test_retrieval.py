from app.log_processing.retrieval import retrieve_evidence


def _records() -> list[dict]:
    return [
        {"source_file": "auth-service.log", "line_number": 1, "timestamp": "2026-12-16T10:06:55", "severity": "INFO", "service": "auth-service", "request_id": "PAY-1003", "raw": "INFO auth-service token ok request_id=PAY-1003"},
        {"source_file": "database-service.log", "line_number": 1, "timestamp": "2026-12-16T10:07:02", "severity": "ERROR", "service": "database-service", "request_id": None, "raw": "ERROR database-service pool exhausted"},
        {"source_file": "payment-service.log", "line_number": 1, "timestamp": "2026-12-16T10:07:01", "severity": "INFO", "service": "payment-service", "request_id": "PAY-1003", "raw": "INFO payment-service accepted request_id=PAY-1003"},
        {"source_file": "payment-service.log", "line_number": 2, "timestamp": "2026-12-16T10:07:04", "severity": "ERROR", "service": "payment-service", "request_id": "PAY-1003", "raw": "ERROR payment-service Database connection acquisition failed request_id=PAY-1003"},
        {"source_file": "payment-service.log", "line_number": 3, "timestamp": "2026-12-16T10:07:05", "severity": "ERROR", "service": "payment-service", "request_id": "PAY-1003", "raw": "ERROR payment-service Payment request failed request_id=PAY-1003"},
    ]


def test_retrieval_by_service_filename_time_and_request_id():
    recs = _records()
    assert len(retrieve_evidence(recs, {"target": "payment-service", "keywords": ["failed"]}, context=0)) == 2
    assert len(retrieve_evidence(recs, {"source_file": "payment-service.log", "keywords": ["acquisition failed"]}, context=0)) == 1
    assert len(retrieve_evidence(recs, {"target": "database-service", "time_range": {"start": "10:07:00", "end": "10:07:03"}}, context=0)) == 1
    assert len(retrieve_evidence(recs, {"target": "auth-service", "request_id": "PAY-1003"}, context=0)) == 1


def test_retrieval_context_stays_within_same_file():
    recs = _records()
    hits = retrieve_evidence(recs, {"target": "database-service"}, context=1)
    assert len(hits) == 1 and hits[0]["source_file"] == "database-service.log"

    ctx = retrieve_evidence(recs, {"target": "payment-service", "keywords": ["acquisition failed"]}, context=1)
    assert [r["line_number"] for r in ctx] == [1, 2, 3]


def test_filename_does_not_override_conflicting_valid_service():
    rec = {
        "source_file": "payment-service.log",
        "line_number": 5,
        "service": "auth-service",
        "timestamp": "2026-12-16T10:00:00",
        "raw": "INFO auth-service hello",
    }
    assert retrieve_evidence([rec], {"target": "payment-service"}, context=0) == []
    assert len(retrieve_evidence([rec], {"target": "payment-service.log"}, context=0)) == 1
