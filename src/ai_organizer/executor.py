"""Transactional file movement, rename handling, and undo management."""

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List

from ai_organizer.logger import get_logger

logger = get_logger(__name__)

PROJECT_DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"


def resolve_name_collision(destination_dir: Path, filename: str) -> Path:
    """Resolve file name conflicts by appending _v2, _v3, etc. before suffix."""
    dest_path = destination_dir / filename
    if not dest_path.exists():
        return dest_path

    stem = dest_path.stem
    suffix = dest_path.suffix
    counter = 2

    while True:
        new_filename = f"{stem}_v{counter}{suffix}"
        new_path = destination_dir / new_filename
        if not new_path.exists():
            return new_path
        counter += 1


def execute_plan(
    target_dir: Path,
    plan: Dict[str, Dict[str, str]],
    duplicates_map: Dict[Path, Path] | None = None,
    apply_renames: bool = False,
) -> Path:
    """Execute file movement according to plan, handling renames and duplicates, and save undo log."""
    PROJECT_DATA_DIR.mkdir(exist_ok=True, parents=True)
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    undo_file = PROJECT_DATA_DIR / f"undo_{timestamp}.json"
    undo_last = PROJECT_DATA_DIR / "undo_last.json"

    undo_records: List[Dict[str, str]] = []
    logger.info(f"Executing plan for directory: {target_dir} with {len(plan)} items.")

    try:
        # 1. Handle duplicates if provided
        if duplicates_map:
            duplicates_dir = target_dir / "del" / "duplicates"
            duplicates_dir.mkdir(parents=True, exist_ok=True)
            for dup_path, orig_path in duplicates_map.items():
                if dup_path.exists() and dup_path.is_file():
                    dest_dup = resolve_name_collision(duplicates_dir, dup_path.name)
                    dup_path.rename(dest_dup)
                    logger.info(f"Moved duplicate file {dup_path.name} to duplicates dir.")
                    undo_records.append(
                        {
                            "from": str(dest_dup),
                            "to": str(dup_path),
                            "original": str(orig_path),
                        }
                    )

        # 2. Execute plan for unique files
        for filename, info in plan.items():
            src = target_dir / filename
            if not src.exists() or not src.is_file():
                continue

            folder = info["target_folder"]
            suggested_rename = info.get("suggested_rename", "").strip() if apply_renames else ""
            raw_final_filename = suggested_rename if suggested_rename else filename
            final_filename = Path(raw_final_filename).name

            dst_dir = target_dir / folder
            if not dst_dir.resolve().is_relative_to(target_dir.resolve()):
                raise ValueError("Path traversal detected")

            dst_dir.mkdir(parents=True, exist_ok=True)

            dest_path = resolve_name_collision(dst_dir, final_filename)
            if not dest_path.resolve().is_relative_to(target_dir.resolve()):
                raise ValueError("Path traversal detected")

            src.rename(dest_path)
            logger.info(f"Moved file {filename} to folder {folder} as {dest_path.name}.")

            undo_records.append(
                {
                    "from": str(dest_path),
                    "to": str(target_dir / filename),
                }
            )

        # Save undo records
        payload = {
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "target_directory": str(target_dir),
            "records": undo_records,
        }

        with open(undo_file, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

        with open(undo_last, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

        logger.info(f"Plan executed successfully. Undo log saved to {undo_file.name}")
        return undo_file
    except Exception as e:
        logger.error(f"Error executing plan: {e}")
        raise


def undo_operation(undo_file_path: Path | None = None) -> int:
    """Rollback file movement using undo log and clean up empty parent directories."""
    if undo_file_path is None:
        undo_file_path = PROJECT_DATA_DIR / "undo_last.json"

    if not undo_file_path.exists():
        logger.warning(f"Undo log not found: {undo_file_path}")
        return 0

    logger.info(f"Starting undo operation using log: {undo_file_path.name}")
    try:
        with open(undo_file_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        records = data.get("records", [])
        target_directory = Path(data.get("target_directory", "")) if data.get("target_directory") else None
        restored = 0
        moved_dirs = set()

        for item in records:
            src = Path(item["from"])
            dst = Path(item["to"])
            if target_directory:
                if not src.resolve().is_relative_to(target_directory.resolve()) or not dst.resolve().is_relative_to(
                    target_directory.resolve()
                ):
                    raise ValueError("Path traversal detected")
            parent_dir = src.parent
            if src.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                if dst.exists():
                    dst = resolve_name_collision(dst.parent, dst.name)
                src.rename(dst)
                restored += 1
                moved_dirs.add(parent_dir)

        # Clean up empty directories upwards
        for d in sorted(moved_dirs, key=lambda p: len(p.parts), reverse=True):
            curr = d
            while curr.exists() and curr.is_dir():
                if target_directory and curr.resolve() == target_directory.resolve():
                    break
                try:
                    if not any(curr.iterdir()):
                        curr.rmdir()
                        curr = curr.parent
                    else:
                        break
                except Exception:
                    break

        # Remove undo log after successful rollback
        if undo_file_path.exists():
            undo_file_path.unlink()

        last_link = PROJECT_DATA_DIR / "undo_last.json"
        if last_link.exists() and last_link.resolve() == undo_file_path.resolve():
            last_link.unlink()

        logger.info(f"Undo completed successfully. Restored {restored} files.")
        return restored
    except Exception as e:
        logger.error(f"Error during undo operation: {e}")
        raise
