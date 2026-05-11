"""Faculty and admin dashboard for batches and assignments."""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.models.constants import ASSIGNMENT_STATUSES, DEFAULT_BATCH_TYPES, QUIZ_TYPES, SUBJECTS, MINING_TOPICS
from app.services.admin_panel import AdminService
from app.services.faculty_service import FacultyService
from app.ui.assets import apply_optional_wallpaper
from app.ui.components import CardFrame, SectionTitle, show_toast


class FacultyWidget(QWidget):
    def __init__(self, user, faculty_service: FacultyService, admin_service: AdminService) -> None:
        super().__init__()
        self.user = user
        self.faculty_service = faculty_service
        self.admin_service = admin_service
        self._build()
        self.refresh()

    def _build(self) -> None:
        self.setObjectName("adminPage")
        apply_optional_wallpaper(self, "admin_bg.jpg", object_name="adminPage", overlay="rgba(7, 17, 31, 0.82)")
        root = QVBoxLayout(self)
        root.setSpacing(14)
        root.addWidget(SectionTitle("Faculty Command", "Publish disciplined CBT assignments, manage cohorts, and monitor learner submissions"))

        tabs = QTabWidget()
        tabs.addTab(self._batch_tab(), "Batch Management")
        tabs.addTab(self._assignment_tab(), "Assignments")
        tabs.addTab(self._monitor_tab(), "Monitoring")
        root.addWidget(tabs)

    def _batch_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        card = CardFrame()
        form = QFormLayout(card)
        self.batch_name_input = QLineEdit()
        self.batch_name_input.setPlaceholderText("e.g. Mining GATE 2026 Morning Cohort")
        self.batch_type_input = QComboBox()
        self.batch_type_input.addItems(DEFAULT_BATCH_TYPES)
        self.batch_department_input = QLineEdit()
        self.batch_department_input.setPlaceholderText("Department or class group")
        self.batch_description_input = QTextEdit()
        self.batch_description_input.setMaximumHeight(80)
        self.batch_description_input.setPlaceholderText("Short operational notes for this cohort")
        create_btn = QPushButton("Create Learning Cohort")
        create_btn.clicked.connect(self._create_batch)
        form.addRow("Name", self.batch_name_input)
        form.addRow("Type", self.batch_type_input)
        form.addRow("Department", self.batch_department_input)
        form.addRow("Description", self.batch_description_input)
        form.addRow("", create_btn)
        layout.addWidget(card)
        self.batch_list = QListWidget()
        layout.addWidget(self.batch_list)
        return page

    def _assignment_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        card = CardFrame()
        form = QFormLayout(card)
        self.assignment_title_input = QLineEdit()
        self.assignment_title_input.setPlaceholderText("e.g. Ventilation Booster Test")
        self.assignment_batch_input = QComboBox()
        self.assignment_quiz_type = QComboBox()
        self.assignment_quiz_type.addItems(QUIZ_TYPES)
        self.assignment_subject = QComboBox()
        self.assignment_subject.addItems(["Mixed"] + SUBJECTS)
        self.assignment_topic = QComboBox()
        self.assignment_topic.addItems(["Any"] + MINING_TOPICS)
        self.assignment_limit = QSpinBox()
        self.assignment_limit.setRange(5, 100)
        self.assignment_limit.setValue(20)
        self.assignment_status = QComboBox()
        self.assignment_status.addItems(ASSIGNMENT_STATUSES)
        self.assignment_instructions = QTextEdit()
        self.assignment_instructions.setMaximumHeight(80)
        self.assignment_instructions.setPlaceholderText("Exam instructions, scope, and attempt guidance")
        create_btn = QPushButton("Publish CBT Assignment")
        create_btn.clicked.connect(self._create_assignment)
        form.addRow("Title", self.assignment_title_input)
        form.addRow("Batch", self.assignment_batch_input)
        form.addRow("Quiz Type", self.assignment_quiz_type)
        form.addRow("Subject", self.assignment_subject)
        form.addRow("Topic", self.assignment_topic)
        form.addRow("Question Limit", self.assignment_limit)
        form.addRow("Status", self.assignment_status)
        form.addRow("Instructions", self.assignment_instructions)
        form.addRow("", create_btn)
        layout.addWidget(card)
        self.assignment_list = QListWidget()
        self.assignment_list.currentRowChanged.connect(self._refresh_submissions)
        layout.addWidget(self.assignment_list)
        return page

    def _monitor_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.monitor_text = QTextEdit()
        self.monitor_text.setReadOnly(True)
        self.monitor_text.setPlaceholderText("Live cohort intelligence will appear here after assignments are published.")
        layout.addWidget(self.monitor_text)
        self.submission_list = QListWidget()
        layout.addWidget(self.submission_list)
        return page

    def refresh(self) -> None:
        self._refresh_batches()
        self._refresh_assignments()
        overview = self.faculty_service.faculty_overview()
        self.monitor_text.setText(
            "\n".join(f"{key.replace('_', ' ').title()}: {value}" for key, value in overview.items())
        )

    def _refresh_batches(self) -> None:
        self.batch_list.clear()
        self.assignment_batch_input.clear()
        self.assignment_batch_input.addItem("All Learners", None)
        for batch in self.faculty_service.list_batches():
            self.batch_list.addItem(
                QListWidgetItem(f"{batch['name']} | {batch['batch_type']} | members: {batch['member_count']}")
            )
            self.assignment_batch_input.addItem(batch["name"], batch["id"])

    def _refresh_assignments(self) -> None:
        self.assignment_list.clear()
        self._assignments = self.faculty_service.list_assignments()
        for assignment in self._assignments:
            label = (
                f"{assignment['title']} | {assignment['status']} | "
                f"{assignment['batch_name'] or 'All Learners'} | {assignment['quiz_type']}"
            )
            self.assignment_list.addItem(QListWidgetItem(label))
        self._refresh_submissions(self.assignment_list.currentRow())

    def _refresh_submissions(self, index: int) -> None:
        self.submission_list.clear()
        if index < 0 or index >= len(getattr(self, "_assignments", [])):
            return
        assignment = self._assignments[index]
        for submission in self.faculty_service.submissions_summary(assignment["id"]):
            self.submission_list.addItem(
                QListWidgetItem(
                    f"{submission['name']} ({submission['user_id']}) | Score: {submission['score']} | Accuracy: {submission['accuracy']}%"
                )
            )

    def _create_batch(self) -> None:
        if self.user.role not in {"admin", "faculty"}:
            QMessageBox.warning(self, "Access denied", "Only faculty or admin can create batches.")
            return
        self.faculty_service.create_batch(
            self.batch_name_input.text(),
            self.batch_type_input.currentText(),
            self.batch_department_input.text(),
            self.batch_description_input.toPlainText(),
        )
        self.admin_service.log_action(self.user.id, "batch_created", {"name": self.batch_name_input.text()})
        show_toast(self, "Cohort created", "success")
        self.batch_name_input.clear()
        self.batch_department_input.clear()
        self.batch_description_input.clear()
        self.refresh()

    def _create_assignment(self) -> None:
        if self.user.role not in {"admin", "faculty"}:
            QMessageBox.warning(self, "Access denied", "Only faculty or admin can create assignments.")
            return
        self.faculty_service.create_assignment(
            title=self.assignment_title_input.text(),
            created_by=self.user.id,
            quiz_type=self.assignment_quiz_type.currentText(),
            question_limit=self.assignment_limit.value(),
            batch_id=self.assignment_batch_input.currentData(),
            subject=None if self.assignment_subject.currentText() == "Mixed" else self.assignment_subject.currentText(),
            topic=None if self.assignment_topic.currentText() == "Any" else self.assignment_topic.currentText(),
            instructions=self.assignment_instructions.toPlainText(),
            status=self.assignment_status.currentText(),
        )
        self.admin_service.log_action(self.user.id, "assignment_created", {"title": self.assignment_title_input.text()})
        show_toast(self, "Assignment published", "success")
        self.assignment_title_input.clear()
        self.assignment_instructions.clear()
        self.refresh()
