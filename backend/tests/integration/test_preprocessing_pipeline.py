from pathlib import Path

from app.log_processing.pipeline import run_preprocessing


def test_mixed_format_preprocessing_pipeline(tmp_path: Path):
    plain = tmp_path / "payment-service.log"
    plain.write_text(
        "2026-12-16 10:07:04 ERROR payment-service DB acquisition failed request_id=PAY-1003\n"
        "2026-12-16 10:07:05 ERROR payment-service DB acquisition failed request_id=PAY-1004\n",
        encoding="utf-8",
    )
    py_log = tmp_path / "worker.log"
    py_log.write_text(
        "2026-12-16 10:07:06,123 - billing.worker - ERROR - Worker crashed\n"
        "Traceback (most recent call last):\n"
        "  File \"worker.py\", line 10, in run\n"
        "RuntimeError: boom\n",
        encoding="utf-8",
    )
    java_log = tmp_path / "gateway.log"
    java_log.write_text(
        "2026-12-16 10:07:07.100 ERROR 123 --- [http-8080-1] c.e.Gateway : Upstream 503\n"
        "\tat com.example.Gateway.handle(Gateway.java:42)\n",
        encoding="utf-8",
    )
    json_log = tmp_path / "auth.jsonl"
    json_log.write_text(
        '{"timestamp":"2026-12-16T10:07:08Z","level":"ERROR","service":"auth-service","message":"Invalid token"}\n',
        encoding="utf-8",
    )
    unknown_log = tmp_path / "notes.txt"
    unknown_log.write_text("unstructured debug note\n", encoding="utf-8")

    res = run_preprocessing([plain, py_log, java_log, json_log, unknown_log], investigation_id="inv-int")
    assert len(res["records"]) == 6
    assert res["statistics"]["error_count"] == 5
    assert res["file_metadata"]["payment-service.log"]["detected_format"] == "plain_text"
    assert res["file_metadata"]["worker.log"]["detected_format"] == "python_log"
    assert res["file_metadata"]["gateway.log"]["detected_format"] == "java_log"
    assert res["file_metadata"]["auth.jsonl"]["detected_format"] == "jsonl"
    assert res["file_metadata"]["notes.txt"]["ambiguous"] is True

    grp = next(g for g in res["groups"] if g["service"] == "payment-service")
    assert grp["occurrences"] == 2
    assert [r["line_number"] for r in grp["references"]] == [1, 2]
