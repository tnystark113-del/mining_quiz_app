"""Production-ready main shell for the Mining Exam Prep desktop application."""

from __future__ import annotations

from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtWidgets import QStyle
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app import log_major_error, show_critical_error
from app.config import BACKUP_INTERVAL_SEC, LAST_CRASH_CONTEXT_KEY, WINDOW_STATE_KEY_TEMPLATE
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
from app.ui.assets import optional_icon
from app.ui.analytics_widget import AnalyticsWidget
from app.ui.components import BadgeLabel, CardFrame, apply_screen_safe_geometry, avatar_label
from app.ui.dashboard_widget import DashboardWidget
from app.ui.faculty_widget import FacultyWidget
from app.ui.learning_widget import LearningWidget
from app.ui.leaderboard_widget import LeaderboardWidget
from app.ui.question_bank_widget import QuestionBankWidget
from app.ui.quiz_widget import QuizWidget
from app.ui.reports_widget import ReportsWidget
from app.ui.components import show_toast
from app.ui.theme import DARK_THEME
from app.ui.update_widget import UpdateWidget


class MainWindow(QMainWindow):
    def __init__(
        self,
        user,
        quiz_engine: QuizEngine,
        leaderboard_service: LeaderboardService,
        analytics_service: AnalyticsService,
        admin_service: AdminService,
        question_manager: QuestionManager,
        learning_service: LearningService,
        notification_service: NotificationService,
        faculty_service: FacultyService,
        report_service: ReportService,
        update_service: UpdateService,
        lan_service: LanService,
        backup_service: BackupService,
        on_logout,
    ):
        super().__init__()
        self.user = user
        self.quiz_engine = quiz_engine
        self.leaderboard_service = leaderboard_service
        self.analytics_service = analytics_service
        self.admin_service = admin_service
        self.question_manager = question_manager
        self.learning_service = learning_service
        self.notification_service = notification_service
        self.faculty_service = faculty_service
        self.report_service = report_service
        self.update_service = update_service
        self.lan_service = lan_service
        self.backup_service = backup_service
        self.on_logout = on_logout
        self._startup_positioned = False
        self.nav = QListWidget()
        self.pages = QStackedWidget()
        self.backup_timer = QTimer(self)
        self.backup_timer.setInterval(BACKUP_INTERVAL_SEC * 1000)
        self.backup_timer.timeout.connect(self._run_auto_backup)

        self.setWindowTitle(f"Mining Exam Prep - {user.name}")
        self.setStyleSheet(DARK_THEME)
        self._build()
        self._restore_crash_context()
        self.backup_timer.start()

    def _build(self):
        shell = QWidget()
        self.shell_layout = QHBoxLayout(shell)
        self.shell_layout.setContentsMargins(18, 18, 18, 18)
        self.shell_layout.setSpacing(18)

        sidebar = CardFrame()
        self.sidebar_layout = QVBoxLayout(sidebar)
        self.sidebar_layout.addWidget(avatar_label(self.user.name, self.user.avatar_color, self.user.role), alignment=Qt.AlignmentFlag.AlignHCenter)
        name = QLabel(self.user.name)
        name.setStyleSheet("font-size: 18px; font-weight: 700;")
        self.sidebar_layout.addWidget(name, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.sidebar_layout.addWidget(BadgeLabel(self.user.role.title()), alignment=Qt.AlignmentFlag.AlignHCenter)

        self.page_specs = [
            ("Dashboard", self._dashboard_page()),
            ("Quiz Center", self._quiz_page()),
            ("Learning Center", self._learning_page()),
            ("Analytics", self._analytics_page()),
            ("Leaderboard", self._leaderboard_page()),
            ("Faculty", self._faculty_page()),
            ("Question Bank", self._question_bank_page()),
            ("Reports", self._reports_page()),
            ("Update Center", self._update_page()),
        ]
        page_icons = {
            "Dashboard": ("dashboard.png", QStyle.StandardPixmap.SP_DesktopIcon),
            "Quiz Center": ("quiz.png", QStyle.StandardPixmap.SP_MediaPlay),
            "Learning Center": ("learning.png", QStyle.StandardPixmap.SP_DialogHelpButton),
            "Analytics": ("analytics.png", QStyle.StandardPixmap.SP_FileDialogDetailedView),
            "Leaderboard": ("leaderboard.png", QStyle.StandardPixmap.SP_ArrowUp),
            "Faculty": ("admin.png", QStyle.StandardPixmap.SP_ComputerIcon),
            "Question Bank": ("admin.png", QStyle.StandardPixmap.SP_FileDialogContentsView),
            "Reports": ("reports.png", QStyle.StandardPixmap.SP_DialogSaveButton),
            "Update Center": ("update.png", QStyle.StandardPixmap.SP_BrowserReload),
        }
        for label, page in self.page_specs:
            item = QListWidgetItem(label)
            icon_name, fallback_icon = page_icons.get(label, ("dashboard.png", QStyle.StandardPixmap.SP_FileIcon))
            item.setIcon(optional_icon(icon_name, fallback=fallback_icon, widget=self))
            self.nav.addItem(item)
            self.pages.addWidget(self._wrap_page(page))
        self.nav.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.nav.currentRowChanged.connect(self._on_page_changed)
        self.sidebar_layout.addWidget(self.nav)
        logout_btn = QPushButton("Logout")
        logout_btn.setIcon(optional_icon("logout.png", fallback=QStyle.StandardPixmap.SP_DialogCloseButton, widget=self))
        logout_btn.clicked.connect(self.on_logout)
        self.sidebar_layout.addWidget(logout_btn)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(16)
        header = CardFrame()
        header_layout = QHBoxLayout(header)
        title_block = QVBoxLayout()
        self.header_title = QLabel("Dashboard")
        self.header_title.setStyleSheet("font-size: 24px; font-weight: 800;")
        self.header_subtitle = QLabel("Command your mining exam preparation with live practice, analytics, and review workflows.")
        self.header_subtitle.setStyleSheet("color: #94A3B8;")
        self.header_subtitle.setWordWrap(True)
        title_block.addWidget(self.header_title)
        title_block.addWidget(self.header_subtitle)
        header_layout.addLayout(title_block)
        header_layout.addStretch(1)
        refresh_btn = QPushButton("Refresh View")
        refresh_btn.setIcon(optional_icon("refresh.png", fallback=QStyle.StandardPixmap.SP_BrowserReload, widget=self))
        refresh_btn.clicked.connect(self.refresh_current_page)
        header_layout.addWidget(refresh_btn)
        content_layout.addWidget(header)
        content_layout.addWidget(self.pages, 1)

        self.shell_layout.addWidget(sidebar, 1)
        self.shell_layout.addWidget(content, 5)
        self.setCentralWidget(shell)

        self._apply_role_visibility()
        self._update_responsive_layout()
        self.nav.setCurrentRow(self._restore_nav_row())

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if not self._startup_positioned:
            apply_screen_safe_geometry(self, preferred_width=1500, preferred_height=920, min_width=720, min_height=520)
            self._startup_positioned = True
        self._update_responsive_layout()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._update_responsive_layout()

    def _wrap_page(self, page: QWidget) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setWidget(page)
        return scroll

    def _update_responsive_layout(self) -> None:
        compact = self.width() < 1180
        margins = 12 if compact else 18
        spacing = 12 if compact else 18
        self.shell_layout.setContentsMargins(margins, margins, margins, margins)
        self.shell_layout.setSpacing(spacing)
        self.sidebar_layout.setSpacing(10 if compact else 14)

    def _dashboard_page(self):
        self.dashboard_widget = DashboardWidget(
            self.user,
            analytics_service=self.analytics_service,
            leaderboard_service=self.leaderboard_service,
            notification_service=self.notification_service,
        )
        self.dashboard_widget.quickActionRequested.connect(self._handle_quick_action)
        return self.dashboard_widget

    def _quiz_page(self):
        self.quiz_widget = QuizWidget(
            self.user,
            quiz_engine=self.quiz_engine,
            learning_service=self.learning_service,
            faculty_service=self.faculty_service,
        )
        self.quiz_widget.quizCompleted.connect(self.refresh_all)
        return self.quiz_widget

    def _learning_page(self):
        self.learning_widget = LearningWidget(self.user, self.learning_service)
        self.learning_widget.retryWrongRequested.connect(self._start_retry_wrong)
        self.learning_widget.retryWeakRequested.connect(self._start_retry_weak)
        return self.learning_widget

    def _analytics_page(self):
        self.analytics_widget = AnalyticsWidget(self.user, self.analytics_service)
        return self.analytics_widget

    def _leaderboard_page(self):
        self.leaderboard_widget = LeaderboardWidget(
            self.user,
            leaderboard_service=self.leaderboard_service,
            faculty_service=self.faculty_service,
            lan_service=self.lan_service,
        )
        return self.leaderboard_widget

    def _faculty_page(self):
        self.faculty_widget = FacultyWidget(self.user, self.faculty_service, self.admin_service)
        return self.faculty_widget

    def _question_bank_page(self):
        self.question_bank_widget = QuestionBankWidget(
            self.user,
            self.question_manager,
            self.admin_service,
            self.notification_service,
        )
        return self.question_bank_widget

    def _reports_page(self):
        self.reports_widget = ReportsWidget(self.user, self.report_service, self.backup_service)
        return self.reports_widget

    def _update_page(self):
        self.update_widget = UpdateWidget(self.user, self.update_service, self.admin_service)
        return self.update_widget

    def _apply_role_visibility(self) -> None:
        restricted = {
            "student": {"Faculty", "Update Center"},
            "guest": {"Faculty", "Question Bank", "Update Center", "Reports"},
        }
        hidden = restricted.get(self.user.role, set())
        for index, (label, _) in enumerate(self.page_specs):
            self.nav.item(index).setHidden(label in hidden)

    def refresh_current_page(self) -> None:
        index = self.pages.currentIndex()
        if index < 0 or index >= len(self.page_specs):
            return
        widget = self.page_specs[index][1]
        try:
            if hasattr(widget, "refresh"):
                widget.refresh()
            if widget is self.quiz_widget:
                self.quiz_widget.refresh_assignments()
        except Exception as exc:
            log_major_error(__name__, "refresh_current_page", "Unable to refresh the current page.", exc, "MAIN-REFRESH")
            show_critical_error(self, f"Unable to refresh the current view.\n\n{exc}", error_code="MAIN-REFRESH", retry_callback=self.refresh_current_page)

    def refresh_all(self) -> None:
        try:
            for widget in [
                self.dashboard_widget,
                self.learning_widget,
                self.analytics_widget,
                self.leaderboard_widget,
                self.faculty_widget,
                self.question_bank_widget,
                self.reports_widget,
                self.update_widget,
            ]:
                if hasattr(widget, "refresh"):
                    widget.refresh()
            self.quiz_widget.refresh_assignments()
        except Exception as exc:
            log_major_error(__name__, "refresh_all", "Unable to refresh all pages.", exc, "MAIN-REFRESH")
            show_critical_error(self, f"Unable to refresh all pages.\n\n{exc}", error_code="MAIN-REFRESH", retry_callback=self.refresh_all)

    def _on_page_changed(self, index: int) -> None:
        if index < 0:
            return
        self.question_manager.db.set_setting(self._window_state_key(), {"current_row": index})
        label = self.page_specs[index][0]
        self.header_title.setText(label)
        subtitles = {
            "Dashboard": "Monitor progress, recommendations, streaks, and exam-readiness signals.",
            "Quiz Center": "Run CBT-style exam sessions with autosave, review flags, and palette navigation.",
            "Learning Center": "Revise concepts, repair mistakes, and use mining calculators.",
            "Analytics": "Track readiness, accuracy, learning velocity, and weak-topic patterns.",
            "Leaderboard": "Compare rankings, podium positions, and LAN classroom competition.",
            "Faculty": "Manage batches, assignments, and learner submissions.",
            "Question Bank": "Search approved questions, review pending submissions, and control bulk workflows.",
            "Reports": "Generate reports, certificates, backups, and audit timeline evidence.",
            "Update Center": "Manage releases, question patches, generated assets, and recovery tools.",
        }
        self.header_subtitle.setText(subtitles.get(label, ""))
        self.refresh_current_page()

    def _handle_quick_action(self, action: str) -> None:
        if action == "start_quiz":
            self.nav.setCurrentRow(1)
        elif action == "continue_quiz":
            self.nav.setCurrentRow(1)
            self.quiz_widget.continue_saved_session()
        elif action == "review_mistakes":
            self.nav.setCurrentRow(2)
            self.learning_widget.show_mistakes_tab()
        elif action == "leaderboard":
            self.nav.setCurrentRow(4)

    def _start_retry_wrong(self) -> None:
        self.nav.setCurrentRow(1)
        self.quiz_widget.start_retry_wrong_questions()

    def _start_retry_weak(self) -> None:
        self.nav.setCurrentRow(1)
        self.quiz_widget.start_retry_weak_topics()

    def _window_state_key(self) -> str:
        return WINDOW_STATE_KEY_TEMPLATE.format(user_id=self.user.id)

    def _restore_nav_row(self) -> int:
        state = self.question_manager.db.get_setting(self._window_state_key(), {}) or {}
        row = int(state.get("current_row", 0) or 0)
        if row < 0 or row >= len(self.page_specs):
            return 0
        return row

    def _restore_crash_context(self) -> None:
        crash_context = self.question_manager.db.get_setting(LAST_CRASH_CONTEXT_KEY, {}) or {}
        if not crash_context:
            return
        show_toast(self, crash_context.get("message", "Recovered from an unexpected shutdown."), "warning", timeout_ms=4200)
        self.question_manager.db.set_setting(LAST_CRASH_CONTEXT_KEY, {})

    def _run_auto_backup(self) -> None:
        try:
            backup_path = self.backup_service.create_auto_backup_if_due()
        except Exception as exc:
            log_major_error(__name__, "_run_auto_backup", "Automatic backup failed.", exc, "AUTO-BACKUP")
            return
        if backup_path is not None:
            show_toast(self, "Automatic backup created", "info", timeout_ms=2200)
