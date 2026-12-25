"""CLI module using Rich and Watchdog for AI Organizer."""

import csv
import json
import time
from pathlib import Path
from typing import Any, Dict

from dotenv import load_dotenv
from openpyxl import load_workbook
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.prompt import Confirm, Prompt
from rich.table import Table
from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

from ai_organizer.executor import execute_plan, undo_operation
from ai_organizer.extractor import extract_context, is_uninformative_name
from ai_organizer.logger import get_logger
from ai_organizer.planner import PROJECT_DATA_DIR, generate_plan, save_preview_files
from ai_organizer.rules import detect_duplicates, extract_cad_group_and_project

load_dotenv()

console = Console()
logger = get_logger(__name__)


def load_plan_from_json(json_path: Path) -> Dict[str, Dict[str, Any]]:
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data.get("plan", data)


def load_plan_from_xlsx(xlsx_path: Path) -> Dict[str, Dict[str, Any]]:
    wb = load_workbook(xlsx_path)
    ws = wb.active
    plan: Dict[str, Dict[str, Any]] = {}
    if not ws:
        return plan
    for row in ws.iter_rows(min_row=2, values_only=True):
        if row and row[0]:
            plan[str(row[0])] = {
                "target_folder": str(row[1] or "07_Prochee"),
                "reason": str(row[2] or ""),
                "suggested_rename": str(row[3] or ""),
            }
    return plan


def scan_and_plan_flow(target_dir: Path | None = None) -> None:
    if not target_dir:
        target_dir = Path(Prompt.ask("Папка", default=".")).resolve()
    if not target_dir.exists():
        return
    files = [f for f in target_dir.iterdir() if f.is_file() and not f.name.startswith(".")]
    if not files:
        return
    _, duplicates_map = detect_duplicates(files)
    unique_files = [f for f in files if f not in duplicates_map]
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as p:
        task = p.add_task("Генерация плана...", total=len(unique_files))
        f_ctx = []
        for f in unique_files:
            proj, folder = extract_cad_group_and_project(f.name)
            ctx = extract_context(f) if is_uninformative_name(f.name) else ""
            if folder:
                ctx = f"[CAD Project: {proj}, Folder: {folder}]\n{ctx}"
            f_ctx.append({"filename": f.name, "context": ctx})
            p.advance(task)
        try:
            plan, tokens = generate_plan(f_ctx)
        except Exception as e:
            logger.error(f"Error during plan generation in CLI: {e}")
            console.print(
                Panel(
                    f"[red]Ошибка при генерации плана:[/red] {e}",
                    title="Ошибка",
                )
            )
            return
        j_path, x_path, c_path = save_preview_files(target_dir, plan, tokens)
    console.print(
        Panel(
            f"[green]План создан![/green]\nJSON: {j_path}\nExcel: {x_path}\nCSV: {c_path}",
            title="Результат",
        )
    )

    table = Table(title="Сводка плана сортировки")
    table.add_column("Папка", style="cyan")
    table.add_column("Кол-во файлов", justify="right", style="magenta")
    table.add_column("Размер МБ", justify="right", style="green")
    table.add_column("Токены", justify="right", style="yellow")

    folder_stats: Dict[str, Dict[str, Any]] = {}
    total_files_count = 0
    total_size_bytes = 0

    for fname, info in plan.items():
        folder = info.get("target_folder", "07_Prochee")
        if folder not in folder_stats:
            folder_stats[folder] = {"count": 0, "size_bytes": 0}
        folder_stats[folder]["count"] += 1
        total_files_count += 1
        f_path = target_dir / fname
        if f_path.exists() and f_path.is_file():
            size = f_path.stat().st_size
            folder_stats[folder]["size_bytes"] += size
            total_size_bytes += size

    for folder, stats in sorted(folder_stats.items()):
        size_mb = stats["size_bytes"] / (1024 * 1024)
        table.add_row(
            folder,
            str(stats["count"]),
            f"{size_mb:.2f}",
            "",
        )

    total_mb = total_size_bytes / (1024 * 1024)
    table.add_row(
        "ИТОГО",
        str(total_files_count),
        f"{total_mb:.2f}",
        str(tokens),
        style="bold",
    )
    console.print(table)

    if Confirm.ask("Применить план?"):
        apply_renames = Confirm.ask("Применить переименование файлов?", default=False)
        execute_plan(
            target_dir,
            plan,
            duplicates_map if duplicates_map else None,
            apply_renames=apply_renames,
        )


