"""Application update checks and question bank patching."""

from __future__ import annotations

import json
from pathlib import Path
from urllib.request import urlopen

from app.config import APP_VERSION, QUESTION_PATCH_DIR, UPDATE_MANIFEST_PATH
from app.database.db import Database
from app.services.question_manager import QuestionManager


class UpdateService:
    def __init__(self, db: Database, question_manager: QuestionManager) -> None:
        self.db = db
        self.question_manager = question_manager

    def check_for_updates(self, source: str | None = None) -> dict:
        manifest_source = source or self.db.get_setting("update_manifest_source", "") or str(UPDATE_MANIFEST_PATH)
        manifest = self._read_manifest(manifest_source)
        latest_version = manifest.get("version", APP_VERSION)
        return {
            "current_version": APP_VERSION,
            "latest_version": latest_version,
            "update_available": latest_version != APP_VERSION,
            "notes": manifest.get("notes", ""),
            "question_patch": manifest.get("question_patch", ""),
            "source": manifest_source,
        }

    def apply_question_patch(self, patch_path: str, created_by: int | None = None) -> int:
        path = Path(patch_path)
        if not path.exists():
            raise ValueError("Question patch file was not found.")
        inserted = self.question_manager.import_from_csv(path, created_by=created_by)
        self.db.execute(
            "INSERT INTO update_history(version, source, notes, applied_at) VALUES (?, ?, ?, ?)",
            (APP_VERSION, str(path), f"Imported {inserted} questions", self.db.now()),
        )
        return inserted

    def write_sample_manifest(self) -> Path:
        manifest = {
            "version": APP_VERSION,
            "notes": "Sample local update manifest.",
            "question_patch": str(QUESTION_PATCH_DIR / "questions_patch.csv"),
        }
        UPDATE_MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        return UPDATE_MANIFEST_PATH

    @staticmethod
    def _read_manifest(source: str) -> dict:
        if not source:
            return {"version": APP_VERSION, "notes": "No update source configured."}
        if source.startswith("http://") or source.startswith("https://"):
            with urlopen(source) as response:
                return json.loads(response.read().decode("utf-8"))
        path = Path(source)
        if not path.exists():
            return {"version": APP_VERSION, "notes": "Update source not found.", "question_patch": ""}
        return json.loads(path.read_text(encoding="utf-8"))
