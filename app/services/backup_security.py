"""Database backup and restore helpers."""

from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path

from app import get_logger, log_major_error
from app.config import BACKUP_DIR, BACKUP_KEEP_COUNT, BACKUP_INTERVAL_SEC, DB_PATH, LAST_AUTO_BACKUP_AT_KEY
from app.database.db import Database


class BackupService:
    def __init__(self, db: Database) -> None:
        self.db = db
        self.logger = get_logger(__name__)

    def create_backup(self, label: str = "manual") -> Path:
        stamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        suffix = f"_{label}" if label else ""
        backup_path = BACKUP_DIR / f"mining_quiz_{stamp}{suffix}.sqlite"
        shutil.copy2(DB_PATH, backup_path)
        self._trim_backups()
        self.logger.info("Backup created at %s", backup_path)
        return backup_path

    def create_auto_backup_if_due(self, interval_sec: int = BACKUP_INTERVAL_SEC) -> Path | None:
        last_backup = self.db.get_setting(LAST_AUTO_BACKUP_AT_KEY)
        if last_backup:
            try:
                last_time = datetime.fromisoformat(str(last_backup))
                if (datetime.utcnow() - last_time).total_seconds() < interval_sec:
                    return None
            except ValueError:
                self.logger.warning("Invalid auto-backup timestamp stored: %s", last_backup)
        backup_path = self.create_backup("auto")
        self.db.set_setting(LAST_AUTO_BACKUP_AT_KEY, datetime.utcnow().isoformat())
        return backup_path

    def restore_backup(self, backup_path: Path, create_restore_point: bool = True) -> Path | None:
        backup_path = Path(backup_path)
        if not backup_path.exists():
            raise ValueError("Backup file was not found.")
        restore_point = self.create_backup("pre_restore") if create_restore_point else None
        try:
            shutil.copy2(backup_path, DB_PATH)
        except Exception as exc:
            log_major_error(__name__, "restore_backup", f"Failed to restore backup from {backup_path}", exc, "BACKUP-RESTORE")
            raise
        self.logger.info("Database restored from %s", backup_path)
        return restore_point

    def list_backups(self, limit: int = 20) -> list[Path]:
        backups = sorted(BACKUP_DIR.glob("mining_quiz_*.sqlite"), key=lambda path: path.stat().st_mtime, reverse=True)
        return backups[:limit]

    def _trim_backups(self) -> None:
        backups = self.list_backups(limit=BACKUP_KEEP_COUNT + 20)
        for old_backup in backups[BACKUP_KEEP_COUNT:]:
            try:
                old_backup.unlink(missing_ok=True)
            except OSError as exc:
                self.logger.warning("Unable to remove old backup %s: %s", old_backup, exc)
