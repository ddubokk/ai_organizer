"""Unit tests for planner module."""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from ai_organizer.planner import FilePlanItem, ask_gemini_batch, generate_plan, save_preview_files


def test_ask_gemini_batch_success(monkeypatch):
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.text = json.dumps(
        {
            "items": [
                {
                    "filename": "test.pdf",
                    "target_folder": "01_Proekty_Osnastka/A01",
                    "reason": "Test reason",
                    "suggested_rename": "test_renamed.pdf",
                }
            ]
        }
    )
    mock_response.usage_metadata.total_token_count = 150
    mock_client.models.generate_content.return_value = mock_response

    with patch("ai_organizer.planner.genai.Client", return_value=mock_client):
        items, tokens = ask_gemini_batch([{"filename": "test.pdf", "context": "some context"}])
        assert len(items) == 1
        assert items[0].filename == "test.pdf"
        assert items[0].target_folder == "01_Proekty_Osnastka/A01"
        assert tokens == 150


def test_ask_gemini_batch_empty_response(monkeypatch):
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.text = ""
    mock_client.models.generate_content.return_value = mock_response

    with patch("ai_organizer.planner.genai.Client", return_value=mock_client):
        with pytest.raises(RuntimeError, match="Gemini returned empty response"):
            ask_gemini_batch([{"filename": "test.pdf", "context": ""}])


def test_ask_gemini_batch_parse_error(monkeypatch):
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.text = "invalid json"
    mock_client.models.generate_content.return_value = mock_response

    with patch("ai_organizer.planner.genai.Client", return_value=mock_client):
        with pytest.raises(RuntimeError, match="Failed to parse Gemini structured response"):
            ask_gemini_batch([{"filename": "test.pdf", "context": ""}])


def test_generate_plan_batching():
    files = [
        {"filename": "file1.pdf", "context": "ctx1"},
        {"filename": "file2.pdf", "context": "ctx2"},
        {"filename": "file3.pdf", "context": "ctx3"},
    ]

    def mock_ask(batch):
        items = [
            FilePlanItem(
                filename=f["filename"],
                target_folder="04_Python_i_Ucheba",
                reason="reason",
                suggested_rename=None,
            )
            for f in batch
        ]
        return items, 50

    with patch("ai_organizer.planner.ask_gemini_batch", side_effect=mock_ask):
        plan, total_tokens = generate_plan(files, batch_size=2)
        assert len(plan) == 3
        assert total_tokens == 100
        assert "file1.pdf" in plan
        assert plan["file1.pdf"]["target_folder"] == "04_Python_i_Ucheba"


def test_save_preview_files(tmp_path: Path):
    plan = {
        "doc.pdf": {
            "target_folder": "01_Proekty_Osnastka/A01",
            "reason": "Mold spec",
            "suggested_rename": "A01_Spec.pdf",
        }
    }
    tokens = 250

    with patch("ai_organizer.planner.PROJECT_DATA_DIR", tmp_path):
        json_path, xlsx_path, csv_path = save_preview_files(tmp_path, plan, tokens)
        assert json_path.exists()
        assert xlsx_path.exists()
        assert csv_path.exists()

        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            assert data["total_files"] == 1
            assert data["tokens_used"] == 250
            assert "doc.pdf" in data["plan"]


def test_ask_gemini_batch_fallback_on_server_error(monkeypatch):
    from google.genai.errors import ServerError

    mock_client = MagicMock()

    mock_response = MagicMock()
    mock_response.text = json.dumps(
        {
            "items": [
                {
                    "filename": "test.pdf",
                    "target_folder": "01_Proekty_Osnastka/A01",
                    "reason": "Fallback reason",
                    "suggested_rename": None,
                }
            ]
        }
    )
    mock_response.usage_metadata.total_token_count = 100

    side_effects = [
        ServerError("503 Service Unavailable", response_json={}),
        ServerError("503 Service Unavailable", response_json={}),
        ServerError("503 Service Unavailable", response_json={}),
        mock_response,
    ]
    mock_client.models.generate_content.side_effect = side_effects

    with patch("ai_organizer.planner.genai.Client", return_value=mock_client), patch(
        "time.sleep", return_value=None
    ) as mock_sleep:
        items, tokens = ask_gemini_batch([{"filename": "test.pdf", "context": "some context"}])
        assert len(items) == 1
        assert items[0].target_folder == "01_Proekty_Osnastka/A01"
        assert tokens == 100
        assert mock_sleep.call_count == 2
