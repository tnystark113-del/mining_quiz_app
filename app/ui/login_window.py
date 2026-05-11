"""Modern login and registration window."""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QResizeEvent, QShowEvent
from PyQt6.QtWidgets import (
    QBoxLayout,
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.auth.service import AuthService
from app.config import APP_NAME, APP_TAGLINE
from app.models.constants import SECURITY_QUESTIONS, VISIBLE_ROLES
from app.ui.assets import apply_optional_wallpaper
from app.ui.components import CardFrame, SectionTitle, StatCard, apply_screen_safe_geometry, avatar_label


class PasswordResetDialog(QDialog):
    def __init__(self, auth_service: AuthService, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.auth_service = auth_service
        self._startup_positioned = False
        self.setWindowTitle("Password Recovery")
        self._build()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(14)
        root.addWidget(SectionTitle("Recover Account", "Use a security answer, recovery code, or admin reset"))

        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self.user_id = QLineEdit()
        self.security_answer = QLineEdit()
        self.recovery_code = QLineEdit()
        self.new_password = QLineEdit()
        self.new_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.admin_user_id = QLineEdit()
        self.admin_password = QLineEdit()
        self.admin_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.security_question = QLabel("Choose a user ID to load the security question.")
        self.security_question.setWordWrap(True)
        self.load_question_btn = QPushButton("Load Security Question")
        self.load_question_btn.clicked.connect(self._load_question)
        form.addRow("User ID", self.user_id)
        form.addRow("", self.load_question_btn)
        form.addRow("Security Question", self.security_question)
        form.addRow("Security Answer", self.security_answer)
        form.addRow("Recovery Code", self.recovery_code)
        form.addRow("New Password", self.new_password)
        form.addRow("Admin User ID", self.admin_user_id)
        form.addRow("Admin Password", self.admin_password)
        root.addLayout(form)

        row = QVBoxLayout()
        security_btn = QPushButton("Reset via Security Answer")
        security_btn.clicked.connect(self._reset_security)
        recovery_btn = QPushButton("Reset via Recovery Code")
        recovery_btn.clicked.connect(self._reset_recovery)
        admin_btn = QPushButton("Admin Reset")
        admin_btn.clicked.connect(self._admin_reset)
        row.addWidget(security_btn)
        row.addWidget(recovery_btn)
        row.addWidget(admin_btn)
        root.addLayout(row)

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        if self._startup_positioned:
            return
        apply_screen_safe_geometry(self, preferred_width=520, preferred_height=420, min_width=360, min_height=320)
        self._startup_positioned = True

    def _load_question(self) -> None:
        try:
            question = self.auth_service.get_security_question(self.user_id.text())
        except Exception as exc:
            QMessageBox.warning(self, "Unable to load question", str(exc))
            return
        self.security_question.setText(question)

    def _reset_security(self) -> None:
        try:
            self.auth_service.reset_password_with_security_answer(
                self.user_id.text(),
                self.security_answer.text(),
                self.new_password.text(),
            )
        except Exception as exc:
            QMessageBox.warning(self, "Reset failed", str(exc))
            return
        QMessageBox.information(self, "Password updated", "Password reset using security answer completed.")
        self.accept()

    def _reset_recovery(self) -> None:
        try:
            self.auth_service.reset_password_with_recovery_code(
                self.user_id.text(),
                self.recovery_code.text(),
                self.new_password.text(),
            )
        except Exception as exc:
            QMessageBox.warning(self, "Reset failed", str(exc))
            return
        QMessageBox.information(self, "Password updated", "Password reset using recovery code completed.")
        self.accept()

    def _admin_reset(self) -> None:
        try:
            self.auth_service.admin_reset_password(
                self.admin_user_id.text(),
                self.admin_password.text(),
                self.user_id.text(),
                self.new_password.text(),
            )
        except Exception as exc:
            QMessageBox.warning(self, "Admin reset failed", str(exc))
            return
        QMessageBox.information(self, "Password updated", "Admin reset completed.")
        self.accept()


class LoginWindow(QWidget):
    def __init__(self, auth_service: AuthService, on_authenticated):
        super().__init__()
        self.auth_service = auth_service
        self.on_authenticated = on_authenticated
        self._startup_positioned = False
        self.setWindowTitle(APP_NAME)
        self._build()
        self._animate_in()

    def _build(self):
        self.setObjectName("loginWindow")
        apply_optional_wallpaper(self, "login_bg.jpg", object_name="loginWindow", overlay="rgba(7, 17, 31, 0.86)", radius=0)
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer_layout.addWidget(scroll)

        content = QWidget()
        scroll.setWidget(content)

        self.body_layout = QBoxLayout(QBoxLayout.Direction.LeftToRight, content)
        self.body_layout.setContentsMargins(40, 40, 40, 40)
        self.body_layout.setSpacing(24)

        self.left_card = CardFrame("heroCard")
        self.left_card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        left_layout = QVBoxLayout(self.left_card)
        left_layout.addWidget(avatar_label("Mining Exam Prep", "#2563EB"), alignment=Qt.AlignmentFlag.AlignHCenter)
        title = QLabel(APP_NAME)
        title.setStyleSheet("font-size: 30px; font-weight: 800; color: #F8FAFC;")
        subtitle = QLabel("Master mining concepts with intelligent practice and real exam simulation.")
        subtitle.setStyleSheet("font-size: 15px; color: #CBD5E1;")
        greeting = QLabel(self.auth_service.returning_greeting())
        greeting.setStyleSheet("font-size: 13px; color: #93C5FD;")
        greeting.setWordWrap(True)
        left_layout.addWidget(title, alignment=Qt.AlignmentFlag.AlignHCenter)
        left_layout.addWidget(subtitle, alignment=Qt.AlignmentFlag.AlignHCenter)
        left_layout.addWidget(greeting, alignment=Qt.AlignmentFlag.AlignHCenter)
        left_layout.addSpacing(16)

        stats = self.auth_service.profile_counts()
        self.stats_grid = QGridLayout()
        self.total_users_card = StatCard("Total Users", str(stats["total_users"]), accent="#2563EB")
        self.active_users_card = StatCard("Today Active", str(stats["today_active_users"]), accent="#22C55E")
        self.top_score_card = StatCard("Top Score", str(stats["top_score"]), accent="#F59E0B")
        self.version_card = StatCard("Version", stats["software_version"], accent="#8B5CF6")
        self.stat_cards = [
            self.total_users_card,
            self.active_users_card,
            self.top_score_card,
            self.version_card,
        ]
        left_layout.addLayout(self.stats_grid)
        left_layout.addStretch(1)

        self.right_card = CardFrame()
        self.right_card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        right_layout = QVBoxLayout(self.right_card)
        right_layout.addWidget(SectionTitle("Secure Exam Access", "Enter your learning workspace or create a new preparation profile"))

        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self.user_id = QLineEdit()
        self.user_id.setPlaceholderText("User ID")
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setPlaceholderText("Password")
        self.full_name = QLineEdit()
        self.full_name.setPlaceholderText("Full name for new registrations")
        self.role_selector = QComboBox()
        self.role_selector.addItems(VISIBLE_ROLES.keys())
        self.security_question = QComboBox()
        self.security_question.addItems(SECURITY_QUESTIONS)
        self.security_answer = QLineEdit()
        self.security_answer.setPlaceholderText("Recovery answer for account protection")

        self.show_password_btn = QPushButton("Show")
        self.show_password_btn.clicked.connect(self._toggle_password)
        password_host = QWidget()
        password_layout = QHBoxLayout(password_host)
        password_layout.setContentsMargins(0, 0, 0, 0)
        password_layout.addWidget(self.password)
        password_layout.addWidget(self.show_password_btn)

        self.remember_me = QCheckBox("Keep me signed in")
        self.password_strength = QLabel("Password strength: waiting")
        self.password_strength.setStyleSheet("color: #93C5FD;")
        self.password_strength.setWordWrap(True)
        self.validation_label = QLabel("")
        self.validation_label.setStyleSheet("color: #FCA5A5;")
        self.validation_label.setWordWrap(True)

        form.addRow("User ID", self.user_id)
        form.addRow("Password", password_host)
        form.addRow("Full Name", self.full_name)
        form.addRow("Role", self.role_selector)
        form.addRow("Security Question", self.security_question)
        form.addRow("Security Answer", self.security_answer)
        form.addRow("", self.remember_me)
        form.addRow("", self.password_strength)
        form.addRow("", self.validation_label)
        right_layout.addLayout(form)

        self.login_btn = QPushButton("Launch Workspace")
        self.login_btn.clicked.connect(self._login)
        self.register_btn = QPushButton("Create Profile")
        self.register_btn.clicked.connect(self._register)
        self.guest_btn = QPushButton("Explore as Guest")
        self.guest_btn.clicked.connect(self._guest_login)
        self.primary_buttons = [self.login_btn, self.register_btn, self.guest_btn]
        self.action_grid = QGridLayout()
        right_layout.addLayout(self.action_grid)

        self.forgot_btn = QPushButton("Forgot Password")
        self.forgot_btn.clicked.connect(self._forgot_password)
        self.recovery_btn = QPushButton("Get Recovery Code")
        self.recovery_btn.clicked.connect(self._issue_recovery_code)
        self.helper_buttons = [self.forgot_btn, self.recovery_btn]
        self.helper_grid = QGridLayout()
        right_layout.addLayout(self.helper_grid)
        right_layout.addStretch(1)

        self.user_id.textChanged.connect(self._validate_realtime)
        self.password.textChanged.connect(self._validate_realtime)
        self.full_name.textChanged.connect(self._validate_realtime)

        remembered = self.auth_service.get_remembered_user()
        if remembered:
            self.user_id.setText(remembered.user_id)
            self.role_selector.setCurrentText(remembered.role.title())
            self.remember_me.setChecked(True)

        self.body_layout.addWidget(self.left_card, 1)
        self.body_layout.addWidget(self.right_card, 1)
        self._update_responsive_layout()

    def _animate_in(self) -> None:
        self.setWindowOpacity(1.0)

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        if not self._startup_positioned:
            apply_screen_safe_geometry(self, preferred_width=980, preferred_height=680, min_width=420, min_height=560)
            self._startup_positioned = True
        self._update_responsive_layout()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._update_responsive_layout()

    @staticmethod
    def _clear_layout(layout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)

    def _update_responsive_layout(self) -> None:
        width = max(self.width(), 1)
        stacked = width < 980
        compact = width < 680
        self.body_layout.setDirection(QBoxLayout.Direction.TopToBottom if stacked else QBoxLayout.Direction.LeftToRight)
        self.body_layout.setContentsMargins(18 if compact else 26 if stacked else 40, 18 if compact else 26 if stacked else 40, 18 if compact else 26 if stacked else 40, 18 if compact else 26 if stacked else 40)
        self.body_layout.setSpacing(14 if compact else 18 if stacked else 24)
        self._relayout_stats(columns=1 if compact else 2)
        self._relayout_actions(compact=compact, stacked=stacked)

    def _relayout_stats(self, columns: int) -> None:
        self._clear_layout(self.stats_grid)
        for index, card in enumerate(self.stat_cards):
            row = index // columns
            column = index % columns
            self.stats_grid.addWidget(card, row, column)

    def _relayout_actions(self, *, compact: bool, stacked: bool) -> None:
        self._clear_layout(self.action_grid)
        self._clear_layout(self.helper_grid)
        if compact:
            for row, button in enumerate(self.primary_buttons):
                self.action_grid.addWidget(button, row, 0)
            for row, button in enumerate(self.helper_buttons):
                self.helper_grid.addWidget(button, row, 0)
            return
        if stacked:
            self.action_grid.addWidget(self.login_btn, 0, 0)
            self.action_grid.addWidget(self.register_btn, 0, 1)
            self.action_grid.addWidget(self.guest_btn, 1, 0, 1, 2)
        else:
            for column, button in enumerate(self.primary_buttons):
                self.action_grid.addWidget(button, 0, column)
        for column, button in enumerate(self.helper_buttons):
            self.helper_grid.addWidget(button, 0, column)

    def _validate_realtime(self) -> None:
        issues = []
        if not self.user_id.text().strip():
            issues.append("User ID is required.")
        strength_ok, strength_message = self.auth_service.password_strength_feedback(self.password.text()) if self.password.text() else (False, "waiting")
        self.password_strength.setText(f"Password strength: {strength_message}")
        if self.full_name.text().strip() and len(self.full_name.text().strip()) < 3:
            issues.append("Full name should be at least 3 characters.")
        self.validation_label.setText("\n".join(issues))

    def _selected_role(self) -> str:
        return VISIBLE_ROLES[self.role_selector.currentText()]

    def _toggle_password(self) -> None:
        self.password.setEchoMode(
            QLineEdit.EchoMode.Normal
            if self.password.echoMode() == QLineEdit.EchoMode.Password
            else QLineEdit.EchoMode.Password
        )

    def _login(self):
        try:
            user = self.auth_service.login(
                self.user_id.text().strip(),
                self.password.text(),
                remember_me=self.remember_me.isChecked(),
                role=self._selected_role(),
            )
        except Exception as exc:
            QMessageBox.warning(self, "Login failed", str(exc))
            return
        self.on_authenticated(user)

    def _register(self):
        name = self.full_name.text().strip()
        if not name:
            QMessageBox.warning(self, "Registration failed", "Full name is required for registration.")
            return
        try:
            user = self.auth_service.register(
                self.user_id.text().strip(),
                name,
                self.password.text(),
                role=self._selected_role(),
                security_question=self.security_question.currentText(),
                security_answer=self.security_answer.text(),
                remember_me=self.remember_me.isChecked(),
            )
            recovery_code = self.auth_service.issue_recovery_code(self.user_id.text().strip())
        except Exception as exc:
            QMessageBox.warning(self, "Registration failed", str(exc))
            return
        QMessageBox.information(
            self,
            "Registration successful",
            f"Account created.\nRecovery code: {recovery_code}\nKeep it safe for password reset.",
        )
        self.on_authenticated(user)

    def _guest_login(self) -> None:
        user = self.auth_service.create_guest_user()
        self.on_authenticated(user)

    def _forgot_password(self) -> None:
        dialog = PasswordResetDialog(self.auth_service, self)
        dialog.exec()

    def _issue_recovery_code(self) -> None:
        try:
            code = self.auth_service.issue_recovery_code(self.user_id.text().strip())
        except Exception as exc:
            QMessageBox.warning(self, "Unable to issue recovery code", str(exc))
            return
        QMessageBox.information(self, "Recovery code issued", f"New recovery code: {code}")