def apply_saved_plan_flow() -> None:
    if not PROJECT_DATA_DIR.exists():
        return
    plans = sorted(
        list(PROJECT_DATA_DIR.glob("plan_*.json"))
        + list(PROJECT_DATA_DIR.glob("plan_*.xlsx"))
        + list(PROJECT_DATA_DIR.glob("plan_*.csv"))
    )
    if not plans:
        return
    for i, p in enumerate(plans, 1):
        console.print(f"{i}. {p.name}")
    choice = Prompt.ask("Номер плана", choices=[str(x) for x in range(1, len(plans) + 1)])
    selected = plans[int(choice) - 1]
    if selected.suffix == ".json":
        plan_data = load_plan_from_json(selected)
    elif selected.suffix == ".xlsx":
        plan_data = load_plan_from_xlsx(selected)
    else:
        # Load from CSV
        plan_data = {}
        with open(selected, "r", encoding="utf-8-sig") as f:
            reader = csv.reader(f, delimiter=";")
            next(reader, None)  # skip header
            for row in reader:
                if row and row[0]:
                    plan_data[str(row[0])] = {
                        "target_folder": str(row[1] or "07_Prochee"),
                        "reason": str(row[2] or ""),
                        "suggested_rename": str(row[3] or ""),
                    }

    target_dir = Path(Prompt.ask("Целевая папка", default=".")).resolve()
    if Confirm.ask(f"Применить {selected.name}?"):
        apply_renames = Confirm.ask("Применить переименование файлов?", default=False)
        execute_plan(target_dir, plan_data, apply_renames=apply_renames)


def undo_operation_flow() -> None:
    if not PROJECT_DATA_DIR.exists():
        return
    undo_files = sorted([f for f in PROJECT_DATA_DIR.glob("undo_*.json") if f.name != "undo_last.json"])
    if not undo_files:
        return
    for i, f in enumerate(undo_files, 1):
        console.print(f"{i}. {f.name}")
    choice = Prompt.ask("Номер отката", choices=[str(x) for x in range(1, len(undo_files) + 1)])
    undo_operation(undo_files[int(choice) - 1])


class OrganizerHandler(FileSystemEventHandler):
    def __init__(self, watch_dir: Path):
        self.watch_dir = watch_dir

    def on_created(self, event: Any) -> None:
        if event.is_directory or Path(event.src_path).name.startswith("."):
            return
        path = Path(event.src_path)
        if path.suffix.lower() in {".crdownload", ".part", ".tmp"}:
            return
        logger.info(f"Watchdog detected new file: {path.name}")
        time.sleep(3)
        try:
            proj, folder = extract_cad_group_and_project(path.name)
            ctx = extract_context(path)
            if folder:
                ctx = f"[CAD Project: {proj}, Folder: {folder}]\n{ctx}"
            plan, _ = generate_plan([{"filename": path.name, "context": ctx}])
            if path.name in plan:
                execute_plan(self.watch_dir, {path.name: plan[path.name]})
                logger.info(f"Watchdog successfully processed and sorted file: {path.name}")
        except Exception as e:
            logger.error(f"Watchdog error processing file {path.name}: {e}")
            pass


def watchdog_flow() -> None:
    watch_dir = Path(Prompt.ask("Папка для Watchdog", default=".")).resolve()
    if not watch_dir.exists():
        logger.warning(f"Watchdog directory does not exist: {watch_dir}")
        return
    observer = Observer()
    observer.schedule(OrganizerHandler(watch_dir), str(watch_dir), recursive=False)
    observer.start()
    logger.info(f"Watchdog started for directory: {watch_dir}")
    console.print(f"[green]Watchdog запущен для {watch_dir}. Ctrl+C для выхода.[/green]")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("Watchdog stopped by user (KeyboardInterrupt).")
        observer.stop()
    observer.join()


def main() -> None:
    while True:
        console.print(
            Panel(
                "[1] Сканировать папку\n[2] Применить план\n[3] Откатить\n[4] Watchdog\n[5] Выход",
                title="Меню",
            )
        )
        choice = Prompt.ask("Выбор", choices=["1", "2", "3", "4", "5"])
        if choice == "1":
            scan_and_plan_flow()
        elif choice == "2":
            apply_saved_plan_flow()
        elif choice == "3":
            undo_operation_flow()
        elif choice == "4":
            watchdog_flow()
        elif choice == "5":
            break


if __name__ == "__main__":
    main()
