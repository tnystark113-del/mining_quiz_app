"""Application bootstrap and dependency wiring."""

from __future__ import annotations

import sys
from datetime import UTC, datetime

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import QApplication

from app import log_major_error, setup_logging, show_critical_error
from app.auth.service import AuthService
from app.config import APP_CLEAN_SHUTDOWN_KEY, LAST_CRASH_CONTEXT_KEY
from app.database.db import Database
from app.services.admin_panel import AdminService
from app.services.analytics import AnalyticsService
from app.services.backup_security import BackupService
from app.services.faculty_service import FacultyService
from app.services.lan_service import LanService
from app.services.leaderboard import LeaderboardService
from app.services.learning_service import LearningService
from app.services.notifications import NotificationService
from app.services.question_manager import QuestionManager
from app.services.quiz_engine import QuizEngine
from app.services.report_service import ReportService
from app.services.update_service import UpdateService
from app.ui.assets import application_icon, ensure_default_assets
from app.ui.login_window import LoginWindow
from app.ui.main_window import MainWindow
from app.ui.theme import DARK_THEME


def run() -> None:
    logger = setup_logging()
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    ensure_default_assets()
    app.setStyleSheet(DARK_THEME)
    icon = application_icon()
    if not icon.isNull():
        app.setWindowIcon(icon)

    db = Database()
    try:
        db.initialize()
        db.integrity_check()
    except Exception as exc:
        log_major_error(__name__, "run", "Database initialization failed.", exc, "BOOT-DB")
        show_critical_error(
            None,
            "The local database could not be initialized. The app will close to prevent data corruption.",
            error_code="BOOT-DB",
        )
        raise SystemExit(1) from exc
    previous_clean_shutdown = bool(db.get_setting(APP_CLEAN_SHUTDOWN_KEY, True))
    if not previous_clean_shutdown and not db.get_setting(LAST_CRASH_CONTEXT_KEY):
        db.set_setting(
            LAST_CRASH_CONTEXT_KEY,
            {
                "message": "The previous session did not close cleanly. Restored drafts and saved UI state where possible.",
                "timestamp": datetime.now(UTC).isoformat(),
            },
        )
    db.set_setting(APP_CLEAN_SHUTDOWN_KEY, False)

    auth_service = AuthService(db)
    question_manager = QuestionManager(db)
    quiz_engine = QuizEngine(db)
    leaderboard_service = LeaderboardService(db)
    analytics_service = AnalyticsService(db)
    admin_service = AdminService(db)
    learning_service = LearningService(db)
    notification_service = NotificationService(db)
    faculty_service = FacultyService(db)
    report_service = ReportService(db)
    update_service = UpdateService(db, question_manager)
    lan_service = LanService(db, leaderboard_service)
    backup_service = BackupService(db)

    seed_admin(auth_service)
    seed_question_bank(question_manager, db)
    try:
        backup_service.create_auto_backup_if_due()
    except Exception as exc:
        log_major_error(__name__, "run", "Automatic startup backup failed.", exc, "BOOT-BACKUP")

    state: dict[str, object] = {"crashed": False}

    def mark_clean_shutdown() -> None:
        try:
            db.set_setting(APP_CLEAN_SHUTDOWN_KEY, not bool(state.get("crashed", False)))
        except Exception as exc:
            log_major_error(__name__, "mark_clean_shutdown", "Unable to persist shutdown state.", exc, "BOOT-SHUTDOWN")

    app.aboutToQuit.connect(mark_clean_shutdown)

    def persist_crash_context(message: str, code: str) -> None:
        try:
            db.set_setting(
                LAST_CRASH_CONTEXT_KEY,
                {
                    "message": message,
                    "code": code,
                    "timestamp": datetime.now(UTC).isoformat(),
                },
            )
        except Exception as exc:
            log_major_error(__name__, "persist_crash_context", "Unable to persist crash context.", exc, "BOOT-CRASHCTX")

    def handle_unhandled_exception(exc_type, exc_value, exc_traceback):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_traceback)
            return
        state["crashed"] = True
        error = exc_value if isinstance(exc_value, Exception) else Exception(str(exc_value))
        log_major_error(__name__, "handle_unhandled_exception", "Unhandled application exception.", error, "APP-UNHANDLED")
        persist_crash_context(
            "The app recovered after a critical failure. Restored drafts and saved state are available where possible.",
            "APP-UNHANDLED",
        )
        show_critical_error(
            None,
            "The application encountered a critical error and will close safely to protect your data.",
            error_code="APP-UNHANDLED",
        )
        app.quit()

    sys.excepthook = handle_unhandled_exception

    def on_authenticated(user):
        try:
            state["window"] = MainWindow(
                user=user,
                quiz_engine=quiz_engine,
                leaderboard_service=leaderboard_service,
                analytics_service=analytics_service,
                admin_service=admin_service,
                question_manager=question_manager,
                learning_service=learning_service,
                notification_service=notification_service,
                faculty_service=faculty_service,
                report_service=report_service,
                update_service=update_service,
                lan_service=lan_service,
                backup_service=backup_service,
                on_logout=on_logout,
            )
            login.hide()
            state["window"].show()
        except Exception as exc:
            log_major_error(__name__, "on_authenticated", "Unable to open the main window.", exc, "BOOT-WINDOW")
            show_critical_error(
                login,
                "The main workspace could not be opened.",
                error_code="BOOT-WINDOW",
            )

    def on_logout():
        window = state.get("window")
        if window:
            window.close()
            state.pop("window", None)
        login.show()

    login = LoginWindow(auth_service, on_authenticated)
    login.show()
    logger.info("Application bootstrap complete")
    sys.exit(app.exec())


