"""FastAPI backend web interface module for AI Organizer."""

from pathlib import Path
from typing import Any, Dict, Optional

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from ai_organizer.executor import execute_plan, undo_operation
from ai_organizer.extractor import extract_context, is_uninformative_name
from ai_organizer.logger import LOGS_DIR, get_logger
from ai_organizer.planner import PROJECT_DATA_DIR, generate_plan, save_preview_files
from ai_organizer.rules import detect_duplicates, extract_cad_group_and_project

logger = get_logger(__name__)
app = FastAPI(title="AI Organizer Web")
BASE_DIR = Path(__file__).resolve().parent
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


class ScanRequest(BaseModel):
    target_dir: str


class ExecuteRequest(BaseModel):
    target_dir: str
    plan: Dict[str, Dict[str, Any]]
    apply_renames: bool = False


class UndoRequest(BaseModel):
    undo_file: Optional[str] = None


def is_safe_target_dir(target_dir: Path) -> bool:
    """Check if target directory is safe (not root and not a system directory)."""
    resolved = target_dir.resolve()
    if resolved.parent == resolved:
        return False
    forbidden = {
        "windows",
        "program files",
        "program files (x86)",
        "programdata",
        "system32",
    }
    for part in resolved.parts:
        if part.lower() in forbidden:
            return False
    return True


@app.get("/", response_class=HTMLResponse)
def index(request: Request) -> Any:
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/api/scan")
def api_scan(payload: ScanRequest) -> Any:
    target_dir = Path(payload.target_dir).resolve()
    if not target_dir.exists() or not target_dir.is_dir():
        return JSONResponse(status_code=400, content={"error": f"Directory not found: {target_dir}"})
    if not is_safe_target_dir(target_dir):
        return JSONResponse(status_code=400, content={"error": f"Unsafe target directory: {target_dir}"})
    logger.info(f"Starting scan for directory: {target_dir}")
    try:
        files = [f for f in target_dir.iterdir() if f.is_file() and not f.name.startswith(".")]
        _, duplicates_map = detect_duplicates(files)
        unique_files = [f for f in files if f not in duplicates_map]
        cad_groups = set()
        for f in files:
            proj, _ = extract_cad_group_and_project(f.name)
            if proj:
                cad_groups.add(proj)

        f_ctx = []
        for f in unique_files:
            proj, folder = extract_cad_group_and_project(f.name)
            ctx = extract_context(f) if is_uninformative_name(f.name) else ""
            if folder:
                ctx = f"[CAD Project: {proj}, Folder: {folder}]\n{ctx}"
            f_ctx.append({"filename": f.name, "context": ctx})
        plan, tokens = generate_plan(f_ctx)
        for dup_path, orig_path in duplicates_map.items():
            plan[dup_path.name] = {
                "target_folder": "del/duplicates",
                "reason": "Полный дубликат (SHA-256)",
                "suggested_rename": "",
            }
        json_path, xlsx_path, csv_path = save_preview_files(target_dir, plan, tokens)
        folder_stats: Dict[str, Dict[str, Any]] = {}
        total_files = 0
        total_size = 0
        for fname, info in plan.items():
            folder = info.get("target_folder", "07_Prochee")
            if folder not in folder_stats:
                folder_stats[folder] = {"count": 0, "size_bytes": 0}
            folder_stats[folder]["count"] += 1
            total_files += 1
            fp = target_dir / fname
            if fp.exists() and fp.is_file():
                sz = fp.stat().st_size
                folder_stats[folder]["size_bytes"] += sz
                total_size += sz
        formatted = {
            k: {
                "count": v["count"],
                "size_mb": round(v["size_bytes"] / (1024 * 1024), 2),
            }
            for k, v in folder_stats.items()
        }
        logger.info(
            f"Scan completed for {target_dir}: total_files={len(files)}, "
            f"duplicates={len(duplicates_map)}, cad_groups={len(cad_groups)}, "
            f"tokens_used={tokens}"
        )
        return {
            "plan": plan,
            "statistics": formatted,
            "total_files": total_files,
            "total_size_mb": round(total_size / (1024 * 1024), 2),
            "tokens_used": tokens,
            "preview_files": {
                "json": str(json_path),
                "xlsx": str(xlsx_path),
                "csv": str(csv_path),
            },
        }
    except Exception as e:
        logger.error(f"Error during API scan: {e}")
        return JSONResponse(status_code=502, content={"error": str(e)})


@app.post("/api/execute")
def api_execute(payload: ExecuteRequest) -> Any:
    target_dir = Path(payload.target_dir).resolve()
    if not target_dir.exists() or not target_dir.is_dir():
        return JSONResponse(status_code=400, content={"error": f"Directory not found: {target_dir}"})
    if not is_safe_target_dir(target_dir):
        return JSONResponse(status_code=400, content={"error": f"Unsafe target directory: {target_dir}"})
    try:
        undo_file = execute_plan(target_dir, payload.plan, apply_renames=payload.apply_renames)
        return {"status": "success", "undo_file": str(undo_file)}
    except Exception as e:
        logger.error(f"Error executing plan via API: {e}")
        return JSONResponse(status_code=502, content={"error": str(e)})


@app.post("/api/undo")
def api_undo(payload: UndoRequest) -> Any:
    try:
        if payload.undo_file:
            undo_path = Path(payload.undo_file)
            if not undo_path.is_absolute():
                undo_path = PROJECT_DATA_DIR / undo_path
            undo_path = undo_path.resolve()
            if (
                not undo_path.name.startswith("undo_")
                or not undo_path.name.endswith(".json")
                or not undo_path.is_relative_to(PROJECT_DATA_DIR.resolve())
            ):
                return JSONResponse(status_code=400, content={"error": "Invalid undo file"})
        else:
            undo_path = None
        restored = undo_operation(undo_path)
        return {"status": "success", "restored_count": restored}
    except Exception as e:
        logger.error(f"Error undo via API: {e}")
        return JSONResponse(status_code=502, content={"error": str(e)})


@app.get("/api/history")
def api_history() -> Any:
    plans = sorted([str(p.name) for p in PROJECT_DATA_DIR.glob("plan_*.json")]) if PROJECT_DATA_DIR.exists() else []
    undos = sorted([str(u.name) for u in PROJECT_DATA_DIR.glob("undo_*.json")]) if PROJECT_DATA_DIR.exists() else []
    log_lines = []
    log_file = LOGS_DIR / "ai_organizer.log"
    if log_file.exists():
        try:
            with open(log_file, "r", encoding="utf-8") as f:
                log_lines = [line.strip() for line in f.readlines()[-50:]]
        except Exception:
            pass
    return {"plans": plans, "undos": undos, "logs": log_lines}


def run() -> None:
    uvicorn.run("ai_organizer.web:app", host="127.0.0.1", port=8000, reload=False)


if __name__ == "__main__":
    run()
