"""Question bank review console with autosave, bulk actions, and approval workflows."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtGui import QColor, QPixmap, QShowEvent
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QStyle,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app import log_major_error, log_minor_error, show_critical_error
from app.config import EXPORT_DIR, QUESTION_BANK_PAGE_SIZE, QUESTION_DRAFT_KEY_TEMPLATE
from app.models.constants import CORRECT_OPTIONS, MINING_TOPICS, QUESTION_DIFFICULTIES, QUESTION_TYPES, STATUS_COLORS, SUBJECTS
from app.services.admin_panel import AdminService
from app.services.notifications import NotificationService
from app.services.question_manager import QuestionManager
from app.ui.assets import optional_icon
from app.ui.components import CardFrame, InlineFeedbackLabel, LoadingStrip, SectionTitle, apply_screen_safe_geometry, show_toast


def _snippet(text: str, limit: int = 90) -> str:
    normalized = " ".join((text or "").split())
    if len(normalized) <= limit:
        return normalized
    return f"{normalized[: limit - 3]}..."


def _question_activity_payload(question: dict) -> dict:
    return {
        "question_id": question["id"],
        "subject": question["subject"],
        "topic": question["topic"],
        "difficulty": question["difficulty"],
        "question_type": question["question_type"],
        "status": question["status"],
        "created_by": question.get("created_by_name", ""),
        "created_by_role": question.get("created_by_role", ""),
    }


class QuestionEditorDialog(QDialog):
    def __init__(
        self,
        user,
        question_manager: QuestionManager,
        admin_service: AdminService,
        notification_service: NotificationService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.user = user
        self.question_manager = question_manager
        self.admin_service = admin_service
        self.notification_service = notification_service
        self.created_question: dict | None = None
        self._loading_draft = False
        self._startup_positioned = False
        self.draft_key = QUESTION_DRAFT_KEY_TEMPLATE.format(user_id=self.user.id)
        self.autosave_timer = QTimer(self)
        self.autosave_timer.setSingleShot(True)
        self.autosave_timer.setInterval(900)
        self.autosave_timer.timeout.connect(self._autosave_draft)
        self.setWindowTitle("New Question")
        self._build()
        self._toggle_question_type_fields()
        self._connect_autosave()
        self._restore_draft_if_available()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(14)
        root.addWidget(SectionTitle("Question Authoring", "Create validated CBT-ready questions with autosave and approval workflow support"))
        self.feedback_label = InlineFeedbackLabel()
        root.addWidget(self.feedback_label)
        self.loading_strip = LoadingStrip("Saving question...")
        root.addWidget(self.loading_strip)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        body = QVBoxLayout(content)
        body.setSpacing(16)
        body.addWidget(self._build_basic_info_card())
        body.addWidget(self._build_question_content_card())
        body.addWidget(self._build_answer_card())
        body.addWidget(self._build_scoring_card())
        body.addWidget(self._build_media_card())
        body.addStretch(1)
        scroll.setWidget(content)
        root.addWidget(scroll)

        button_row = QHBoxLayout()
        button_row.addStretch(1)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("Save")
        save_btn.setIcon(optional_icon("save.png", fallback=QStyle.StandardPixmap.SP_DialogSaveButton, widget=self))
        save_btn.clicked.connect(self._save)
        button_row.addWidget(cancel_btn)
        button_row.addWidget(save_btn)
        root.addLayout(button_row)

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        if self._startup_positioned:
            return
        apply_screen_safe_geometry(self, preferred_width=900, preferred_height=880, min_width=520, min_height=520)
        self._startup_positioned = True

    def _build_basic_info_card(self) -> QWidget:
        card = CardFrame()
        layout = QFormLayout(card)
        self.subject_input = self._editable_combo(SUBJECTS)
        self.topic_input = self._editable_combo(MINING_TOPICS)
        self.difficulty_input = QComboBox()
        self.difficulty_input.addItems(QUESTION_DIFFICULTIES)
        self.question_type_input = QComboBox()
        self.question_type_input.addItems(QUESTION_TYPES)
        self.question_type_input.currentTextChanged.connect(self._toggle_question_type_fields)
        self.tags_input = QLineEdit()
        self.tags_input.setPlaceholderText("Optional tags, comma separated")
        layout.addRow("Basic Info", QLabel("Classify the question for search, analytics, and adaptive practice"))
        layout.addRow("Subject", self.subject_input)
        layout.addRow("Topic", self.topic_input)
        layout.addRow("Difficulty", self.difficulty_input)
        layout.addRow("Question Type", self.question_type_input)
        layout.addRow("Tags", self.tags_input)
        return card

    def _build_question_content_card(self) -> QWidget:
        card = CardFrame()
        layout = QFormLayout(card)
        self.scenario_input = QTextEdit()
        self.scenario_input.setMaximumHeight(110)
        self.question_text_input = QTextEdit()
        self.question_text_input.setMaximumHeight(180)
        self.question_text_input.setPlaceholderText("Enter the full question text.")
        layout.addRow("Question Content", QLabel("Write the exact stem learners will see in the exam panel"))
        layout.addRow("Scenario", self.scenario_input)
        layout.addRow("Question Text", self.question_text_input)
        return card

    def _build_answer_card(self) -> QWidget:
        card = CardFrame()
        layout = QFormLayout(card)
        self.option_a_input = QLineEdit()
        self.option_b_input = QLineEdit()
        self.option_c_input = QLineEdit()
        self.option_d_input = QLineEdit()
        self.correct_option_input = QComboBox()
        self.correct_option_input.addItems(CORRECT_OPTIONS)
        self.numeric_answer_input = QLineEdit()
        self.answer_unit_input = QLineEdit()
        self.tolerance_input = QDoubleSpinBox()
        self.tolerance_input.setRange(0, 1000)
        self.tolerance_input.setDecimals(4)
        self.formula_input = QTextEdit()
        self.formula_input.setMaximumHeight(100)
        layout.addRow("Options / Answers", QLabel("Use options for MCQ/case-study and numeric fields for calculation questions"))
        layout.addRow("Option A", self.option_a_input)
        layout.addRow("Option B", self.option_b_input)
        layout.addRow("Option C", self.option_c_input)
        layout.addRow("Option D", self.option_d_input)
        layout.addRow("Correct Answer", self.correct_option_input)
        layout.addRow("Numeric Answer", self.numeric_answer_input)
        layout.addRow("Answer Unit", self.answer_unit_input)
        layout.addRow("Tolerance", self.tolerance_input)
        layout.addRow("Formula / Solution", self.formula_input)
        return card

    def _build_scoring_card(self) -> QWidget:
        card = CardFrame()
        layout = QFormLayout(card)
        self.marks_input = QDoubleSpinBox()
        self.marks_input.setRange(0.25, 100)
        self.marks_input.setValue(1)
        self.negative_marks_input = QDoubleSpinBox()
        self.negative_marks_input.setRange(0, 100)
        self.negative_marks_input.setValue(0.25)
        self.time_limit_input = QDoubleSpinBox()
        self.time_limit_input.setRange(5, 7200)
        self.time_limit_input.setDecimals(0)
        self.time_limit_input.setValue(60)
        self.explanation_input = QTextEdit()
        self.explanation_input.setMaximumHeight(140)
        layout.addRow("Marks", self.marks_input)
        layout.addRow("Negative Marks", self.negative_marks_input)
        layout.addRow("Time Limit (sec)", self.time_limit_input)
        layout.addRow("Explanation", self.explanation_input)
        return card

    def _build_media_card(self) -> QWidget:
        card = CardFrame()
        layout = QFormLayout(card)
        self.image_path_input = QLineEdit()
        browse_btn = QPushButton("Upload Media")
        browse_btn.clicked.connect(self._browse_image)
        host = QWidget()
        row = QHBoxLayout(host)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.image_path_input)
        row.addWidget(browse_btn)
        helper = QLabel("Optional media. Missing files are skipped safely and never block the exam flow.")
        helper.setStyleSheet("color: #94A3B8;")
        layout.addRow("Media Upload", host)
        layout.addRow("", helper)
        return card

    def _toggle_question_type_fields(self) -> None:
        is_numerical = self.question_type_input.currentText() == "numerical"
        is_case_study = self.question_type_input.currentText() == "case_study"
        for widget in [self.option_a_input, self.option_b_input, self.option_c_input, self.option_d_input, self.correct_option_input]:
            widget.setEnabled(not is_numerical)
        self.numeric_answer_input.setEnabled(is_numerical)
        self.answer_unit_input.setEnabled(is_numerical)
        self.tolerance_input.setEnabled(is_numerical)
        self.formula_input.setEnabled(is_numerical)
        self.scenario_input.setEnabled(is_case_study)
        if not is_case_study and not self._loading_draft:
            self.scenario_input.clear()
        if is_numerical and not self._loading_draft:
            for widget in [self.option_a_input, self.option_b_input, self.option_c_input, self.option_d_input]:
                widget.clear()
        elif not self._loading_draft:
            self.numeric_answer_input.clear()
            self.answer_unit_input.clear()
            self.tolerance_input.setValue(0)
            self.formula_input.clear()

    def _connect_autosave(self) -> None:
        for widget in [
            self.subject_input,
            self.topic_input,
            self.difficulty_input,
            self.question_type_input,
            self.correct_option_input,
        ]:
            widget.currentTextChanged.connect(self._schedule_autosave)
        for widget in [
            self.tags_input,
            self.option_a_input,
            self.option_b_input,
            self.option_c_input,
            self.option_d_input,
            self.numeric_answer_input,
            self.answer_unit_input,
            self.image_path_input,
        ]:
            widget.textChanged.connect(self._schedule_autosave)
        for widget in [self.scenario_input, self.question_text_input, self.formula_input, self.explanation_input]:
            widget.textChanged.connect(self._schedule_autosave)
        for widget in [self.tolerance_input, self.marks_input, self.negative_marks_input, self.time_limit_input]:
            widget.valueChanged.connect(self._schedule_autosave)

    def _schedule_autosave(self) -> None:
        if self._loading_draft:
            return
        self.autosave_timer.start()

    def _autosave_draft(self) -> None:
        if not self._has_meaningful_content():
            return
        try:
            self.question_manager.db.set_setting(self.draft_key, {"saved_at": self.question_manager.db.now(), "payload": self._payload()})
        except Exception as exc:
            log_minor_error(__name__, "_autosave_draft", "Unable to autosave question draft.", exc)

    def _restore_draft_if_available(self) -> None:
        draft = self.question_manager.db.get_setting(self.draft_key, {}) or {}
        payload = draft.get("payload", {})
        if not payload:
            return
        answer = QMessageBox.question(
            self,
            "Restore Draft",
            "An autosaved question draft was found from a previous session. Restore it now?",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._loading_draft = True
        self._load_payload(payload)
        self._loading_draft = False
        self.feedback_label.show_message("Recovered autosaved draft from the last unfinished session.", "info")
        show_toast(self, "Draft restored", "info")

    def _load_payload(self, payload: dict) -> None:
        self.subject_input.setCurrentText(payload.get("subject", ""))
        self.topic_input.setCurrentText(payload.get("topic", ""))
        self.difficulty_input.setCurrentText(payload.get("difficulty", "medium"))
        self.question_type_input.setCurrentText(payload.get("question_type", "mcq"))
        self.tags_input.setText(", ".join(payload.get("tags", [])) if isinstance(payload.get("tags"), list) else str(payload.get("tags", "")))
        self.scenario_input.setText(payload.get("scenario_text", ""))
        self.question_text_input.setText(payload.get("question_text", ""))
        self.option_a_input.setText(payload.get("option_a", ""))
        self.option_b_input.setText(payload.get("option_b", ""))
        self.option_c_input.setText(payload.get("option_c", ""))
        self.option_d_input.setText(payload.get("option_d", ""))
        self.correct_option_input.setCurrentText(payload.get("correct_option", "A"))
        self.numeric_answer_input.setText(payload.get("numeric_answer", ""))
        self.answer_unit_input.setText(payload.get("answer_unit", ""))
        self.tolerance_input.setValue(float(payload.get("tolerance", 0) or 0))
        self.formula_input.setText(payload.get("formula_text", ""))
        self.explanation_input.setText(payload.get("explanation", ""))
        self.marks_input.setValue(float(payload.get("marks", 1) or 1))
        self.negative_marks_input.setValue(float(payload.get("negative_marks", 0.25) or 0.25))
        self.time_limit_input.setValue(float(payload.get("time_limit_sec", 60) or 60))
        self.image_path_input.setText(payload.get("image_path", "") or "")
        self._toggle_question_type_fields()

    def _clear_draft(self) -> None:
        self.question_manager.db.set_setting(self.draft_key, {})

    def _save(self) -> None:
        self.feedback_label.clear_message()
        self.loading_strip.set_loading(True, "Saving question...")
        QApplication.processEvents()
        try:
            question_id = self.question_manager.add_question(self._payload(), created_by=self.user.id)
            question = self.question_manager.get_question(question_id)
            if not question:
                raise ValueError("Question was saved but could not be reloaded.")
        except ValueError as exc:
            self.loading_strip.set_loading(False)
            log_minor_error(__name__, "_save", "Question validation failed.", exc)
            self.feedback_label.show_message(str(exc), "error")
            show_toast(self, str(exc), "warning")
            return
        except Exception as exc:
            self.loading_strip.set_loading(False)
            log_major_error(__name__, "_save", "Unexpected failure while saving question.", exc, "QB-SAVE")
            show_critical_error(self, f"Unable to save the question.\n\n{exc}", error_code="QB-SAVE", retry_callback=self._save)
            return

        self.loading_strip.set_loading(False)
        self._clear_draft()
        action = "question_submitted" if self.user.role == "student" else "question_created"
        self.admin_service.log_action(self.user.id, action, _question_activity_payload(question))
        if self.user.role == "student":
            self.notification_service.broadcast(
                "New Question Submission",
                f"{self.user.name} submitted a new question for approval.",
                "question_bank",
                role="admin",
                priority="high",
            )
            show_toast(self, "Question submitted for approval", "success")
        else:
            self.notification_service.create(
                self.user.id,
                "Saved Successfully",
                "Your question is now available in the approved question bank.",
                "question_bank",
            )
            show_toast(self, "Saved successfully", "success")
        self.created_question = question
        self.accept()

    def _payload(self) -> dict:
        return {
            "subject": self.subject_input.currentText(),
            "topic": self.topic_input.currentText(),
            "difficulty": self.difficulty_input.currentText(),
            "question_type": self.question_type_input.currentText(),
            "question_text": self.question_text_input.toPlainText(),
            "scenario_text": self.scenario_input.toPlainText(),
            "option_a": self.option_a_input.text(),
            "option_b": self.option_b_input.text(),
            "option_c": self.option_c_input.text(),
            "option_d": self.option_d_input.text(),
            "correct_option": self.correct_option_input.currentText(),
            "numeric_answer": self.numeric_answer_input.text(),
            "answer_unit": self.answer_unit_input.text(),
            "tolerance": self.tolerance_input.value(),
            "formula_text": self.formula_input.toPlainText(),
            "explanation": self.explanation_input.toPlainText(),
            "marks": self.marks_input.value(),
            "negative_marks": self.negative_marks_input.value(),
            "time_limit_sec": int(self.time_limit_input.value()),
            "image_path": self.image_path_input.text().strip(),
            "tags": self.tags_input.text(),
        }

    def _has_meaningful_content(self) -> bool:
        payload = self._payload()
        return any(str(value).strip() for key, value in payload.items() if key not in {"tolerance", "negative_marks", "marks", "time_limit_sec"})

    def _browse_image(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select Media", "", "Images (*.png *.jpg *.jpeg *.bmp)")
        if path:
            self.image_path_input.setText(path)

    def reject(self) -> None:
        if not self._has_meaningful_content():
            self._clear_draft()
            super().reject()
            return
        choice = QMessageBox.question(
            self,
            "Close Question Form",
            "Do you want to discard the draft?\n\nChoose 'No' to keep the autosaved draft for crash recovery.",
        )
        if choice == QMessageBox.StandardButton.Yes:
            self._clear_draft()
            super().reject()
        elif choice == QMessageBox.StandardButton.No:
            super().reject()

    @staticmethod
    def _editable_combo(values: list[str]) -> QComboBox:
        combo = QComboBox()
        combo.setEditable(True)
        combo.addItems(values)
        return combo


class QuestionPreviewDialog(QDialog):
    def __init__(
        self,
        user,
        question_manager: QuestionManager,
        admin_service: AdminService,
        notification_service: NotificationService,
        question_id: int,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.user = user
        self.question_manager = question_manager
        self.admin_service = admin_service
        self.notification_service = notification_service
        self.question_id = question_id
        self.question = self.question_manager.get_question(question_id)
        if not self.question:
            raise ValueError("Question not found.")
        self.did_change = False
        self._startup_positioned = False
        self.setWindowTitle(f"Question Preview - #{question_id}")
        self._build()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(14)
        root.addWidget(SectionTitle("Question Preview", "Inspect the full CBT item, explanation, metadata, and approval state"))
        self.feedback_label = InlineFeedbackLabel()
        root.addWidget(self.feedback_label)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        body = QVBoxLayout(content)
        body.setSpacing(16)
        body.addWidget(self._metadata_card())
        body.addWidget(self._content_card())
        body.addWidget(self._answer_card())
        body.addWidget(self._explanation_card())
        media_card = self._media_card()
        if media_card is not None:
            body.addWidget(media_card)
        body.addStretch(1)
        scroll.setWidget(content)
        root.addWidget(scroll)

        button_row = QHBoxLayout()
        button_row.addStretch(1)
        self.delete_btn = QPushButton("Delete Question")
        self.delete_btn.setIcon(optional_icon("delete.png", fallback=QStyle.StandardPixmap.SP_TrashIcon, widget=self))
        self.delete_btn.clicked.connect(self._delete_question)
        self.delete_btn.setVisible(self._can_delete())
        self.approve_btn = QPushButton("Approve Question")
        self.approve_btn.setIcon(optional_icon("approve.png", fallback=QStyle.StandardPixmap.SP_DialogApplyButton, widget=self))
        self.approve_btn.clicked.connect(self._approve_question)
        self.approve_btn.setVisible(self._can_approve())
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.reject)
        button_row.addWidget(self.delete_btn)
        button_row.addWidget(self.approve_btn)
        button_row.addWidget(close_btn)
        root.addLayout(button_row)

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        if self._startup_positioned:
            return
        apply_screen_safe_geometry(self, preferred_width=860, preferred_height=760, min_width=520, min_height=420)
        self._startup_positioned = True

    def _metadata_card(self) -> QWidget:
        card = CardFrame()
        grid = QGridLayout(card)
        grid.addWidget(self._meta_label("Subject", self.question["subject"]), 0, 0)
        grid.addWidget(self._meta_label("Topic", self.question["topic"]), 0, 1)
        grid.addWidget(self._meta_label("Difficulty", self.question["difficulty"]), 0, 2)
        grid.addWidget(self._meta_label("Type", self.question["question_type"]), 1, 0)
        grid.addWidget(self._meta_label("Marks", str(self.question["marks"])), 1, 1)
        grid.addWidget(self._meta_label("Status", self.question["status"].title()), 1, 2)
        added_by = f"{self.question['created_by_name']} ({self.question['created_by_role']})"
        grid.addWidget(self._meta_label("Added By", added_by), 2, 0, 1, 2)
        grid.addWidget(self._meta_label("Created Date", self.question["created_at"]), 2, 2)
        return card

    def _content_card(self) -> QWidget:
        card = CardFrame()
        layout = QVBoxLayout(card)
        layout.addWidget(QLabel("Question Text"))
        layout.addWidget(self._body_label(self.question["question_text"], bold=True))
        if self.question.get("scenario_text"):
            scenario_title = QLabel("Scenario")
            scenario_title.setStyleSheet("color: #94A3B8;")
            layout.addWidget(scenario_title)
            layout.addWidget(self._body_label(self.question["scenario_text"]))
        return card

    def _answer_card(self) -> QWidget:
        card = CardFrame()
        layout = QVBoxLayout(card)
        layout.addWidget(QLabel("Options / Answers"))
        if self.question["question_type"] == "numerical":
            layout.addWidget(self._body_label(f"Correct Answer: {self.question.get('numeric_answer', '')} {self.question.get('answer_unit', '')}".strip()))
            if self.question.get("tolerance"):
                layout.addWidget(self._body_label(f"Tolerance: {self.question['tolerance']}"))
            if self.question.get("formula_text"):
                layout.addWidget(self._body_label(f"Formula / Solution:\n{self.question['formula_text']}"))
            return card

        option_map = [
            ("A", self.question.get("option_a", "")),
            ("B", self.question.get("option_b", "")),
            ("C", self.question.get("option_c", "")),
            ("D", self.question.get("option_d", "")),
        ]
        for key, value in option_map:
            if not value:
                continue
            prefix = "Correct" if key == self.question.get("correct_option") else "Option"
            layout.addWidget(self._body_label(f"{prefix} {key}: {value}"))
        return card

    def _explanation_card(self) -> QWidget:
        card = CardFrame()
        layout = QVBoxLayout(card)
        layout.addWidget(QLabel("Explanation"))
        layout.addWidget(self._body_label(self.question.get("explanation") or "No explanation provided."))
        return card

    def _media_card(self) -> QWidget | None:
        image_path = self.question.get("image_path") or ""
        if not image_path:
            return None
        path = Path(image_path)
        if not path.exists():
            return None
        pixmap = QPixmap(str(path))
        if pixmap.isNull():
            return None
        card = CardFrame()
        layout = QVBoxLayout(card)
        layout.addWidget(QLabel("Media"))
        image = QLabel()
        image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        image.setPixmap(pixmap.scaled(520, 280, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        caption = QLabel(str(path))
        caption.setStyleSheet("color: #94A3B8;")
        caption.setWordWrap(True)
        layout.addWidget(image)
        layout.addWidget(caption)
        return card

    def _approve_question(self) -> None:
        if not self._can_approve():
            message = "Only pending student submissions can be approved by admin."
            log_minor_error(__name__, "_approve_question", message)
            self.feedback_label.show_message(message, "error")
            show_toast(self, message, "warning")
            return
        try:
            question = self.question_manager.approve_student_submission(self.question_id, self.user.id)
        except ValueError as exc:
            log_minor_error(__name__, "_approve_question", "Approval rejected.", exc)
            self.feedback_label.show_message(str(exc), "error")
            show_toast(self, str(exc), "warning")
            return
        except Exception as exc:
            log_major_error(__name__, "_approve_question", "Unexpected approval failure.", exc, "QB-APPROVE")
            show_critical_error(self, f"Unable to approve the question.\n\n{exc}", error_code="QB-APPROVE", retry_callback=self._approve_question)
            return
        self.admin_service.log_action(self.user.id, "question_approved", _question_activity_payload(question))
        creator_id = question.get("created_by")
        if creator_id:
            self.notification_service.create(
                creator_id,
                "Question Approved",
                "Your submitted question has been approved and is now available in the question bank.",
                "question_review",
                priority="high",
            )
        show_toast(self, "Question approved", "success")
        self.did_change = True
        self.accept()

    def _delete_question(self) -> None:
        if not self._can_delete():
            message = "You do not have permission to delete this question."
            log_minor_error(__name__, "_delete_question", message)
            self.feedback_label.show_message(message, "error")
            show_toast(self, message, "warning")
            return
        pending_student = self.question["status"] == "pending" and self.question.get("created_by_role") == "student"
        prompt = (
            "Delete this pending student submission? This will reject it and remove it from the queue."
            if pending_student
            else "Delete this question from the bank?"
        )
        if QMessageBox.question(self, "Confirm delete", prompt) != QMessageBox.StandardButton.Yes:
            return
        try:
            deleted = self.question_manager.delete_question(self.question_id, actor_id=self.user.id)
        except ValueError as exc:
            log_minor_error(__name__, "_delete_question", "Delete request rejected.", exc)
            self.feedback_label.show_message(str(exc), "error")
            show_toast(self, str(exc), "warning")
            return
        except Exception as exc:
            log_major_error(__name__, "_delete_question", "Unexpected delete failure.", exc, "QB-DELETE")
            show_critical_error(self, f"Unable to delete the question.\n\n{exc}", error_code="QB-DELETE", retry_callback=self._delete_question)
            return

        action = "question_rejected" if pending_student else "question_deleted"
        self.admin_service.log_action(self.user.id, action, _question_activity_payload(deleted))
        creator_id = deleted.get("created_by")
        if pending_student and creator_id:
            self.notification_service.create(
                creator_id,
                "Question Review Update",
                "Your submitted question was rejected and removed from the pending approval queue.",
                "question_review",
                priority="high",
            )
        show_toast(self, "Question deleted", "success")
        self.did_change = True
        self.accept()

    def _can_approve(self) -> bool:
        return self.user.role == "admin" and self.question["status"] == "pending" and self.question.get("created_by_role") == "student"

    def _can_delete(self) -> bool:
        if self.user.role == "admin":
            return True
        return self.user.role == "faculty" and self.question.get("created_by") == self.user.id and not (
            self.question["status"] == "pending" and self.question.get("created_by_role") == "student"
        )

    @staticmethod
    def _body_label(text: str, *, bold: bool = False) -> QLabel:
        label = QLabel(text)
        label.setWordWrap(True)
        if bold:
            label.setStyleSheet("font-size: 16px; font-weight: 700; color: #F8FAFC;")
        else:
            label.setStyleSheet("font-size: 13px; color: #CBD5E1;")
        return label

    @staticmethod
    def _meta_label(title: str, value: str) -> QWidget:
        wrapper = QWidget()
        layout = QVBoxLayout(wrapper)
        layout.setContentsMargins(0, 0, 0, 0)
        heading = QLabel(title)
        heading.setStyleSheet("font-size: 11px; color: #94A3B8;")
        content = QLabel(value)
        content.setWordWrap(True)
        content.setStyleSheet("font-size: 13px; font-weight: 600; color: #F8FAFC;")
        layout.addWidget(heading)
        layout.addWidget(content)
        return wrapper


class QuestionBankWidget(QWidget):
    def __init__(
        self,
        user,
        question_manager: QuestionManager,
        admin_service: AdminService,
        notification_service: NotificationService,
    ):
        super().__init__()
        self.user = user
        self.question_manager = question_manager
        self.admin_service = admin_service
        self.notification_service = notification_service
        self.visible_questions: list[dict] = []
        self.current_page = 0
        self.total_results = 0
        self.undo_stack: list[dict] = []
        self.redo_stack: list[dict] = []
        self._build()
        self.refresh_questions()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(16)
        root.addWidget(SectionTitle("Question Bank Command", "Search, approve, preview, export, and recover CBT-ready mining questions"))

        self.info_label = QLabel(self._info_message())
        self.info_label.setWordWrap(True)
        self.info_label.setStyleSheet("color: #94A3B8;")
        root.addWidget(self.info_label)

        self.feedback_label = InlineFeedbackLabel()
        root.addWidget(self.feedback_label)
        self.loading_strip = LoadingStrip("Indexing question bank...")
        root.addWidget(self.loading_strip)

        actions_card = self._build_actions_card()
        if actions_card is not None:
            root.addWidget(actions_card)
        root.addWidget(self._build_filter_card())
        root.addWidget(self._build_table_card(), 1)
        root.addLayout(self._build_footer_row())

    def _build_actions_card(self) -> QWidget:
        card = CardFrame()
        layout = QHBoxLayout(card)
        helper = QLabel("CSV workflows, bulk approval, undo/redo, and production review controls")
        helper.setStyleSheet("color: #94A3B8;")
        layout.addWidget(helper)
        layout.addStretch(1)

        if self._can_manage_csv():
            import_btn = QPushButton("Import CSV")
            import_btn.setIcon(optional_icon("import.png", fallback=QStyle.StandardPixmap.SP_DialogOpenButton, widget=self))
            import_btn.clicked.connect(self._import_csv)
            export_filtered_btn = QPushButton("Export Filtered")
            export_filtered_btn.setIcon(optional_icon("export.png", fallback=QStyle.StandardPixmap.SP_DialogSaveButton, widget=self))
            export_filtered_btn.clicked.connect(self._export_filtered_csv)
            template_btn = QPushButton("Download Template")
            template_btn.setIcon(optional_icon("reports.png", fallback=QStyle.StandardPixmap.SP_FileIcon, widget=self))
            template_btn.clicked.connect(self._export_template_csv)
            layout.addWidget(import_btn)
            layout.addWidget(export_filtered_btn)
            layout.addWidget(template_btn)

        self.undo_btn = QPushButton("Undo")
        self.undo_btn.setIcon(optional_icon("refresh.png", fallback=QStyle.StandardPixmap.SP_ArrowBack, widget=self))
        self.undo_btn.clicked.connect(self._undo_last_action)
        self.redo_btn = QPushButton("Redo")
        self.redo_btn.setIcon(optional_icon("refresh.png", fallback=QStyle.StandardPixmap.SP_ArrowForward, widget=self))
        self.redo_btn.clicked.connect(self._redo_last_action)
        layout.addWidget(self.undo_btn)
        layout.addWidget(self.redo_btn)
        self._refresh_undo_buttons()
        return card

    def _build_filter_card(self) -> QWidget:
        card = CardFrame()
        layout = QVBoxLayout(card)

        row = QHBoxLayout()
        self.keyword_filter = QLineEdit()
        self.keyword_filter.setPlaceholderText("Search stem, explanation, subject, or topic")
        self.tag_filter = QLineEdit()
        self.tag_filter.setPlaceholderText("Filter by tags")
        self.status_filter = QComboBox()
        self.added_by_filter = QComboBox()
        self.subject_filter = QComboBox()
        self.topic_filter = QComboBox()
        self.difficulty_filter = QComboBox()
        self.refresh_btn = QPushButton("Refresh Bank")
        self.refresh_btn.clicked.connect(lambda: self.refresh_questions(reset_page=True))
        clear_btn = QPushButton("Reset Filters")
        clear_btn.clicked.connect(self._clear_filters)

        row.addWidget(self.keyword_filter, 2)
        row.addWidget(self.tag_filter, 1)
        row.addWidget(self.status_filter, 1)
        row.addWidget(self.added_by_filter, 1)
        row.addWidget(self.subject_filter, 1)
        row.addWidget(self.topic_filter, 1)
        row.addWidget(self.difficulty_filter, 1)
        row.addWidget(clear_btn)
        row.addWidget(self.refresh_btn)
        layout.addLayout(row)

        self.keyword_filter.returnPressed.connect(lambda: self.refresh_questions(reset_page=True))
        self.tag_filter.returnPressed.connect(lambda: self.refresh_questions(reset_page=True))
        self.status_filter.currentIndexChanged.connect(lambda: self.refresh_questions(reset_page=True))
        self.added_by_filter.currentIndexChanged.connect(lambda: self.refresh_questions(reset_page=True))
        self.subject_filter.currentIndexChanged.connect(lambda: self.refresh_questions(reset_page=True))
        self.topic_filter.currentIndexChanged.connect(lambda: self.refresh_questions(reset_page=True))
        self.difficulty_filter.currentIndexChanged.connect(lambda: self.refresh_questions(reset_page=True))
        self._configure_status_filter()
        self._configure_role_filter()
        return card

    def _build_table_card(self) -> QWidget:
        card = CardFrame()
        layout = QVBoxLayout(card)

        self.table = QTableWidget(0, 9)
        self.table.setHorizontalHeaderLabels(
            ["ID", "Status", "Added By", "Type", "Subject", "Topic", "Difficulty", "Marks", "Question Preview"]
        )
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.itemDoubleClicked.connect(self._handle_item_double_click)
        self.table.itemSelectionChanged.connect(self._refresh_action_buttons)
        self.table.horizontalHeader().setSectionResizeMode(8, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self.table)

        action_row = QHBoxLayout()
        self.preview_btn = QPushButton("Preview Selected")
        self.preview_btn.setIcon(optional_icon("reports.png", fallback=QStyle.StandardPixmap.SP_FileDialogDetailedView, widget=self))
        self.preview_btn.clicked.connect(self._open_selected_preview)
        self.bulk_approve_btn = QPushButton("Bulk Approve")
        self.bulk_approve_btn.setIcon(optional_icon("approve.png", fallback=QStyle.StandardPixmap.SP_DialogApplyButton, widget=self))
        self.bulk_approve_btn.clicked.connect(self._bulk_approve_selected)
        self.bulk_delete_btn = QPushButton("Bulk Delete")
        self.bulk_delete_btn.setIcon(optional_icon("delete.png", fallback=QStyle.StandardPixmap.SP_TrashIcon, widget=self))
        self.bulk_delete_btn.clicked.connect(self._bulk_delete_selected)
        self.bulk_export_btn = QPushButton("Export Selected")
        self.bulk_export_btn.setIcon(optional_icon("export.png", fallback=QStyle.StandardPixmap.SP_DialogSaveButton, widget=self))
        self.bulk_export_btn.clicked.connect(self._export_selected_csv)
        action_row.addWidget(self.preview_btn)
        action_row.addWidget(self.bulk_approve_btn)
        action_row.addWidget(self.bulk_delete_btn)
        action_row.addWidget(self.bulk_export_btn)
        action_row.addStretch(1)
        layout.addLayout(action_row)

        self.empty_label = QLabel("")
        self.empty_label.setStyleSheet("color: #94A3B8;")
        layout.addWidget(self.empty_label)
        return card

    def _build_footer_row(self) -> QHBoxLayout:
        footer = QHBoxLayout()
        self.page_label = QLabel("Page 1")
        self.page_label.setStyleSheet("color: #94A3B8;")
        self.prev_page_btn = QPushButton("Previous Page")
        self.prev_page_btn.clicked.connect(self._previous_page)
        self.next_page_btn = QPushButton("Next Page")
        self.next_page_btn.clicked.connect(self._next_page)
        footer.addWidget(self.page_label)
        footer.addStretch(1)
        footer.addWidget(self.prev_page_btn)
        footer.addWidget(self.next_page_btn)
        self.new_question_btn = QPushButton("New Question")
        self.new_question_btn.setIcon(optional_icon("quiz.png", fallback=QStyle.StandardPixmap.SP_FileDialogNewFolder, widget=self))
        self.new_question_btn.clicked.connect(self._open_new_question)
        footer.addWidget(self.new_question_btn)
        return footer

    def refresh_questions(self, reset_page: bool = False) -> None:
        if reset_page:
            self.current_page = 0
        self.feedback_label.clear_message()
        self._refresh_filter_options()
        self.loading_strip.set_loading(True, "Indexing question bank...")
        QApplication.processEvents()

        try:
            filters = self._filter_payload()
            self.total_results = self.question_manager.count_search(**filters)
            max_page = max((self.total_results - 1) // QUESTION_BANK_PAGE_SIZE, 0)
            self.current_page = min(self.current_page, max_page)
            self.visible_questions = self.question_manager.search(
                **filters,
                limit=QUESTION_BANK_PAGE_SIZE,
                offset=self.current_page * QUESTION_BANK_PAGE_SIZE,
            )
        except Exception as exc:
            self.loading_strip.set_loading(False)
            log_major_error(__name__, "refresh_questions", "Question search failed.", exc, "QB-SEARCH")
            show_critical_error(self, f"Unable to load the question bank.\n\n{exc}", error_code="QB-SEARCH", retry_callback=self.refresh_questions)
            return

        self.loading_strip.set_loading(False)
        self.table.setRowCount(len(self.visible_questions))
        for row_index, question in enumerate(self.visible_questions):
            row_values = [
                str(question["id"]),
                question["status"].title(),
                f"{question['created_by_name']} ({question['created_by_role']})",
                question["question_type"],
                question["subject"],
                question["topic"],
                question["difficulty"],
                str(question["marks"]),
                _snippet(question["question_text"]),
            ]
            for column_index, value in enumerate(row_values):
                item = QTableWidgetItem(value)
                if column_index == 0:
                    item.setForeground(QColor("#93C5FD"))
                    item.setToolTip("Double-click the Question ID to open the full preview.")
                self.table.setItem(row_index, column_index, item)
            color = STATUS_COLORS.get(question["status"], "#334155")
            status_item = self.table.item(row_index, 1)
            if status_item:
                status_item.setForeground(QColor("#F8FAFC"))
                status_item.setBackground(QColor(color))
        start_item = self.current_page * QUESTION_BANK_PAGE_SIZE + 1 if self.total_results else 0
        end_item = min((self.current_page + 1) * QUESTION_BANK_PAGE_SIZE, self.total_results)
        total_pages = max((self.total_results - 1) // QUESTION_BANK_PAGE_SIZE + 1, 1)
        self.page_label.setText(f"Showing {start_item}-{end_item} of {self.total_results} | Page {self.current_page + 1} / {total_pages}")
        self.prev_page_btn.setEnabled(self.current_page > 0)
        self.next_page_btn.setEnabled(end_item < self.total_results)
        self.empty_label.setText("" if self.visible_questions else "No questions matched the current filters.")
        self._refresh_action_buttons()

    def refresh(self) -> None:
        self.refresh_questions()

    def _refresh_filter_options(self) -> None:
        self._set_combo_items(
            self.subject_filter,
            [("All Subjects", None), *[(value, value) for value in self.question_manager.distinct_values("subject")]],
        )
        self._set_combo_items(
            self.topic_filter,
            [("All Topics", None), *[(value, value) for value in self.question_manager.distinct_values("topic")]],
        )
        self._set_combo_items(
            self.difficulty_filter,
            [("All Difficulty", None), *[(value.title(), value) for value in self.question_manager.distinct_values("difficulty")]],
        )

    def _filter_payload(self) -> dict:
        return {
            "keyword": self.keyword_filter.text().strip(),
            "tag": self.tag_filter.text().strip() or None,
            "subject": self.subject_filter.currentData(),
            "topic": self.topic_filter.currentData(),
            "status": self.status_filter.currentData(),
            "difficulty": self.difficulty_filter.currentData(),
            "creator_role": self.added_by_filter.currentData(),
            "viewer_role": self.user.role,
        }

    def _open_new_question(self) -> None:
        dialog = QuestionEditorDialog(
            self.user,
            self.question_manager,
            self.admin_service,
            self.notification_service,
            self,
        )
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.refresh_questions(reset_page=True)

    def _open_selected_preview(self) -> None:
        question = self._first_selected_question()
        if not question:
            self._minor_feedback("Choose a question first.")
            return
        self._show_preview(question["id"])

    def _show_preview(self, question_id: int) -> None:
        try:
            dialog = QuestionPreviewDialog(
                self.user,
                self.question_manager,
                self.admin_service,
                self.notification_service,
                question_id,
                self,
            )
        except Exception as exc:
            log_minor_error(__name__, "_show_preview", "Unable to open question preview.", exc if isinstance(exc, ValueError) else None)
            QMessageBox.warning(self, "Unable to open preview", str(exc))
            return
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.did_change:
            self.refresh_questions()

    def _handle_item_double_click(self, item: QTableWidgetItem) -> None:
        if item.column() != 0:
            return
        row = item.row()
        if row < 0 or row >= len(self.visible_questions):
            return
        self._show_preview(self.visible_questions[row]["id"])

    def _selected_questions(self) -> list[dict]:
        rows = sorted({item.row() for item in self.table.selectedItems()})
        return [self.visible_questions[row] for row in rows if 0 <= row < len(self.visible_questions)]

    def _first_selected_question(self) -> dict | None:
        selected = self._selected_questions()
        return selected[0] if selected else None

    def _clear_filters(self) -> None:
        self.keyword_filter.clear()
        self.tag_filter.clear()
        self.status_filter.setCurrentIndex(0)
        self.added_by_filter.setCurrentIndex(0)
        self.subject_filter.setCurrentIndex(0)
        self.topic_filter.setCurrentIndex(0)
        self.difficulty_filter.setCurrentIndex(0)
        self.refresh_questions(reset_page=True)

    def _configure_status_filter(self) -> None:
        items = [("Approved", "approved")]
        if self.user.role in {"admin", "faculty"}:
            items.append(("Pending Approval", "pending"))
        self._set_combo_items(self.status_filter, items)

    def _configure_role_filter(self) -> None:
        items = [("All Roles", None), ("Added by Student", "student"), ("Added by Admin", "admin"), ("Added by Faculty", "faculty")]
        self._set_combo_items(self.added_by_filter, items)

    def _refresh_action_buttons(self) -> None:
        selected = self._selected_questions()
        selected_count = len(selected)
        self.preview_btn.setEnabled(selected_count == 1)
        self.bulk_export_btn.setEnabled(self._can_manage_csv() and selected_count > 0)
        self.bulk_approve_btn.setVisible(self.user.role == "admin")
        self.bulk_approve_btn.setEnabled(
            selected_count > 0 and all(item["status"] == "pending" and item.get("created_by_role") == "student" for item in selected)
        )
        self.bulk_delete_btn.setVisible(self.user.role in {"admin", "faculty"})
        self.bulk_delete_btn.setEnabled(selected_count > 0 and any(self._can_delete_question(item) for item in selected))
        self._refresh_undo_buttons()

    def _refresh_undo_buttons(self) -> None:
        if hasattr(self, "undo_btn"):
            self.undo_btn.setEnabled(bool(self.undo_stack))
        if hasattr(self, "redo_btn"):
            self.redo_btn.setEnabled(bool(self.redo_stack))

    def _bulk_approve_selected(self) -> None:
        selected = self._selected_questions()
        if not selected:
            self._minor_feedback("Select at least one pending student question to approve.")
            return
        approved_ids: list[int] = []
        undo_items: list[dict] = []
        for question in selected:
            try:
                updated = self.question_manager.approve_student_submission(question["id"], self.user.id)
            except Exception as exc:
                self._minor_feedback(str(exc))
                continue
            approved_ids.append(question["id"])
            undo_items.append({"id": question["id"], "previous_status": "pending"})
            self.admin_service.log_action(self.user.id, "question_approved", _question_activity_payload(updated))
            if updated.get("created_by"):
                self.notification_service.create(
                    updated["created_by"],
                    "Question Approved",
                    "Your submitted question has been approved.",
                    "question_review",
                    priority="high",
                )
        if not approved_ids:
            return
        self.undo_stack.append({"type": "approve", "items": undo_items})
        self.redo_stack.clear()
        show_toast(self, f"Approved {len(approved_ids)} question(s)", "success")
        self.refresh_questions()

    def _bulk_delete_selected(self) -> None:
        selected = self._selected_questions()
        if not selected:
            self._minor_feedback("Select one or more questions to delete.")
            return
        if QMessageBox.question(self, "Confirm bulk delete", f"Delete {len(selected)} selected question(s)?") != QMessageBox.StandardButton.Yes:
            return
        deleted_snapshots: list[dict] = []
        for question in selected:
            if not self._can_delete_question(question):
                continue
            try:
                deleted = self.question_manager.delete_question(question["id"], actor_id=self.user.id)
            except Exception as exc:
                self._minor_feedback(str(exc))
                continue
            deleted_snapshots.append(deleted)
            action = "question_rejected" if deleted["status"] == "pending" and deleted.get("created_by_role") == "student" else "question_deleted"
            self.admin_service.log_action(self.user.id, action, _question_activity_payload(deleted))
        if not deleted_snapshots:
            return
        self.undo_stack.append({"type": "delete", "items": deleted_snapshots})
        self.redo_stack.clear()
        show_toast(self, f"Deleted {len(deleted_snapshots)} question(s)", "success")
        self.refresh_questions()

    def _undo_last_action(self) -> None:
        if not self.undo_stack:
            self._minor_feedback("There is nothing to undo.")
            return
        action = self.undo_stack.pop()
        try:
            if action["type"] == "delete":
                for snapshot in action["items"]:
                    self.question_manager.restore_question(snapshot)
                show_toast(self, "Delete action undone", "success")
            elif action["type"] == "approve":
                for item in action["items"]:
                    self.question_manager.set_status(item["id"], item["previous_status"])
                show_toast(self, "Approval action undone", "success")
            else:
                self._minor_feedback("Unsupported undo action.")
                return
        except Exception as exc:
            log_major_error(__name__, "_undo_last_action", "Undo failed.", exc, "QB-UNDO")
            show_critical_error(self, f"Unable to undo the last action.\n\n{exc}", error_code="QB-UNDO", retry_callback=self._undo_last_action)
            return
        self.redo_stack.append(action)
        self.refresh_questions()

    def _redo_last_action(self) -> None:
        if not self.redo_stack:
            self._minor_feedback("There is nothing to redo.")
            return
        action = self.redo_stack.pop()
        try:
            if action["type"] == "delete":
                for snapshot in action["items"]:
                    if self.question_manager.get_question(snapshot["id"]):
                        self.question_manager.delete_question(snapshot["id"], actor_id=self.user.id)
                show_toast(self, "Delete action redone", "success")
            elif action["type"] == "approve":
                for item in action["items"]:
                    if self.question_manager.get_question(item["id"]):
                        self.question_manager.approve_student_submission(item["id"], self.user.id)
                show_toast(self, "Approval action redone", "success")
            else:
                self._minor_feedback("Unsupported redo action.")
                return
        except Exception as exc:
            log_major_error(__name__, "_redo_last_action", "Redo failed.", exc, "QB-REDO")
            show_critical_error(self, f"Unable to redo the last action.\n\n{exc}", error_code="QB-REDO", retry_callback=self._redo_last_action)
            return
        self.undo_stack.append(action)
        self.refresh_questions()

    def _import_csv(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import Questions", str(EXPORT_DIR), "CSV Files (*.csv)")
        if not path:
            return
        try:
            inserted = self.question_manager.import_from_csv(Path(path), created_by=self.user.id)
        except Exception as exc:
            log_major_error(__name__, "_import_csv", "CSV import failed.", exc, "QB-IMPORT")
            show_critical_error(self, f"Unable to import the CSV file.\n\n{exc}", error_code="QB-IMPORT", retry_callback=self._import_csv)
            return
        self.admin_service.log_action(self.user.id, "question_import", {"count": inserted, "path": path})
        if self.question_manager.last_import_errors:
            preview = "\n".join(self.question_manager.last_import_errors[:5])
            self.feedback_label.show_message(
                f"Imported {inserted} question(s). Some rows were skipped:\n{preview}",
                "error",
            )
            show_toast(self, f"Imported {inserted} questions with warnings", "warning")
        else:
            show_toast(self, f"Imported {inserted} questions", "success")
        self.refresh_questions(reset_page=True)

    def _export_filtered_csv(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Questions",
            str(EXPORT_DIR / "question_export.csv"),
            "CSV Files (*.csv)",
        )
        if not path:
            return
        try:
            rows = self.question_manager.search(**self._filter_payload())
            self.question_manager.export_to_csv(Path(path), rows=rows)
        except Exception as exc:
            log_major_error(__name__, "_export_filtered_csv", "CSV export failed.", exc, "QB-EXPORT")
            show_critical_error(self, f"Unable to export the filtered questions.\n\n{exc}", error_code="QB-EXPORT", retry_callback=self._export_filtered_csv)
            return
        self.admin_service.log_action(self.user.id, "question_export", {"count": len(rows), "path": path})
        show_toast(self, "Filtered questions exported", "success")

    def _export_selected_csv(self) -> None:
        selected = self._selected_questions()
        if not selected:
            self._minor_feedback("Select one or more questions to export.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Selected Questions",
            str(EXPORT_DIR / "question_selected_export.csv"),
            "CSV Files (*.csv)",
        )
        if not path:
            return
        try:
            self.question_manager.export_to_csv(Path(path), rows=selected)
        except Exception as exc:
            log_major_error(__name__, "_export_selected_csv", "Selected CSV export failed.", exc, "QB-EXPORT")
            show_critical_error(self, f"Unable to export the selected questions.\n\n{exc}", error_code="QB-EXPORT", retry_callback=self._export_selected_csv)
            return
        self.admin_service.log_action(self.user.id, "question_export", {"count": len(selected), "path": path})
        show_toast(self, "Selected questions exported", "success")

    def _export_template_csv(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Download CSV Template",
            str(EXPORT_DIR / "question_template.csv"),
            "CSV Files (*.csv)",
        )
        if not path:
            return
        try:
            self.question_manager.export_template(Path(path))
        except Exception as exc:
            log_major_error(__name__, "_export_template_csv", "Template export failed.", exc, "QB-TEMPLATE")
            show_critical_error(self, f"Unable to create the CSV template.\n\n{exc}", error_code="QB-TEMPLATE", retry_callback=self._export_template_csv)
            return
        self.admin_service.log_action(self.user.id, "question_template_export", {"path": path})
        show_toast(self, "Template downloaded", "success")

    def _previous_page(self) -> None:
        if self.current_page <= 0:
            return
        self.current_page -= 1
        self.refresh_questions()

    def _next_page(self) -> None:
        if (self.current_page + 1) * QUESTION_BANK_PAGE_SIZE >= self.total_results:
            return
        self.current_page += 1
        self.refresh_questions()

    def _minor_feedback(self, message: str) -> None:
        log_minor_error(__name__, "_minor_feedback", message)
        self.feedback_label.show_message(message, "error")
        show_toast(self, message, "warning")

    def _can_manage_csv(self) -> bool:
        return self.user.role in {"admin", "faculty"}

    def _can_delete_question(self, question: dict) -> bool:
        if self.user.role == "admin":
            return True
        return self.user.role == "faculty" and question.get("created_by") == self.user.id and not (
            question["status"] == "pending" and question.get("created_by_role") == "student"
        )

    def _info_message(self) -> str:
        if self.user.role == "student":
            return "Only approved questions are visible here. New submissions are autosaved locally while you type, then moved into the pending approval queue when you save."
        if self.user.role == "faculty":
            return "Approved questions are shown by default. Switch to Pending Approval to review student submissions; only admin can approve them. Bulk export, CSV import, autosave, and undo/redo are enabled."
        return "Approved questions are shown by default. Switch to Pending Approval to review student submissions. Admin can bulk approve, bulk delete, export, undo/redo, and recover operations safely."

    @staticmethod
    def _set_combo_items(combo: QComboBox, items: list[tuple[str, object | None]]) -> None:
        current = combo.currentData()
        combo.blockSignals(True)
        combo.clear()
        for label, value in items:
            combo.addItem(label, value)
        index = combo.findData(current)
        combo.setCurrentIndex(index if index >= 0 else 0)
        combo.blockSignals(False)
