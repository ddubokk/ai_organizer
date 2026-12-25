"""Engineering rules, SHA-256 duplicate detection, and CAD assembly grouping."""

from hashlib import sha256
from pathlib import Path
from typing import Dict, List, Tuple


def compute_file_hash(file_path: Path) -> str:
    """Compute SHA-256 hash of a file."""
    hasher = sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(8192):
            hasher.update(chunk)
    return hasher.hexdigest()


def detect_duplicates(files: List[Path]) -> Tuple[List[Path], Dict[Path, Path]]:
    """Detect duplicate files using SHA-256.

    Returns:
        unique_files: List of unique files to process.
        duplicates_map: Mapping from duplicate file path to its original (first seen) path.
    """
    seen_hashes: Dict[str, Path] = {}
    unique_files: List[Path] = []
    duplicates_map: Dict[Path, Path] = {}

    for f in files:
        if not f.exists() or not f.is_file():
            continue
        try:
            h = compute_file_hash(f)
            if h in seen_hashes:
                duplicates_map[f] = seen_hashes[h]
            else:
                seen_hashes[h] = f
                unique_files.append(f)
        except Exception:
            # If hashing fails, treat as unique to avoid losing it
            unique_files.append(f)

    return unique_files, duplicates_map


def extract_cad_group_and_project(filename: str) -> Tuple[str | None, str | None]:
    """Identify if a file belongs to a CAD assembly or project subfolder.

    Examples:
        - A01-Mold.prt -> project "A01", folder "01_Proekty_Osnastka/A01"
        - [Лист в Навигатор сборки - A01-Mold.prt]Лист1 -> project "A01", folder "01_Proekty_Osnastka/A01"
        - G704_Assembly.step -> project "G704", folder "01_Proekty_Osnastka/G704"
    """
    name_lower = filename.lower()

    # Common project prefixes/codes in this domain
    known_projects = [
        "a01",
        "g704",
        "g702",
        "g703",
        "jx65",
        "jx67",
        "b06",
        "g407",
        "lk900",
        "dcc900",
        "yizumi",
        "wuhu",
    ]

    proj_code = None
    for p in known_projects:
        if p in name_lower:
            proj_code = p.upper()
            break

    # If assembly or mold indicators are present along with project code
    cad_indicators = {"_asm", "_mold", "assembly", "sbor", "mold", "matrix", "punches"}
    is_cad_assembly = any(ind in name_lower for ind in cad_indicators) or "[" in filename or "]" in filename

    if proj_code and is_cad_assembly:
        return proj_code, f"01_Proekty_Osnastka/{proj_code}"

    if proj_code:
        return proj_code, f"01_Proekty_Osnastka/{proj_code}"

    return None, None
