"""CBT-style quiz center with durable navigation, autosave, and review workflow."""

from __future__ import annotations

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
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
from app.ui.components import CardFrame, HeroBanner, ProgressCard, SectionTitle, StatCard, StatusChip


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
        self._rendering_question = False

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick_timer)
        self.autosave_timer = QTimer(self)
        self.autosave_timer.setInterval(15000)
        self.autosave_timer.timeout.connect(self.autosave_progress)

        self._build()
        self._install_shortcuts()
        self.refresh_assignments()

    def _build(self) -> None:
        self.setObjectName("quizPage")
        apply_optional_wallpaper(self, "quiz_bg.jpg", object_name="quizPage", overlay="rgba(7, 17, 31, 0.80)")
        root = QVBoxLayout(self)
        root.setSpacing(14)
        root.addWidget(SectionTitle("Quiz Center", "Launch high-performance CBT sessions with review flags, autosave, and real exam navigation"))

        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_setup_page())
        self.stack.addWidget(self._build_exam_page())
        self.stack.addWidget(self._build_results_page())
        root.addWidget(self.stack, 1)

    def _build_setup_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(14)

        top = QHBoxLayout()
        hero = HeroBanner(
            "Launch your next high-performance exam session.",
            "Continue saved tests, repair weak areas, or start a full CBT-style practice run with live progress tracking.",
            chip_text="CBT Exam Mode",
        )
        top.addWidget(hero, 3)

        actions_card = CardFrame()
        actions_layout = QVBoxLayout(actions_card)
        actions_layout.setSpacing(10)
        actions_layout.addWidget(QLabel("Smart Launchpad"))
        self.continue_btn = QPushButton("Continue Saved Exam")
        self.continue_btn.clicked.connect(self.continue_saved_session)
        retry_wrong = QPushButton("Retry Wrong Questions")
        retry_wrong.clicked.connect(self.start_retry_wrong_questions)
        retry_weak = QPushButton("Retry Weak Topics")
        retry_weak.clicked.connect(self.start_retry_weak_topics)
        for button in [self.continue_btn, retry_wrong, retry_weak]:
            actions_layout.addWidget(button)
        actions_layout.addStretch(1)
        top.addWidget(actions_card, 1)
        layout.addLayout(top)

        setup_card = CardFrame()
        setup_layout = QGridLayout(setup_card)
        setup_layout.setColumnStretch(0, 1)
        setup_layout.setColumnStretch(1, 2)

        config_form = QFormLayout()
        config_form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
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

        config_form.addRow("Exam pattern", self.quiz_type)
        config_form.addRow("Subject focus", self.subject)
        config_form.addRow("Topic focus", self.topic)
        config_form.addRow("Question count", self.question_limit)
        config_form.addRow("Faculty assignment", self.assignment_selector)

        start_btn = QPushButton("Start Exam Session")
        start_btn.clicked.connect(self.start_quiz)
        config_form.addRow("", start_btn)

        self.concept_preview = QTextEdit()
        self.concept_preview.setReadOnly(True)
        self.concept_preview.setPlaceholderText("Smart readiness guidance appears here when you choose a topic.")

        setup_layout.addLayout(config_form, 0, 0)
        setup_layout.addWidget(self.concept_preview, 0, 1)
        layout.addWidget(setup_card, 1)
        self._refresh_concept_preview()
        return page

    def _build_exam_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(12)

        header_grid = QGridLayout()
        header_grid.setSpacing(10)
        self.timer_card = StatCard("Time Left", "00:00", accent="#EF4444", subtitle="Autosaved exam clock")
        self.question_count_card = StatCard("Questions", "0", accent="#2F6BFF", subtitle="Total in session")
        self.attempted_card = StatCard("Answered", "0", accent="#22C55E", subtitle="Responses saved")
        self.skipped_card = StatCard("Not Answered", "0", accent="#EF4444", subtitle="Remaining questions")
        self.review_card = StatCard("Review", "0", accent="#8B5CF6", subtitle="Marked questions")
        self.completion_card = StatCard("Completion", "0%", accent="#00D4FF", subtitle="Submission readiness")
        for column, card in enumerate(
            [self.timer_card, self.question_count_card, self.attempted_card, self.skipped_card, self.review_card, self.completion_card]
        ):
            header_grid.addWidget(card, 0, column)
        layout.addLayout(header_grid)

        body = QHBoxLayout()
        body.setSpacing(14)
        navigator_card = CardFrame()
        navigator_card.setMinimumWidth(250)
        navigator_card.setMaximumWidth(360)
        navigator_layout = QVBoxLayout(navigator_card)
        navigator_layout.setSpacing(10)
        navigator_layout.addWidget(QLabel("Question Palette"))
        self.palette_summary = QLabel("Answered 0 | Not Answered 0 | Review 0")
        self.palette_summary.setWordWrap(True)
        self.palette_summary.setStyleSheet("color: #94A3B8;")
        navigator_layout.addWidget(self.palette_summary)

        self.navigator_scroll = QScrollArea()
        self.navigator_scroll.setWidgetResizable(True)
        self.navigator_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        navigator_host = QWidget()
        self.navigator_grid = QGridLayout(navigator_host)
        self.navigator_grid.setSpacing(8)
        self.navigator_scroll.setWidget(navigator_host)
        navigator_layout.addWidget(self.navigator_scroll, 1)

        legend = QGridLayout()
        for index, (label, color) in enumerate(
            [
                ("Answered", "#22C55E"),
                ("Not Answered", "#EF4444"),
                ("Not Visited", "#64748B"),
                ("Review", "#8B5CF6"),
            ]
        ):
            legend.addWidget(StatusChip(label, color), index // 2, index % 2)
        navigator_layout.addLayout(legend)
        body.addWidget(navigator_card, 1)

        self.question_card = CardFrame()
        self.question_card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        question_layout = QVBoxLayout(self.question_card)
        question_layout.setSpacing(12)
        self.session_summary = ProgressCard("Attempt Progress", 0, 1, "#00D4FF")
        question_layout.addWidget(self.session_summary)
        self.autosave_label = QLabel("Autosave ready")
        self.autosave_label.setStyleSheet("color: #94A3B8; font-size: 11px;")
        question_layout.addWidget(self.autosave_label)
        self.question_meta = QLabel("Question")
        self.question_meta.setStyleSheet("color: #94A3B8; font-size: 12px;")
        self.question_text = QLabel("Question text")
        self.question_text.setWordWrap(True)
        self.question_text.setStyleSheet("font-size: 18px; font-weight: 800; color: #F8FAFC;")
        self.scenario_text = QTextEdit()
        self.scenario_text.setReadOnly(True)
        self.scenario_text.setMaximumHeight(118)
        question_layout.addWidget(self.question_meta)
        question_layout.addWidget(self.question_text)
        question_layout.addWidget(self.scenario_text)

        answers_host = QWidget()
        self.answers_layout = QVBoxLayout(answers_host)
        self.answers_layout.setSpacing(8)
        question_layout.addWidget(answers_host)

        numeric_host = QWidget()
        numeric_layout = QFormLayout(numeric_host)
        numeric_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.numeric_input = QLineEdit()
        self.numeric_input.setPlaceholderText("Enter numeric response")
        self.unit_input = QLineEdit()
        self.unit_input.setPlaceholderText("Unit, if required")
        numeric_layout.addRow("Numeric response", self.numeric_input)
        numeric_layout.addRow("Unit", self.unit_input)
        self.numeric_input.textChanged.connect(lambda _text: self.save_current_answer())
        self.unit_input.textChanged.connect(lambda _text: self.save_current_answer())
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
        self.submit_btn = QPushButton("Submit Exam")
        self.submit_btn.clicked.connect(self.submit_current_session)
        for button in [self.mark_review_btn, self.bookmark_btn, self.previous_btn, self.next_btn, self.submit_btn]:
            action_row.addWidget(button)
        question_layout.addStretch(1)
        question_layout.addLayout(action_row)
        body.addWidget(self.question_card, 3)
        layout.addLayout(body, 1)
        return page

    def _build_results_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(SectionTitle("Exam Performance Report", "Review accuracy, weak areas, and answer-level explanations"))
        cards = QHBoxLayout()
        self.result_score_card = StatCard("Score", "0", accent="#2F6BFF")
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
        back_btn = QPushButton("Return to Quiz Center")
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
            QMessageBox.warning(self, "Unable to start exam", str(exc))
            return
        self._open_session(self.current_session)

    def continue_saved_session(self) -> None:
        session = self.quiz_engine.get_active_session_for_user(self.user.id)
        if not session:
            QMessageBox.information(self, "No saved exam", "There is no in-progress exam session for this profile.")
            return
        self.current_session = session
        self._open_session(session)

    def start_retry_wrong_questions(self) -> None:
        question_ids = self.quiz_engine.retry_wrong_question_ids(self.user.id)
        if not question_ids:
            QMessageBox.information(self, "No wrong-question history", "Mistake repair sessions will unlock after completed exams.")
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
            QMessageBox.information(self, "No weak-topic signal", "Weak-topic boosters will appear after your performance history grows.")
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
        state = self.current_session["state"]
        state.setdefault("answers", {})
        state.setdefault("visited", [int(state.get("current_index", 0) or 0)])
        state["current_index"] = self._clamp_index(int(state.get("current_index", 0) or 0))
        self.remaining_sec = int(state.get("remaining_sec", session["duration_limit_sec"]) or session["duration_limit_sec"])
        self.question_count_card.set_value(str(session["total_questions"]))
        self._populate_navigator()
        self.set_current_question(state["current_index"], persist=True)
        self.timer.start(1000)
        self.autosave_timer.start()
        self.stack.setCurrentIndex(1)

    def _populate_navigator(self) -> None:
        self._clear_layout(self.navigator_grid)
        self.question_buttons.clear()
        if not self.current_session:
            return
        for index, _question in enumerate(self.current_session["state"]["questions"]):
            button = QPushButton(str(index + 1))
            button.setMinimumSize(42, 36)
            button.setToolTip(f"Jump to Question {index + 1}")
            button.clicked.connect(lambda checked=False, target=index: self.set_current_question(target))
            row, column = divmod(index, 5)
            self.navigator_grid.addWidget(button, row, column)
            self.question_buttons.append(button)
        self.refresh_palette_styles()

    def set_current_question(self, index: int, *, persist: bool = True) -> None:
        if not self.current_session:
            return
        index = self._clamp_index(index)
        state = self.current_session["state"]
        state["current_index"] = index
        visited = {int(item) for item in state.get("visited", [])}
        visited.add(index)
        state["visited"] = sorted(visited)
        state["remaining_sec"] = self.remaining_sec
        if persist:
            self.current_session = self.quiz_engine.save_session_state(self.current_session["id"], state)
        self._render_question(index)
        self.refresh_palette_styles()
        self._refresh_exam_stats()

    def _render_question(self, index: int) -> None:
        if not self.current_session:
            return
        self._rendering_question = True
        question = self.current_session["state"]["questions"][index]
        answer = self.current_session["state"]["answers"].get(str(question["id"]), {})
        total = len(self.current_session["state"]["questions"])
        self.question_meta.setText(
            f"Question {index + 1} of {total} | {question['subject']} | {question['topic']} | {question['difficulty'].title()} | {question['question_type']}"
        )
        self.question_text.setText(question["question_text"])
        self.scenario_text.setVisible(bool(question.get("scenario_text")))
        self.scenario_text.setText(question.get("scenario_text", ""))

        self._clear_layout(self.answers_layout)
        self.option_buttons.clear()
        if hasattr(self, "answer_group"):
            self.answer_group.deleteLater()
        self.answer_group = QButtonGroup(self)
        self.answer_group.setExclusive(True)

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
                button.clicked.connect(lambda checked=False, key=option["key"]: self.save_current_answer(selected_option=key))
                self.answer_group.addButton(button)
                self.answers_layout.addWidget(button)
                self.option_buttons.append(button)

        self.mark_review_btn.setText("Unmark Review" if answer.get("marked_for_review") else "Mark for Review")
        self.bookmark_btn.setText("Remove Bookmark" if answer.get("is_bookmarked") else "Bookmark")
        self.previous_btn.setEnabled(index > 0)
        self.next_btn.setEnabled(index < total - 1)
        self._rendering_question = False

    def save_current_answer(self, selected_option: str | None = None) -> None:
        if self._rendering_question or not self.current_session:
            return
        question = self._current_question()
        is_numerical = question.get("question_type") == "numerical"
        payload = {
            "current_index": self._current_index(),
            "remaining_sec": self.remaining_sec,
        }
        if selected_option is not None:
            payload["selected_option"] = selected_option
        if is_numerical:
            payload["numeric_answer"] = self.numeric_input.text()
            payload["unit_answer"] = self.unit_input.text()
        self.current_session = self.quiz_engine.record_response(self.current_session["id"], question["id"], **payload)
        self.autosave_label.setText("Answer saved")
        self.refresh_palette_styles()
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
            current_index=self._current_index(),
            remaining_sec=self.remaining_sec,
        )
        self.autosave_label.setText("Review status saved")
        self._render_question(self._current_index())
        self.refresh_palette_styles()
        self._refresh_exam_stats()

    def _toggle_bookmark(self) -> None:
        if not self.current_session:
            return
        question = self._current_question()
        answer = self.current_session["state"]["answers"].get(str(question["id"]), {})
        self.current_session = self.quiz_engine.record_response(
            self.current_session["id"],
            question["id"],
            is_bookmarked=not answer.get("is_bookmarked", False),
            current_index=self._current_index(),
            remaining_sec=self.remaining_sec,
        )
        self.autosave_label.setText("Bookmark saved")
        self._render_question(self._current_index())
        self.refresh_palette_styles()
        self._refresh_exam_stats()

    def _previous_question(self) -> None:
        self.set_current_question(self._current_index() - 1)

    def _next_question(self) -> None:
        self.set_current_question(self._current_index() + 1)

    def _tick_timer(self) -> None:
        if not self.current_session:
            self.timer.stop()
            return
        self.remaining_sec = max(self.remaining_sec - 1, 0)
        self.current_session["state"]["remaining_sec"] = self.remaining_sec
        self.timer_card.set_value(self._format_seconds(self.remaining_sec))
        if self.remaining_sec == 0:
            self.timer.stop()
            self.autosave_timer.stop()
            QMessageBox.information(self, "Time up", "The exam timer has ended. Your saved answers will now be submitted.")
            self.submit_current_session(require_confirmation=False)

    def _refresh_exam_stats(self) -> None:
        if not self.current_session:
            return
        answers = self.current_session["state"].get("answers", {})
        visited = {int(item) for item in self.current_session["state"].get("visited", [])}
        attempted = 0
        bookmarked = 0
        review = 0
        for answer in answers.values():
            if answer.get("selected_option") or answer.get("numeric_answer"):
                attempted += 1
            if answer.get("is_bookmarked"):
                bookmarked += 1
            if answer.get("marked_for_review"):
                review += 1
        total = self.current_session["total_questions"]
        unanswered = max(total - attempted, 0)
        percent = round(attempted / max(total, 1) * 100)
        self.attempted_card.set_value(str(attempted))
        self.skipped_card.set_value(str(unanswered))
        self.review_card.set_value(str(review))
        self.completion_card.set_value(f"{percent}%")
        self.palette_summary.setText(
            f"Answered {attempted} | Not Answered {unanswered} | Review {review} | Visited {len(visited)} | Bookmarks {bookmarked}"
        )
        self.session_summary.update_progress(attempted, total)
        self.timer_card.set_value(self._format_seconds(self.remaining_sec))

    def submit_current_session(self, require_confirmation: bool = True) -> None:
        if not self.current_session:
            return
        if require_confirmation:
            confirm = QMessageBox.question(
                self,
                "Submit exam",
                "Submit this exam now and generate your final performance report?",
            )
            if confirm != QMessageBox.StandardButton.Yes:
                return
        self.timer.stop()
        self.autosave_timer.stop()
        self.current_session["state"]["remaining_sec"] = self.remaining_sec
        self.current_session["state"]["current_index"] = self._current_index()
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
                    f"Exam Pattern: {result['quiz_type']}",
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
                    "Exam shortcuts:",
                    "\n".join(f"- {item}" for item in pack.get("shortcuts", [])) or "- Smart shortcuts will appear as this topic grows.",
                    "",
                    "Common traps:",
                    "\n".join(f"- {item}" for item in pack.get("common_mistakes", [])) or "- Mistake patterns will appear as you practice.",
                ]
            )
        )

    def autosave_progress(self) -> None:
        if not self.current_session:
            return
        self.current_session["state"]["current_index"] = self._current_index()
        self.current_session["state"]["remaining_sec"] = self.remaining_sec
        self.current_session = self.quiz_engine.save_session_state(self.current_session["id"], self.current_session["state"])
        self.autosave_label.setText(f"Autosaved at {self.quiz_engine.db.now()[11:19]}")

    def refresh_palette_styles(self) -> None:
        if not self.current_session:
            return
        for index, button in enumerate(self.question_buttons):
            status = self.question_status(index)
            button.setText(str(index + 1))
            button.setToolTip(f"Question {index + 1}: {status.replace('_', ' ').title()}")
            button.setStyleSheet(self._question_button_style(index, status))

    def question_status(self, index: int) -> str:
        question = self.current_session["state"]["questions"][index]
        answer = self.current_session["state"].get("answers", {}).get(str(question["id"]), {})
        visited = {int(item) for item in self.current_session["state"].get("visited", [])}
        answered = bool(answer.get("selected_option") or answer.get("numeric_answer"))
        review = bool(answer.get("marked_for_review"))
        if answered and review:
            return "answered_review"
        if review:
            return "review"
        if answered:
            return "answered"
        if index in visited:
            return "not_answered"
        return "not_visited"

    def _question_button_style(self, index: int, status: str) -> str:
        colors = {
            "answered": ("#22C55E", "#052E16"),
            "not_answered": ("#EF4444", "#450A0A"),
            "not_visited": ("#64748B", "#111827"),
            "review": ("#8B5CF6", "#2E1065"),
            "answered_review": ("#22C55E", "#4C1D95"),
        }
        primary, secondary = colors[status]
        current = index == self._current_index()
        border = "#00D4FF" if current else "rgba(248, 250, 252, 0.14)"
        width = "3px" if current else "1px"
        return f"""
QPushButton {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {primary}, stop:1 {secondary});
    color: #F8FAFC;
    border: {width} solid {border};
    border-radius: 12px;
    font-weight: 800;
    padding: 7px 6px;
}}
QPushButton:hover {{
    border: 3px solid #00D4FF;
}}
""".strip()

    def _current_question(self) -> dict:
        return self.current_session["state"]["questions"][self._current_index()]

    def _current_index(self) -> int:
        if not self.current_session:
            return 0
        return self._clamp_index(int(self.current_session["state"].get("current_index", 0) or 0))

    def _clamp_index(self, index: int) -> int:
        if not self.current_session:
            return 0
        maximum = max(len(self.current_session["state"].get("questions", [])) - 1, 0)
        return min(max(index, 0), maximum)

    def _install_shortcuts(self) -> None:
        QShortcut(QKeySequence(Qt.Key.Key_Right), self, activated=self._next_question)
        QShortcut(QKeySequence(Qt.Key.Key_Left), self, activated=self._previous_question)
        QShortcut(QKeySequence("R"), self, activated=self._toggle_mark_review)
        QShortcut(QKeySequence("B"), self, activated=self._toggle_bookmark)

    @staticmethod
    def _clear_layout(layout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()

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
