"""Unit tests for rules module (SHA-256 duplicates and CAD grouping)."""

from pathlib import Path

from ai_organizer.rules import compute_file_hash, detect_duplicates, extract_cad_group_and_project


def test_compute_file_hash(tmp_path: Path):
    f1 = tmp_path / "file1.txt"
    f1.write_text("content ABC", encoding="utf-8")
    h1 = compute_file_hash(f1)

    f2 = tmp_path / "file2.txt"
    f2.write_text("content ABC", encoding="utf-8")
    h2 = compute_file_hash(f2)

    assert h1 == h2
    assert len(h1) == 64


def test_detect_duplicates(tmp_path: Path):
    f1 = tmp_path / "orig.txt"
    f1.write_text("duplicate content", encoding="utf-8")

    f2 = tmp_path / "dup1.txt"
    f2.write_text("duplicate content", encoding="utf-8")

    f3 = tmp_path / "unique.txt"
    f3.write_text("unique content", encoding="utf-8")

    unique, dup_map = detect_duplicates([f1, f2, f3])

    assert f3 in unique
    assert (f1 in unique and f2 in dup_map) or (f2 in unique and f1 in dup_map)
    assert len(dup_map) == 1


def test_extract_cad_group_and_project():
    proj, folder = extract_cad_group_and_project("A01-Mold.prt")
    assert proj == "A01"
    assert folder == "01_Proekty_Osnastka/A01"

    proj2, folder2 = extract_cad_group_and_project("[Лист в Навигатор сборки - A01-Mold.prt]Лист1")
    assert proj2 == "A01"
    assert folder2 == "01_Proekty_Osnastka/A01"

    proj3, folder3 = extract_cad_group_and_project("G704_Assembly.step")
    assert proj3 == "G704"
    assert folder3 == "01_Proekty_Osnastka/G704"

    proj4, folder4 = extract_cad_group_and_project("random_file.txt")
    assert proj4 is None
    assert folder4 is None
