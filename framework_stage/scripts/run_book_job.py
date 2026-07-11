#!/usr/bin/env python3
"""Orchestrate the deterministic book pipeline around AI review checkpoints."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from scaffold_book import slugify


STAGES = ("prepare", "build", "validate", "all")


def framework_root() -> Path:
    return Path(__file__).resolve().parents[1]


def display_name(book_dir: Path) -> str:
    return book_dir.name.replace("-", " ").title()


def resolve_book(book: str, books_root: Path) -> tuple[Path, str]:
    candidate = Path(book)
    has_path = candidate.exists() or candidate.parent != Path(".") or "/" in book or "\\" in book
    if has_path:
        book_dir = candidate.resolve()
        return book_dir, display_name(book_dir)
    book_dir = (books_root / slugify(book)).resolve()
    return book_dir, book


def script_command(script_name: str, *arguments: str) -> list[str]:
    return [sys.executable, str(Path(__file__).resolve().with_name(script_name)), *arguments]


def artifact_path(book_dir: Path, name: str) -> Path:
    return book_dir / "work" / name


def ai_tasks(book_dir: Path) -> list[dict[str, str]]:
    tasks: list[dict[str, str]] = []
    if not artifact_path(book_dir, "compiled_content.json").exists():
        tasks.append(
            {
                "id": "compile_content_manifest",
                "artifact": "work/compiled_content.json",
                "instruction": "Read references/content_manifest.md, extract or transcribe source content, preserve source_ids, and write the compiled manifest.",
            }
        )
    if not artifact_path(book_dir, "numbering_review.json").exists():
        tasks.append(
            {
                "id": "record_numbering_review",
                "artifact": "work/numbering_review.json",
                "instruction": "Review handwritten or mixed pages and record source question numbers and option labels; preserve source gaps.",
            }
        )
    return tasks


def build_plan(book_dir: Path, book_name: str, books_root: Path, stage: str, book_type: str, language_mode: str, subjects: list[str]) -> dict[str, Any]:
    scaffold = script_command("scaffold_book.py", book_name, "--books-root", str(books_root), "--book-type", book_type, "--language-mode", language_mode)
    inventory = script_command("inventory_sources.py", str(book_dir))
    profile = script_command("profile_book.py", str(book_dir), "--book-type", book_type, "--language-mode", language_mode)
    for subject in subjects:
        profile.extend(["--subject-rule", subject])
    steps: list[dict[str, Any]] = []
    if stage in ("prepare", "all"):
        steps.extend([
            {"name": "scaffold", "command": scaffold},
            {"name": "inventory_sources", "command": inventory},
            {"name": "profile_book", "command": profile},
        ])
    if stage in ("build", "all"):
        steps.append({"name": "assemble_docx", "command": script_command("assemble_docx.py", str(book_dir))})
    if stage in ("validate", "all"):
        steps.append({"name": "validate_book", "command": script_command("validate_book.py", str(book_dir))})
    return {
        "book_dir": str(book_dir),
        "stage": stage,
        "steps": steps,
        "ai_tasks": ai_tasks(book_dir),
    }


def run_step(name: str, command: list[str], events: list[dict[str, str]]) -> None:
    print(f"[run_book_job] {name}", file=sys.stderr)
    result = subprocess.run(command, cwd=framework_root(), capture_output=True, text=True)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "step failed").strip()
        raise RuntimeError(f"{name} failed: {detail}")
    output = (result.stdout or "").strip().splitlines()
    events.append({"name": name, "status": "completed", "output": output[-1] if output else ""})


def write_ai_handoff(book_dir: Path) -> dict[str, Any]:
    tasks = ai_tasks(book_dir)
    payload = {
        "status": "awaiting_ai" if tasks else "ready_for_build",
        "book_dir": str(book_dir),
        "tasks": tasks,
    }
    handoff = artifact_path(book_dir, "ai_handoff.json")
    handoff.parent.mkdir(parents=True, exist_ok=True)
    handoff.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


def require_artifacts(book_dir: Path) -> None:
    missing = [name for name in ("compiled_content.json", "numbering_review.json") if not artifact_path(book_dir, name).exists()]
    if missing:
        raise RuntimeError(f"AI artifacts are missing: {', '.join(missing)}. Run the prepare/all stage and complete work/ai_handoff.json first.")


def run_job(book: str, books_root: Path, stage: str, book_type: str, language_mode: str, subjects: list[str], dry_run: bool) -> dict[str, Any]:
    book_dir, book_name = resolve_book(book, books_root)
    books_root = books_root.resolve()
    plan = build_plan(book_dir, book_name, books_root, stage, book_type, language_mode, subjects)
    if dry_run:
        plan["status"] = "dry_run"
        return plan

    events: list[dict[str, str]] = []
    if stage in ("prepare", "all"):
        for step in plan["steps"][:3]:
            run_step(step["name"], step["command"], events)
        handoff = write_ai_handoff(book_dir)
        if stage == "prepare" or handoff["tasks"]:
            return {"status": handoff["status"], "book_dir": str(book_dir), "events": events, "handoff": handoff}
    if stage == "build":
        require_artifacts(book_dir)
        run_step("assemble_docx", script_command("assemble_docx.py", str(book_dir)), events)
    elif stage == "validate":
        run_step("validate_book", script_command("validate_book.py", str(book_dir)), events)
    elif stage == "all":
        require_artifacts(book_dir)
        run_step("assemble_docx", script_command("assemble_docx.py", str(book_dir)), events)
        run_step("validate_book", script_command("validate_book.py", str(book_dir)), events)
    return {"status": "completed", "book_dir": str(book_dir), "events": events}


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the book framework and pause for AI-generated review artifacts when needed.")
    parser.add_argument("book", help="Book name or existing book directory")
    parser.add_argument("--books-root", type=Path, default=Path("books"))
    parser.add_argument("--stage", choices=STAGES, default="all")
    parser.add_argument("--book-type", choices=("auto", "hindi-workbook", "english-textbook", "math-science", "mixed-language"), default="auto")
    parser.add_argument("--language-mode", choices=("auto", "hindi-primary", "english-primary", "mixed-language"), default="auto")
    parser.add_argument("--subject-rule", dest="subjects", action="append", default=[])
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    result = run_job(args.book, args.books_root, args.stage, args.book_type, args.language_mode, args.subjects, args.dry_run)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
