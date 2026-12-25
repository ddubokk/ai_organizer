"""Unit tests for FastAPI web interface module."""

from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from ai_organizer.web import app, run

client = TestClient(app)


def test_index() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "<html" in response.text.lower()


def test_api_scan_invalid_dir() -> None:
    response = client.post("/api/scan", json={"target_dir": "nonexistent_dir_12345"})
    assert response.status_code == 400
    data = response.json()
    assert "error" in data


def test_api_scan_success(tmp_path: Path) -> None:
    f = tmp_path / "test_doc.pdf"
    f.write_bytes(b"dummy pdf content")

    mock_plan = {
        "test_doc.pdf": {
            "target_folder": "01_Proekty_Osnastka/A01",
            "reason": "Test reason",
            "suggested_rename": "A01_Doc.pdf",
        }
    }

    with patch("ai_organizer.web.generate_plan", return_value=(mock_plan, 100)), patch(
        "ai_organizer.web.PROJECT_DATA_DIR", tmp_path
    ):
        response = client.post("/api/scan", json={"target_dir": str(tmp_path)})
        assert response.status_code == 200
        data = response.json()
        assert "plan" in data
        assert "statistics" in data
        assert data["total_files"] == 1
        assert data["tokens_used"] == 100
        assert "01_Proekty_Osnastka/A01" in data["statistics"]


def test_api_execute_and_undo(tmp_path: Path) -> None:
    f = tmp_path / "file_to_sort.txt"
    f.write_text("some content", encoding="utf-8")

    plan = {
        "file_to_sort.txt": {
            "target_folder": "01_Proekty_Osnastka/A01",
            "reason": "sorting",
            "suggested_rename": "",
        }
    }

    with patch("ai_organizer.web.PROJECT_DATA_DIR", tmp_path), patch(
        "ai_organizer.executor.PROJECT_DATA_DIR", tmp_path
    ):
        # Execute plan
        res_exec = client.post(
            "/api/execute",
            json={
                "target_dir": str(tmp_path),
                "plan": plan,
                "apply_renames": False,
            },
        )
        assert res_exec.status_code == 200
        exec_data = res_exec.json()
        assert exec_data["status"] == "success"
        undo_file = exec_data["undo_file"]

        moved = tmp_path / "01_Proekty_Osnastka" / "A01" / "file_to_sort.txt"
        assert moved.exists()

        # Undo operation
        res_undo = client.post("/api/undo", json={"undo_file": undo_file})
        assert res_undo.status_code == 200
        undo_data = res_undo.json()
        assert undo_data["status"] == "success"
        assert undo_data["restored_count"] == 1
        assert f.exists()


def test_api_history(tmp_path: Path) -> None:
    with patch("ai_organizer.web.PROJECT_DATA_DIR", tmp_path), patch("ai_organizer.web.LOGS_DIR", tmp_path):
        log_file = tmp_path / "ai_organizer.log"
        log_file.write_text("2026-12-25 | INFO | test log line\n", encoding="utf-8")

        response = client.get("/api/history")
        assert response.status_code == 200
        data = response.json()
        assert "plans" in data
        assert "undos" in data
        assert "logs" in data
        assert len(data["logs"]) == 1
        assert "test log line" in data["logs"][0]


def test_run_function() -> None:
    with patch("uvicorn.run") as mock_uvicorn:
        run()
        mock_uvicorn.assert_called_once()
