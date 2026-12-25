"""Unit tests for cli module."""

from pathlib import Path
from unittest.mock import patch

import pytest  # noqa: F401

from ai_organizer.cli import (
    apply_saved_plan_flow,
    load_plan_from_json,
    load_plan_from_xlsx,
    scan_and_plan_flow,
    undo_operation_flow,
)


def test_load_plan_from_json(tmp_path: Path):
    json_path = tmp_path / "plan_test.json"
    data = {
        "target_directory": str(tmp_path),
        "plan": {
            "test.pdf": {
                "target_folder": "01_Proekty_Osnastka/A01",
                "reason": "Specification",
                "suggested_rename": "",
            }
        },
    }
    json_path.write_text(str(data).replace("'", '"'), encoding="utf-8")

    plan = load_plan_from_json(json_path)
    assert "test.pdf" in plan
    assert plan["test.pdf"]["target_folder"] == "01_Proekty_Osnastka/A01"


def test_load_plan_from_xlsx(tmp_path: Path):
    from openpyxl import Workbook

    xlsx_path = tmp_path / "plan_test.xlsx"
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.append(["Original Filename", "Target Folder", "Reason", "Suggested Rename"])
    ws.append(["drawing.step", "02_CAD_i_Chertezhi", "CAD model", "drawing_v2.step"])
    wb.save(xlsx_path)

    plan = load_plan_from_xlsx(xlsx_path)
    assert "drawing.step" in plan
    assert plan["drawing.step"]["target_folder"] == "02_CAD_i_Chertezhi"
    assert plan["drawing.step"]["suggested_rename"] == "drawing_v2.step"


@patch("ai_organizer.cli.Prompt.ask", return_value="1")
@patch("ai_organizer.cli.Confirm.ask", return_value=True)
@patch("ai_organizer.cli.generate_plan")
@patch("ai_organizer.cli.save_preview_files")
@patch("ai_organizer.cli.execute_plan")
def test_scan_and_plan_flow(
    mock_execute,
    mock_save_preview,
    mock_generate,
    mock_confirm,
    mock_prompt,
    tmp_path: Path,
):
    f = tmp_path / "sample.pdf"
    f.write_text("sample content", encoding="utf-8")

    mock_generate.return_value = (
        {
            "sample.pdf": {
                "target_folder": "04_Python_i_Ucheba",
                "reason": "test",
                "suggested_rename": "",
            }
        },
        100,
    )
    json_path = tmp_path / "plan_mock.json"
    json_path.write_text(
        '{"plan": {"sample.pdf": {"target_folder": "04_Python_i_Ucheba", "reason": "test", "suggested_rename": ""}}}',
        encoding="utf-8",
    )
    xlsx_path = tmp_path / "plan_mock.xlsx"
    csv_path = tmp_path / "plan_mock.csv"
    mock_save_preview.return_value = (json_path, xlsx_path, csv_path)

    scan_and_plan_flow(target_dir=tmp_path)
    mock_generate.assert_called_once()
    mock_execute.assert_called_once()


@patch("ai_organizer.cli.Prompt.ask", return_value="1")
@patch("ai_organizer.cli.Confirm.ask", return_value=True)
@patch("ai_organizer.cli.PROJECT_DATA_DIR")
@patch("ai_organizer.cli.execute_plan")
def test_apply_saved_plan_flow(mock_execute, mock_project_data_dir, mock_confirm, mock_prompt, tmp_path: Path):
    mock_project_data_dir.exists.return_value = True
    plan_file = tmp_path / "plan_2026-01-01_00-00-00.json"
    plan_data = {
        "target_directory": str(tmp_path),
        "plan": {
            "test.txt": {
                "target_folder": "05_Lichnoe_i_Dokymenty",
                "reason": "Doc",
                "suggested_rename": "",
            }
        },
    }
    plan_file.write_text(str(plan_data).replace("'", '"'), encoding="utf-8")
    mock_project_data_dir.glob.return_value = [plan_file]

    apply_saved_plan_flow()
    mock_execute.assert_called_once()


@patch("ai_organizer.cli.Prompt.ask", return_value="1")
@patch("ai_organizer.cli.PROJECT_DATA_DIR")
@patch("ai_organizer.cli.undo_operation")
def test_undo_operation_flow(mock_undo_op, mock_project_data_dir, mock_prompt, tmp_path: Path):
    mock_project_data_dir.exists.return_value = True
    undo_file = tmp_path / "undo_2026-01-01_00-00-00.json"
    undo_file.write_text("{}", encoding="utf-8")
    mock_project_data_dir.glob.return_value = [undo_file]

    undo_operation_flow()
    mock_undo_op.assert_called_once_with(undo_file)
