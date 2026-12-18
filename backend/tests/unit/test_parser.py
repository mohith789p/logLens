from app.log_processing.parsers.registry import detect_file_format, parse_file_lines, parse_line


def test_plain_text_service_extraction_for_all_services():
    p = parse_line(
        "2026-12-16 10:07:04 ERROR payment-service Database connection acquisition failed request_id=PAY-1003",
        "payment-service.log",
        10,
    )
    assert p["service"] == "payment-service"
    assert p["severity"] == "ERROR"
    assert p["request_id"] == "PAY-1003"
    assert p["message"] == "Database connection acquisition failed"
    assert p["source_file"] == "payment-service.log" and p["line_number"] == 10

    a = parse_line(
        "2026-12-16 10:06:55 INFO auth-service Payment service token validation requested request_id=PAY-1003",
        "auth-service.log",
        4,
    )
    assert a["service"] == "auth-service" and a["severity"] == "INFO"

    d = parse_line(
        "2026-12-16 10:07:02 ERROR database-service Connection pool exhausted active=20 max=20",
        "database-service.log",
        7,
    )
    assert d["service"] == "database-service" and d["severity"] == "ERROR"


def test_message_keywords_not_misclassified_as_service():
    rec = parse_line(
        "2026-12-16 10:07:04 ERROR payment-service The service database payment failed unexpectedly",
        "payment-service.log",
        1,
    )
    assert rec["service"] == "payment-service"
    assert rec["message"] == "The service database payment failed unexpectedly"

    no_svc = parse_line(
        "2026-12-16 10:07:04 ERROR Connection to service database payment failed",
        "app.log",
        2,
    )
    assert no_svc["service"] is None
    assert no_svc["metadata_origin"]["service"] == "none"


def test_explicit_kv_and_bracket_service_formats():
    kv = parse_line("2026-12-16 10:00:00 ERROR service=orders Order failed", "o.log", 1)
    assert kv["service"] == "orders" and kv["metadata_origin"]["service"] == "explicit_kv"

    br = parse_line("2026-12-16 10:00:00 WARN [billing] Retry scheduled", "b.log", 2)
    assert br["service"] == "billing" and br["metadata_origin"]["service"] == "bracket"


def test_jsonl_python_java_multiline_and_ambiguous():
    py_lines = [
        "2026-12-16 10:07:04,123 - billing.worker - ERROR - Job failed request_id=PAY-2001",
        "Traceback (most recent call last):",
        '  File "/app/worker.py", line 42, in run',
        '    raise RuntimeError("boom")',
        "RuntimeError: boom",
    ]
    py_recs, py_det = parse_file_lines(py_lines, "worker.log")
    assert py_det.format_name == "python_log"
    assert len(py_recs) == 1
    assert py_recs[0]["line_number"] == 1 and py_recs[0]["end_line_number"] == 5
    assert py_recs[0]["service"] == "billing"
    assert "RuntimeError: boom" in py_recs[0]["raw"]

    java_lines = [
        "2026-12-16 10:07:05.456 ERROR 12345 --- [nio-8080-exec-1] c.e.p.PaymentController : Timeout",
        "\tat com.example.PaymentController.pay(PaymentController.java:88)",
        "Caused by: java.sql.SQLException: Pool empty",
    ]
    java_recs, java_det = parse_file_lines(java_lines, "gateway.log")
    assert java_det.format_name == "java_log"
    assert len(java_recs) == 1 and java_recs[0]["end_line_number"] == 3
    assert java_recs[0]["service"] == "PaymentController"

    json_rec = parse_line(
        '{"timestamp":"2026-12-16T10:00:00Z","level":"ERROR","service":"auth-service","message":"Bad token"}',
        "events.jsonl",
        1,
    )
    assert json_rec["log_format"] == "jsonl" and json_rec["service"] == "auth-service"

    amb_recs, amb_det = parse_file_lines(["unstructured text", "another line"], "raw.txt")
    assert amb_det.ambiguous is True
    assert len(amb_recs) == 2 and amb_recs[0]["parse_status"] == "unparsed"
    assert detect_file_format([], "empty.txt").ambiguous is True
