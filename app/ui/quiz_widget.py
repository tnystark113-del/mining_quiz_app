"""Real quiz center with session persistence, navigator, timer, and result review."""

from __future__ import annotations

from PyQt6.QtCore import QTimer, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QButtonGroup,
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
    QSpinBox,
    QStackedWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.models.constants import MINING_TOPICS, QUIZ_TYPES, SUBJECTS
from app.services.faculty_service import FacultyService
from app.services.learning_service import LearningService
from app.services.quiz_engine import QuizEngine
from app.ui.assets import apply_optional_wallpaper
from app.ui.components import CardFrame, HeroBanner, ProgressCard, SectionTitle, StatCard


class QuizWidget(QWidget):
    quizCompleted = pyqtSignal()

    def __init__(
        self,
        user,
        quiz_engine: QuizEngine,
        learning_service: LearningService,
        faculty_service: FacultyService,
    ) -> None:
        super().__init__()
        self.user = user
        self.quiz_engine = quiz_engine
        self.learning_service = learning_service
        self.faculty_service = faculty_service
        self.current_session: dict | None = None
        self.current_result: dict | None = None
        self.question_buttons: list[QPushButton] = []
        self.option_buttons: list[QPushButton] = []
        self.remaining_sec = 0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick_timer)
        self._build()
        self.refresh_assignments()

    def _build(self) -> None:
        self.setObjectName("quizPage")
        apply_optional_wallpaper(self, "quiz_bg.jpg", object_name="quizPage", overlay="rgba(15, 23, 42, 0.76)")
        root = QVBoxLayout(self)
        root.addWidget(SectionTitle("Quiz Center", "Live exam mode with bookmarks, review flags, and saved sessions"))

        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_setup_page())
        self.stack.addWidget(self._build_exam_page())
        self.stack.addWidget(self._build_results_page())
        root.addWidget(self.stack)

    def _build_setup_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)

        top = QHBoxLayout()
        top.addWidget(
            HeroBanner(
                "Ready for a focused attempt?",
                "Preview topic concepts, continue saved tests, or launch weak-topic and mistake-repair practice.",
                chip_text="Real Exam Flow",
            ),
            3,
        )
        actions_card = CardFrame()
        actions_layout = QVBoxLayout(actions_card)
        actions_layout.addWidget(QLabel("Smart Entry Points"))
        self.continue_btn = QPushButton("Continue Saved Test")
        self.continue_btn.clicked.connect(self.continue_saved_session)
        retry_wrong = QPushButton("Retry Wrong Questions")
        retry_wrong.clicked.connect(self.start_retry_wrong_questions)
        retry_weak = QPushButton("Retry Weak Topics")
        retry_weak.clicked.connect(self.start_retry_weak_topics)
        actions_layout.addWidget(self.continue_btn)
        actions_layout.addWidget(retry_wrong)
        actions_layout.addWidget(retry_weak)
        top.addWidget(actions_card, 1)
        layout.addLayout(top)

        setup_card = CardFrame()
        setup_layout = QGridLayout(setup_card)

        config_form = QFormLayout()
        self.quiz_type = QComboBox()
        self.quiz_type.addItems(QUIZ_TYPES)
        self.subject = QComboBox()
        self.subject.addItems(["Mixed"] + SUBJECTS)
        self.topic = QComboBox()
        self.topic.addItems(["Any"] + MINING_TOPICS)
        self.question_limit = QSpinBox()
        self.question_limit.setRange(5, 100)
        self.question_limit.setValue(20)
        self.assignment_selector = QComboBox()

        self.topic.currentTextChanged.connect(self._refresh_concept_preview)
        self.subject.currentTextChanged.connect(self._refresh_concept_preview)

        config_form.addRow("Test type", self.quiz_type)
        config_form.addRow("Subject", self.subject)
        config_form.addRow("Topic", self.topic)
        config_form.addRow("Questions", self.question_limit)
        config_form.addRow("Assignment", self.assignment_selector)

        start_btn = QPushButton("Start Quiz")
        start_btn.clicked.connect(self.start_quiz)
        config_form.addRow("", start_btn)

        self.concept_preview = QTextEdit()
        self.concept_preview.setReadOnly(True)

        setup_layout.addLayout(config_form, 0, 0)
        setup_layout.addWidget(self.concept_preview, 0, 1)
        layout.addWidget(setup_card)
        self._refresh_concept_preview()
        return page

    def _build_exam_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)

        header_grid = QGridLayout()
        self.timer_card = StatCard("Timer", "00:00", accent="#EF4444", subtitle="Remaining time")
        self.question_count_card = StatCard("Questions", "0", accent="#2563EB", subtitle="Total in this session")
        self.attempted_card = StatCard("Attempted", "0", accent="#22C55E", subtitle="Answered questions")
        self.skipped_card = StatCard("Skipped", "0", accent="#F97316", subtitle="Still unanswered")
        self.bookmark_card = StatCard("Bookmarked", "0", accent="#F59E0B", subtitle="Saved for review")
        header_grid.addWidget(self.timer_card, 0, 0)
        header_grid.addWidget(self.question_count_card, 0, 1)
        header_grid.addWidget(self.attempted_card, 0, 2)
        header_grid.addWidget(self.skipped_card, 0, 3)
        header_grid.addWidget(self.bookmark_card, 0, 4)
        layout.addLayout(header_grid)

        body = QHBoxLayout()
        navigator_card = CardFrame()
        navigator_layout = QVBoxLayout(navigator_card)
        navigator_layout.addWidget(QLabel("Question Navigator"))
        self.navigator = QListWidget()
        self.navigator.currentRowChanged.connect(self._change_question)
        navigator_layout.addWidget(self.navigator)
        body.addWidget(navigator_card, 1)

        question_card = CardFrame()
        question_layout = QVBoxLayout(question_card)
        self.session_summary = ProgressCard("Attempt Progress", 0, 1, "#2563EB")
        question_layout.addWidget(self.session_summary)
        self.question_meta = QLabel("Question")
        self.question_meta.setStyleSheet("color: #94A3B8; font-size: 12px;")
        self.question_text = QLabel("Question text")
        self.question_text.setWordWrap(True)
        self.question_text.setStyleSheet("font-size: 18px; font-weight: 700; color: #F8FAFC;")
        self.scenario_text = QTextEdit()
        self.scenario_text.setReadOnly(True)
        self.scenario_text.setMaximumHeight(120)
        question_layout.addWidget(self.question_meta)
        question_layout.addWidget(self.question_text)
        question_layout.addWidget(self.scenario_text)

        self.answer_group = QButtonGroup(self)
        answers_host = QWidget()
        self.answers_layout = QVBoxLayout(answers_host)
        question_layout.addWidget(answers_host)

        numeric_host = QWidget()
        numeric_layout = QFormLayout(numeric_host)
        self.numeric_input = QLineEdit()
        self.unit_input = QLineEdit()
        numeric_layout.addRow("Numeric Answer", self.numeric_input)
        numeric_layout.addRow("Unit", self.unit_input)
        self.numeric_input.textChanged.connect(self._save_numeric_answer)
        self.unit_input.textChanged.connect(self._save_numeric_answer)
        self.numeric_host = numeric_host
        question_layout.addWidget(numeric_host)

        action_row = QHBoxLayout()
        self.mark_review_btn = QPushButton("Mark for Review")
        self.mark_review_btn.clicked.connect(self._toggle_mark_review)
        self.bookmark_btn = QPushButton("Bookmark")
        self.bookmark_btn.clicked.connect(self._toggle_bookmark)
        self.previous_btn = QPushButton("Previous")
        self.previous_btn.clicked.connect(self._previous_question)
        self.next_btn = QPushButton("Next")
        self.next_btn.clicked.connect(self._next_question)
        self.submit_btn = QPushButton("Submit Quiz")
        self.submit_btn.clicked.connect(self.submit_current_session)
        for button in [self.mark_review_btn, self.bookmark_btn, self.previous_btn, self.next_btn, self.submit_btn]:
            action_row.addWidget(button)
        question_layout.addLayout(action_row)
        body.addWidget(question_card, 3)
        layout.addLayout(body)
        return page

    def _build_results_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(SectionTitle("Quiz Result", "Review accuracy, weak topics, and wrong answers"))
        cards = QHBoxLayout()
        self.result_score_card = StatCard("Score", "0", accent="#2563EB")
        self.result_accuracy_card = StatCard("Accuracy", "0%", accent="#22C55E")
        self.result_correct_card = StatCard("Correct / Wrong", "0 / 0", accent="#F59E0B")
        cards.addWidget(self.result_score_card)
        cards.addWidget(self.result_accuracy_card)
        cards.addWidget(self.result_correct_card)
        layout.addLayout(cards)
        self.result_summary = QTextEdit()
        self.result_summary.setReadOnly(True)
        self.review_text = QTextEdit()
        self.review_text.setReadOnly(True)
        back_btn = QPushButton("Back to Quiz Center")
        back_btn.clicked.connect(self._return_to_setup)
        layout.addWidget(self.result_summary)
        layout.addWidget(self.review_text)
        layout.addWidget(back_btn)
        return page

    def refresh_assignments(self) -> None:
        self.assignment_selector.clear()
        self.assignment_selector.addItem("No assignment", None)
        for assignment in self.faculty_service.list_assignments(status="active"):
            if assignment.get("batch_id") not in (None, self.user.batch_id):
                continue
            label = assignment["title"]
            if assignment.get("batch_name"):
                label += f" ({assignment['batch_name']})"
            self.assignment_selector.addItem(label, assignment)
        self.continue_btn.setEnabled(self.quiz_engine.get_active_session_for_user(self.user.id) is not None)

    def refresh(self) -> None:
        self.refresh_assignments()

    def start_quiz(self) -> None:
        assignment = self.assignment_selector.currentData()
        question_ids = assignment["question_ids"] if assignment else None
        quiz_type = assignment["quiz_type"] if assignment else self.quiz_type.currentText()
        subject = assignment["subject"] if assignment else self._optional_value(self.subject.currentText(), "Mixed")
        topic = assignment["topic"] if assignment else self._optional_value(self.topic.currentText(), "Any")
        limit = assignment["question_limit"] if assignment else self.question_limit.value()
        try:
            self.current_session = self.quiz_engine.create_session(
                user_id=self.user.id,
                quiz_type=quiz_type,
                subject=subject,
                topic=topic,
                limit=limit,
                question_ids=question_ids,
                assignment_id=assignment["id"] if assignment else None,
            )
        except Exception as exc:
            QMessageBox.warning(self, "Unable to start quiz", str(exc))
            return
        self._open_session(self.current_session)

    def continue_saved_session(self) -> None:
        session = self.quiz_engine.get_active_session_for_user(self.user.id)
        if not session:
            QMessageBox.information(self, "No saved test", "There is no saved in-progress test for this user.")
            return
        self.current_session = session
        self._open_session(session)

    def start_retry_wrong_questions(self) -> None:
        question_ids = self.quiz_engine.retry_wrong_question_ids(self.user.id)
        if not question_ids:
            QMessageBox.information(self, "No wrong questions", "You do not have wrong-question history yet.")
            return
        self.current_session = self.quiz_engine.create_session(
            user_id=self.user.id,
            quiz_type="Mistake Retry",
            limit=len(question_ids),
            question_ids=question_ids,
        )
        self._open_session(self.current_session)

    def start_retry_weak_topics(self) -> None:
        question_ids = self.quiz_engine.weak_topic_question_ids(self.user.id)
        if not question_ids:
            QMessageBox.information(self, "No weak topics", "Build a mistake history first to generate weak-topic tests.")
            return
        self.current_session = self.quiz_engine.create_session(
            user_id=self.user.id,
            quiz_type="Weak Topic Booster",
            limit=len(question_ids),
            question_ids=question_ids,
        )
        self._open_session(self.current_session)

    def _open_session(self, session: dict) -> None:
        self.current_session = session
        self.remaining_sec = session["state"].get("remaining_sec", session["duration_limit_sec"])
        self.question_count_card.set_value(str(session["total_questions"]))
        self._populate_navigator()
        self._refresh_exam_stats()
        self.navigator.setCurrentRow(session["state"].get("current_index", 0))
        self.timer.start(1000)
        self.stack.setCurrentIndex(1)

    def _populate_navigator(self) -> None:
        self.navigator.clear()
        if not self.current_session:
            return
        answers = self.current_session["state"].get("answers", {})
        for index, question in enumerate(self.current_session["state"]["questions"], start=1):
            answer = answers.get(str(question["id"]), {})
            flags = []
            if answer.get("is_bookmarked"):
                flags.append("B")
            if answer.get("marked_for_review"):
                flags.append("R")
            if answer.get("selected_option") or answer.get("numeric_answer"):
                flags.append("A")
            suffix = f" [{' '.join(flags)}]" if flags else ""
            self.navigator.addItem(QListWidgetItem(f"Q{index}{suffix}"))

    def _change_question(self, index: int) -> None:
        if not self.current_session:
            return
        if index < 0 or index >= len(self.current_session["state"]["questions"]):
            return
        self.current_session["state"]["current_index"] = index
        self.quiz_engine.save_session_state(self.current_session["id"], self.current_session["state"])
        self._render_question(index)

    def _render_question(self, index: int) -> None:
        if not self.current_session:
            return
        question = self.current_session["state"]["questions"][index]
        answer = self.current_session["state"]["answers"].get(str(question["id"]), {})
        self.question_meta.setText(
            f"{question['subject']} • {question['topic']} • {question['difficulty'].title()} • {question['question_type']}"
        )
        self.question_text.setText(question["question_text"])
        self.scenario_text.setVisible(bool(question.get("scenario_text")))
        self.scenario_text.setText(question.get("scenario_text", ""))

        while self.answers_layout.count():
            item = self.answers_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        self.option_buttons.clear()

        is_numerical = question.get("question_type") == "numerical"
        self.numeric_host.setVisible(is_numerical)
        if is_numerical:
            self.numeric_input.blockSignals(True)
            self.unit_input.blockSignals(True)
            self.numeric_input.setText(answer.get("numeric_answer", ""))
            self.unit_input.setText(answer.get("unit_answer", ""))
            self.numeric_input.blockSignals(False)
            self.unit_input.blockSignals(False)
        else:
            for option in question.get("shuffled_options", []):
                button = QPushButton(f"{option['key']}. {option['text']}")
                button.setCheckable(True)
                button.setChecked(answer.get("selected_option") == option["key"])
                button.clicked.connect(lambda checked=False, key=option["key"]: self._select_option(key))
                self.answers_layout.addWidget(button)
                self.option_buttons.append(button)

        self.mark_review_btn.setText("Unmark Review" if answer.get("marked_for_review") else "Mark for Review")
        self.bookmark_btn.setText("Remove Bookmark" if answer.get("is_bookmarked") else "Bookmark")
        self._refresh_exam_stats()

    def _select_option(self, option_key: str) -> None:
        if not self.current_session:
            return
        question = self._current_question()
        self.current_session = self.quiz_engine.record_response(
            self.current_session["id"],
            question["id"],
            selected_option=option_key,
            current_index=self.navigator.currentRow(),
            remaining_sec=self.remaining_sec,
        )
        self._populate_navigator()
        self._render_question(self.navigator.currentRow())

    def _save_numeric_answer(self) -> None:
        if not self.current_session or not self.numeric_host.isVisible():
            return
        question = self._current_question()
        self.current_session = self.quiz_engine.record_response(
            self.current_session["id"],
            question["id"],
            numeric_answer=self.numeric_input.text(),
            unit_answer=self.unit_input.text(),
            current_index=self.navigator.currentRow(),
            remaining_sec=self.remaining_sec,
        )
        self._populate_navigator()
        self._refresh_exam_stats()

    def _toggle_mark_review(self) -> None:
        if not self.current_session:
            return
        question = self._current_question()
        answer = self.current_session["state"]["answers"].get(str(question["id"]), {})
        self.current_session = self.quiz_engine.record_response(
            self.current_session["id"],
            question["id"],
            marked_for_review=not answer.get("marked_for_review", False),
            current_index=self.navigator.currentRow(),
            remaining_sec=self.remaining_sec,
        )
        self._populate_navigator()
        self._render_question(self.navigator.currentRow())

    def _toggle_bookmark(self) -> None:
        if not self.current_session:
            return
        question = self._current_question()
        answer = self.current_session["state"]["answers"].get(str(question["id"]), {})
        self.current_session = self.quiz_engine.record_response(
            self.current_session["id"],
            question["id"],
            is_bookmarked=not answer.get("is_bookmarked", False),
            current_index=self.navigator.currentRow(),
            remaining_sec=self.remaining_sec,
        )
        self._populate_navigator()
        self._render_question(self.navigator.currentRow())

    def _previous_question(self) -> None:
        row = max(self.navigator.currentRow() - 1, 0)
        self.navigator.setCurrentRow(row)

    def _next_question(self) -> None:
        row = min(self.navigator.currentRow() + 1, self.navigator.count() - 1)
        self.navigator.setCurrentRow(row)

    def _tick_timer(self) -> None:
        if not self.current_session:
            self.timer.stop()
            return
        self.remaining_sec = max(self.remaining_sec - 1, 0)
        self.timer_card.set_value(self._format_seconds(self.remaining_sec))
        if self.remaining_sec == 0:
            self.timer.stop()
            QMessageBox.information(self, "Time up", "The test time is over. Your answers will now be submitted.")
            self.submit_current_session(require_confirmation=False)

    def _refresh_exam_stats(self) -> None:
        if not self.current_session:
            return
        answers = self.current_session["state"].get("answers", {})
        attempted = 0
        bookmarked = 0
        for answer in answers.values():
            if answer.get("selected_option") or answer.get("numeric_answer"):
                attempted += 1
            if answer.get("is_bookmarked"):
                bookmarked += 1
        self.attempted_card.set_value(str(attempted))
        self.skipped_card.set_value(str(max(self.current_session["total_questions"] - attempted, 0)))
        self.bookmark_card.set_value(str(bookmarked))
        self.session_summary.update_progress(attempted, self.current_session["total_questions"])
        self.timer_card.set_value(self._format_seconds(self.remaining_sec))

    def submit_current_session(self, require_confirmation: bool = True) -> None:
        if not self.current_session:
            return
        if require_confirmation:
            confirm = QMessageBox.question(
                self,
                "Submit quiz",
                "Submit this quiz now and generate the final result?",
            )
            if confirm != QMessageBox.StandardButton.Yes:
                return
        self.timer.stop()
        self.current_session["state"]["remaining_sec"] = self.remaining_sec
        self.quiz_engine.save_session_state(self.current_session["id"], self.current_session["state"])
        self.current_result = self.quiz_engine.submit_session(self.current_session["id"])
        self._show_result(self.current_result)
        self.current_session = None
        self.quizCompleted.emit()
        self.refresh_assignments()

    def _show_result(self, result: dict) -> None:
        self.result_score_card.set_value(str(result["score"]))
        self.result_accuracy_card.set_value(f"{result['accuracy']}%")
        self.result_correct_card.set_value(f"{result['correct_count']} / {result['wrong_count']}")
        self.result_summary.setText(
            "\n".join(
                [
                    f"Quiz Type: {result['quiz_type']}",
                    f"Subject: {result.get('subject') or 'Mixed'}",
                    f"Topic: {result.get('topic') or 'Mixed'}",
                    f"Attempted: {result['correct_count'] + result['wrong_count']}",
                    f"Skipped: {result['skipped_count']}",
                    f"Bookmarked: {result['bookmarked_count']}",
                    f"Weak Topics: {', '.join(result['wrong_topics']) or 'None'}",
                ]
            )
        )
        review_lines = []
        for item in result["answers"]:
            if item["question_type"] == "numerical":
                user_answer = item.get("numeric_answer") or "-"
                correct_answer = item.get("expected_numeric_answer") or "-"
            else:
                user_answer = item.get("selected_option") or "-"
                correct_answer = item.get("correct_option") or "-"
            review_lines.extend(
                [
                    f"{item['topic']} | {'Correct' if item['is_correct'] else 'Wrong'}",
                    item["question_text"],
                    f"Your Answer: {user_answer}",
                    f"Correct Answer: {correct_answer}",
                    f"Explanation: {item['explanation']}",
                    "",
                ]
            )
        self.review_text.setText("\n".join(review_lines))
        self.stack.setCurrentIndex(2)

    def _return_to_setup(self) -> None:
        self.stack.setCurrentIndex(0)
        self.refresh_assignments()

    def _refresh_concept_preview(self) -> None:
        pack = self.learning_service.topic_study_pack(self.topic.currentText())
        self.concept_preview.setText(
            "\n".join(
                [
                    f"{pack.get('title', self.topic.currentText())}",
                    "",
                    pack.get("theory", ""),
                    "",
                    "Shortcuts:",
                    "\n".join(f"• {item}" for item in pack.get("shortcuts", [])) or "• None",
                    "",
                    "Common mistakes:",
                    "\n".join(f"• {item}" for item in pack.get("common_mistakes", [])) or "• None",
                ]
            )
        )

    def _current_question(self) -> dict:
        return self.current_session["state"]["questions"][self.navigator.currentRow()]

    @staticmethod
    def _optional_value(value: str, none_label: str) -> str | None:
        return None if value == none_label else value

    @staticmethod
    def _format_seconds(seconds: int) -> str:
        minutes, secs = divmod(max(seconds, 0), 60)
        hours, minutes = divmod(minutes, 60)
        if hours:
            return f"{hours:02d}:{minutes:02d}:{secs:02d}"
        return f"{minutes:02d}:{secs:02d}"
