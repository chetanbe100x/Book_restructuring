import shutil
import sys
import unittest
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

SCRIPT_DIR = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

from run_book_job import build_plan, run_job, write_ai_handoff  # noqa: E402


@contextmanager
def workspace_tempdir():
    path = Path.cwd() / f".run-book-job-test-{uuid4().hex}"
    path.mkdir()
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)


class BookJobTests(unittest.TestCase):
    def test_dry_run_exposes_pipeline_and_ai_tasks(self):
        with workspace_tempdir() as root:
            book_dir = root / "books" / "demo-book"
            result = run_job(str(book_dir), root / "books", "all", "auto", "auto", [], True)

        self.assertEqual(result["status"], "dry_run")
        self.assertEqual(
            [step["name"] for step in result["steps"]],
            ["scaffold", "inventory_sources", "profile_book", "assemble_docx", "validate_book"],
        )
        self.assertEqual(
            [task["id"] for task in result["ai_tasks"]],
            ["compile_content_manifest", "record_numbering_review"],
        )

    def test_handoff_becomes_ready_for_build_after_ai_artifacts_exist(self):
        with workspace_tempdir() as root:
            book_dir = root / "book"
            work = book_dir / "work"
            work.mkdir(parents=True)
            (work / "compiled_content.json").write_text("{}", encoding="utf-8")
            (work / "numbering_review.json").write_text('{"checks": []}', encoding="utf-8")

            handoff = write_ai_handoff(book_dir)

        self.assertEqual(handoff["status"], "ready_for_build")
        self.assertEqual(handoff["tasks"], [])

    def test_plan_does_not_create_job_artifacts(self):
        with workspace_tempdir() as root:
            book_dir = root / "books" / "demo-book"
            build_plan(book_dir, "Demo Book", root / "books", "prepare", "auto", "auto", [])
            self.assertFalse((book_dir / "work" / "job.json").exists())


if __name__ == "__main__":
    unittest.main()