def seed_admin(auth_service: AuthService) -> None:
    try:
        auth_service.register(
            "admin",
            "Administrator",
            "admin@123A",
            role="admin",
            security_question="What is your favorite mining subject?",
            security_answer="Mining Engineering",
        )
    except ValueError:
        pass


def seed_question_bank(question_manager: QuestionManager, db: Database) -> None:
    existing = db.fetchone("SELECT COUNT(*) AS count FROM questions")
    if existing and existing["count"] > 0:
        return
    starter_questions = [
        {
            "subject": "Mining Engineering",
            "topic": "Mine Ventilation",
            "difficulty": "medium",
            "question_type": "mcq",
            "status": "approved",
            "question_text": "Which instrument is commonly used to measure airflow in mine ventilation?",
            "option_a": "Anemometer",
            "option_b": "Clinometer",
            "option_c": "Hydrometer",
            "option_d": "Planimeter",
            "correct_option": "A",
            "explanation": "An anemometer is used to measure air velocity in mine airways.",
            "concept_notes": "Air quantity depends on airway area and velocity.",
            "common_mistakes": "Confusing air velocity instruments with angle measurement tools.",
            "shortcut_notes": "Remember A for Anemometer and Airflow.",
            "law_reference": "DGMS ventilation practices require effective airflow monitoring.",
            "marks": 1,
            "negative_marks": 0.25,
            "time_limit_sec": 60,
            "tags": ["ventilation", "instrumentation"],
        },
        {
            "subject": "Mine Safety",
            "topic": "Mine Safety",
            "difficulty": "easy",
            "question_type": "case_study",
            "status": "approved",
            "scenario_text": "Methane sensors show abnormal readings before blasting in a development face.",
            "question_text": "What is the safest first action for the deputy?",
            "option_a": "Increase ventilation and stop blasting preparations",
            "option_b": "Proceed with blasting quickly",
            "option_c": "Switch off sensors",
            "option_d": "Ignore the reading if production is delayed",
            "correct_option": "A",
            "explanation": "Blasting must not proceed while methane concentration is unsafe; ventilation and evacuation control come first.",
            "marks": 2,
            "negative_marks": 0.5,
            "time_limit_sec": 90,
            "tags": ["safety", "methane", "case-study"],
        },
        {
            "subject": "Mine Ventilation",
            "topic": "Mine Ventilation",
            "difficulty": "medium",
            "question_type": "numerical",
            "status": "approved",
            "question_text": "Calculate air quantity when airway area is 5 m^2 and air velocity is 4 m/s.",
            "numeric_answer": "20",
            "answer_unit": "m3/s",
            "tolerance": 0.05,
            "formula_text": "Q = A x V = 5 x 4 = 20 m3/s",
            "explanation": "Multiply area by velocity to obtain air quantity.",
            "marks": 2,
            "negative_marks": 0,
            "time_limit_sec": 90,
            "tags": ["ventilation", "numerical"],
        },
        {
            "subject": "Mine Legislation",
            "topic": "Mine Legislation",
            "difficulty": "hard",
            "question_type": "mcq",
            "status": "approved",
            "question_text": "DGMS primarily functions under which responsibility?",
            "option_a": "Transport regulation",
            "option_b": "Mines safety administration and inspection",
            "option_c": "Mineral pricing control",
            "option_d": "Railway scheduling",
            "correct_option": "B",
            "explanation": "DGMS is responsible for enforcing safety regulations in mines.",
            "marks": 1,
            "negative_marks": 0.25,
            "time_limit_sec": 60,
            "tags": ["law", "dgms"],
        },
        {
            "subject": "Rock Mechanics",
            "topic": "Rock Mechanics",
            "difficulty": "medium",
            "question_type": "mcq",
            "status": "approved",
            "question_text": "Which property represents resistance of rock against compression?",
            "option_a": "Porosity",
            "option_b": "Permeability",
            "option_c": "Compressive strength",
            "option_d": "Color index",
            "correct_option": "C",
            "explanation": "Compressive strength indicates how much compressive stress rock can resist.",
            "marks": 1,
            "negative_marks": 0.25,
            "time_limit_sec": 60,
            "tags": ["rock-mechanics", "strength"],
        },
        {
            "subject": "Mining Engineering",
            "topic": "Drilling and Blasting",
            "difficulty": "medium",
            "question_type": "numerical",
            "status": "approved",
            "question_text": "Find blasting charge for a 3 m hole with charge concentration 1.5 kg/m.",
            "numeric_answer": "4.5",
            "answer_unit": "kg",
            "tolerance": 0.01,
            "formula_text": "Charge = Hole Length x Charge Concentration = 3 x 1.5 = 4.5 kg",
            "explanation": "Multiply hole length by charge concentration.",
            "marks": 2,
            "negative_marks": 0,
            "time_limit_sec": 90,
            "tags": ["blasting", "numerical"],
        },
    ]
    for payload in starter_questions:
        question_manager.add_question(payload, created_by=1, approved_by=1)
