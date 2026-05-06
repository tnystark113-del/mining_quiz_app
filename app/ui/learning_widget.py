"""Learning center with concepts, mistakes, revisions, law notes, and calculators."""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.models.constants import CALCULATOR_DEFINITIONS, MINING_TOPICS, SUBJECTS
from app.services.learning_service import LearningService
from app.ui.assets import optional_photo_label
from app.ui.components import CardFrame, SectionTitle


class LearningWidget(QWidget):
    retryWrongRequested = pyqtSignal()
    retryWeakRequested = pyqtSignal()

    def __init__(self, user, learning_service: LearningService) -> None:
        super().__init__()
        self.user = user
        self.learning_service = learning_service
        self._build()
        self.refresh()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.addWidget(SectionTitle("Learning Center", "Concept review, spaced revision, mistake repair, and calculators"))

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_concepts_tab(), "Concepts")
        self.tabs.addTab(self._build_mistakes_tab(), "Mistakes")
        self.tabs.addTab(self._build_revision_tab(), "Revision")
        self.tabs.addTab(self._build_law_tab(), "Law & Safety")
        self.tabs.addTab(self._build_calculator_tab(), "Calculators")
        root.addWidget(self.tabs)

    def _build_concepts_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        controls = QHBoxLayout()
        self.subject_selector = QComboBox()
        self.subject_selector.addItems(SUBJECTS)
        self.topic_selector = QComboBox()
        self.topic_selector.addItems(MINING_TOPICS)
        self.subject_selector.currentTextChanged.connect(self.refresh_concepts)
        self.topic_selector.currentTextChanged.connect(self.refresh_concepts)
        controls.addWidget(self.subject_selector)
        controls.addWidget(self.topic_selector)
        layout.addLayout(controls)
        self.topic_photo = optional_photo_label("mine_ventilation.png", width=220, height=140)
        layout.addWidget(self.topic_photo, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.concept_text = QTextEdit()
        self.concept_text.setReadOnly(True)
        layout.addWidget(self.concept_text)
        return page

    def _build_mistakes_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        row = QHBoxLayout()
        retry_wrong = QPushButton("Retry Wrong Questions")
        retry_wrong.clicked.connect(self.retryWrongRequested.emit)
        retry_weak = QPushButton("Retry Weak Topics")
        retry_weak.clicked.connect(self.retryWeakRequested.emit)
        row.addWidget(retry_wrong)
        row.addWidget(retry_weak)
        layout.addLayout(row)
        self.mistake_list = QListWidget()
        layout.addWidget(self.mistake_list)
        return page

    def _build_revision_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.revision_list = QListWidget()
        self.complete_revision_btn = QPushButton("Mark Selected Revision Completed")
        self.complete_revision_btn.clicked.connect(self._complete_selected_revision)
        layout.addWidget(self.revision_list)
        layout.addWidget(self.complete_revision_btn)
        return page

    def _build_law_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.law_list = QListWidget()
        self.law_notes = QTextEdit()
        self.law_notes.setReadOnly(True)
        self.law_list.currentRowChanged.connect(self._show_law_note)
        layout.addWidget(self.law_list)
        layout.addWidget(self.law_notes)
        return page

    def _build_calculator_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.calc_selector = QComboBox()
        self.calc_selector.addItems(CALCULATOR_DEFINITIONS.keys())
        self.calc_selector.currentTextChanged.connect(self._refresh_calculator_fields)
        layout.addWidget(self.calc_selector)

        self.calc_form_host = QWidget()
        self.calc_form = QFormLayout(self.calc_form_host)
        layout.addWidget(self.calc_form_host)

        self.calc_result = QTextEdit()
        self.calc_result.setReadOnly(True)
        calculate_btn = QPushButton("Calculate")
        calculate_btn.clicked.connect(self._calculate)
        layout.addWidget(calculate_btn)
        layout.addWidget(self.calc_result)
        self._calc_inputs: list[QLineEdit] = []
        self._refresh_calculator_fields()
        return page

    def refresh(self) -> None:
        self.refresh_concepts()
        self._refresh_mistakes()
        self._refresh_revisions()
        self._refresh_law_cards()

    def show_mistakes_tab(self) -> None:
        self.tabs.setCurrentIndex(1)

    def refresh_concepts(self) -> None:
        pack = self.learning_service.topic_study_pack(self.topic_selector.currentText())
        show_photo = "ventilation" in self.topic_selector.currentText().lower()
        self.topic_photo.setVisible(show_photo and self.topic_photo.pixmap() is not None)
        body = [
            f"Title: {pack.get('title', '')}",
            "",
            f"Theory:\n{pack.get('theory', '')}",
            "",
            "Formulas:",
            "\n".join(f"• {item}" for item in pack.get("formulas", [])) or "• None",
            "",
            "Definitions:",
            "\n".join(f"• {item}" for item in pack.get("definitions", [])) or "• None",
            "",
            "Shortcuts:",
            "\n".join(f"• {item}" for item in pack.get("shortcuts", [])) or "• None",
            "",
            "Common Mistakes:",
            "\n".join(f"• {item}" for item in pack.get("common_mistakes", [])) or "• None",
            "",
            f"Law Reference:\n{pack.get('law_reference', '')}",
        ]
        self.concept_text.setText("\n".join(body))

    def _refresh_mistakes(self) -> None:
        self.mistake_list.clear()
        for item in self.learning_service.mistake_summary(self.user.id):
            text = f"{item['topic']} | wrongs: {item['wrong_count']} | retries: {item['retry_count']}\n{item['question_text']}"
            list_item = QListWidgetItem(text)
            list_item.setData(1, item["question_id"])
            self.mistake_list.addItem(list_item)

    def _refresh_revisions(self) -> None:
        self.revision_list.clear()
        for item in self.learning_service.due_revisions(self.user.id):
            text = f"Day {item['stage_day']} revision | {item['topic']}\n{item['question_text']}"
            list_item = QListWidgetItem(text)
            list_item.setData(1, item["id"])
            self.revision_list.addItem(list_item)

    def _complete_selected_revision(self) -> None:
        item = self.revision_list.currentItem()
        if not item:
            QMessageBox.information(self, "Select revision", "Choose a due revision first.")
            return
        self.learning_service.complete_revision(item.data(1))
        self._refresh_revisions()

    def _refresh_law_cards(self) -> None:
        self.law_list.clear()
        self._law_cards = self.learning_service.mining_law_cards()
        for card in self._law_cards:
            self.law_list.addItem(QListWidgetItem(card["topic"]))
        if self._law_cards:
            self.law_list.setCurrentRow(0)

    def _show_law_note(self, index: int) -> None:
        if index < 0 or index >= len(getattr(self, "_law_cards", [])):
            self.law_notes.clear()
            return
        card = self._law_cards[index]
        self.law_notes.setText(f"{card['title']}\n\n{card['summary']}\n\nReference:\n{card['law_reference']}")

    def _refresh_calculator_fields(self) -> None:
        while self.calc_form.rowCount():
            self.calc_form.removeRow(0)
        self._calc_inputs.clear()
        definition = CALCULATOR_DEFINITIONS[self.calc_selector.currentText()]
        for label in definition["fields"]:
            field = QLineEdit()
            self._calc_inputs.append(field)
            self.calc_form.addRow(label, field)

    def _calculate(self) -> None:
        try:
            values = [float(field.text().strip()) for field in self._calc_inputs]
            result = self.learning_service.calculate(self.calc_selector.currentText(), values)
        except Exception as exc:
            QMessageBox.warning(self, "Calculation failed", str(exc))
            return
        self.calc_result.setText(
            f"{result['title']}\nFormula: {result['formula']}\nResult: {result['value']} {result['unit']}\nComputed: {result['computed_at']}"
        )
