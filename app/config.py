"""Application configuration constants."""

from __future__ import annotations

from pathlib import Path

APP_NAME = "Mining Exam Prep"
APP_VERSION = "2.0.0"
APP_TAGLINE = "Practice smarter, rank higher"

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

ASSETS_DIR = BASE_DIR / "assets"
ASSETS_DIR.mkdir(parents=True, exist_ok=True)

WALLPAPERS_DIR = ASSETS_DIR / "wallpapers"
WALLPAPERS_DIR.mkdir(parents=True, exist_ok=True)

PHOTOS_DIR = ASSETS_DIR / "photos"
PHOTOS_DIR.mkdir(parents=True, exist_ok=True)

ICONS_DIR = ASSETS_DIR / "icons"
ICONS_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_ASSET_DIR = ASSETS_DIR / "default"
DEFAULT_ASSET_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = DATA_DIR / "mining_quiz.db"
BACKUP_DIR = DATA_DIR / "backups"
BACKUP_DIR.mkdir(parents=True, exist_ok=True)

EXPORT_DIR = DATA_DIR / "exports"
EXPORT_DIR.mkdir(parents=True, exist_ok=True)

LOG_DIR = DATA_DIR / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

APP_LOG_PATH = LOG_DIR / "mining_exam_prep.log"

REPORT_DIR = DATA_DIR / "reports"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

CERTIFICATE_DIR = DATA_DIR / "certificates"
CERTIFICATE_DIR.mkdir(parents=True, exist_ok=True)

UPDATE_DIR = DATA_DIR / "updates"
UPDATE_DIR.mkdir(parents=True, exist_ok=True)

UPDATE_MANIFEST_PATH = UPDATE_DIR / "manifest.json"
QUESTION_PATCH_DIR = UPDATE_DIR / "patches"
QUESTION_PATCH_DIR.mkdir(parents=True, exist_ok=True)

SESSION_TIMEOUT_SEC = 2 * 60 * 60
REMEMBER_ME_KEY = "remembered_user_id"
THEME_KEY = "preferred_theme"
GUEST_PREFIX = "guest"
LAN_BROADCAST_PORT = 45678
LAN_SYNC_INTERVAL_SEC = 15
BACKUP_INTERVAL_SEC = 15 * 60
BACKUP_KEEP_COUNT = 12
QUESTION_DRAFT_KEY_TEMPLATE = "question_draft:{user_id}"
WINDOW_STATE_KEY_TEMPLATE = "window_state:{user_id}"
APP_CLEAN_SHUTDOWN_KEY = "app_clean_shutdown"
LAST_CRASH_CONTEXT_KEY = "last_crash_context"
LAST_AUTO_BACKUP_AT_KEY = "last_auto_backup_at"
QUESTION_BANK_PAGE_SIZE = 100
