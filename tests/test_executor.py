"""Unit tests for executor module (movement, collision resolution, undo)."""

from pathlib import Path

from ai_organizer.executor import execute_plan, resolve_name_collision, undo_operation


def test_resolve_name_collision(tmp_path: Path):
    target = tmp_path / "sub"
    target.mkdir()
    f = target / "test.txt"
    f.write_text("exists", encoding="utf-8")

    resolved = resolve_name_collision(target, "test.txt")
    assert resolved.name == "test_v2.txt"


def test_execute_plan_and_undo(tmp_path: Path):
    f1 = tmp_path / "file1.txt"
    f1.write_text("hello 1", encoding="utf-8")

    plan = {
        "file1.txt": {
            "target_folder": "01_Proekty_Osnastka/A01",
            "reason": "Test file",
            "suggested_rename": "",
        }
    }

    undo_log = execute_plan(tmp_path, plan)
    assert undo_log.exists()

    moved_file = tmp_path / "01_Proekty_Osnastka" / "A01" / "file1.txt"
    assert moved_file.exists()
    assert not f1.exists()

    # Test undo
    restored_count = undo_operation(undo_log)
    assert restored_count == 1
    assert f1.exists()
    assert not moved_file.exists()
