"""Redesigned live dashboard for Mining Exam Prep."""

from __future__ import annotations

import random

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.models.constants import APP_BADGES, MOTIVATIONAL_LINES
from app.services.analytics import AnalyticsService
from app.services.leaderboard import LeaderboardService
from app.services.notifications import NotificationService
from app.ui.assets import apply_optional_wallpaper
from app.ui.chart_widgets import ChartCard
from app.ui.components import HeroBanner, ProgressCard, SectionTitle, StatCard, avatar_label


class DashboardWidget(QWidget):
    quickActionRequested = pyqtSignal(str)

    def __init__(
        self,
        user,
        analytics_service: AnalyticsService,
        leaderboard_service: LeaderboardService,
        notification_service: NotificationService,
    ) -> None:
        super().__init__()
        self.user = user
        self.analytics_service = analytics_service
        self.leaderboard_service = leaderboard_service
        self.notification_service = notification_service
        self._build()
        self.refresh()

    def _build(self) -> None:
        self.setObjectName("dashboardPage")
        apply_optional_wallpaper(self, "dashboard_bg.jpg", object_name="dashboardPage", overlay="rgba(7, 17, 31, 0.76)")
        root = QVBoxLayout(self)
        root.setSpacing(14)

        hero_row = QHBoxLayout()
        hero = HeroBanner(
            f"Welcome back, {self.user.name}",
            "Master mining concepts with intelligent practice, real exam simulation, and sharp weak-area recovery.",
            chip_text=self.user.role.title(),
        )
        hero.set_leading_widget(avatar_label(self.user.name, self.user.avatar_color, self.user.role))
        hero_row.addWidget(hero, 3)
        self.goal_card = ProgressCard("Daily Goal", 0, max(self.user.daily_goal, 1), "#22C55E")
        hero_row.addWidget(self.goal_card, 1)
        root.addLayout(hero_row)

        stats_grid = QGridLayout()
        self.rank_card = StatCard("Rank", "-", accent="#F59E0B", subtitle="Leaderboard position")
        self.xp_card = StatCard("XP", "0", accent="#8B5CF6", subtitle="Experience points earned")
        self.streak_card = StatCard("Streak", "0", accent="#22C55E", subtitle="Consecutive active days")
        self.tests_card = StatCard("Tests", "0", accent="#2563EB", subtitle="Completed quiz attempts")
        stats_grid.addWidget(self.rank_card, 0, 0)
        stats_grid.addWidget(self.xp_card, 0, 1)
        stats_grid.addWidget(self.streak_card, 0, 2)
        stats_grid.addWidget(self.tests_card, 0, 3)
        root.addLayout(stats_grid)

        quick_actions_title = SectionTitle("Command Center", "Jump straight into your next high-value practice action")
        root.addWidget(quick_actions_title)
        action_row = QHBoxLayout()
        for label, action_name in [
            ("Start Exam", "start_quiz"),
            ("Resume Session", "continue_quiz"),
            ("Repair Mistakes", "review_mistakes"),
            ("View Rankings", "leaderboard"),
        ]:
            button = QPushButton(label)
            button.clicked.connect(lambda checked=False, action=action_name: self.quickActionRequested.emit(action))
            action_row.addWidget(button)
        root.addLayout(action_row)

        content_grid = QGridLayout()

        self.recent_tests = QTableWidget(0, 4)
        self.recent_tests.setHorizontalHeaderLabels(["Date", "Quiz", "Score", "Accuracy"])
        self.recent_tests.verticalHeader().setVisible(False)
        self.recent_tests.horizontalHeader().setStretchLastSection(True)

        self.weak_topics_label = QLabel()
        self.weak_topics_label.setWordWrap(True)
        self.achievements_label = QLabel()
        self.achievements_label.setWordWrap(True)
        self.motivation_label = QLabel()
        self.motivation_label.setWordWrap(True)
        self.notifications_label = QLabel()
        self.notifications_label.setWordWrap(True)

        content_grid.addWidget(self._section_card("Recent Exam History", self.recent_tests), 0, 0, 1, 2)
        content_grid.addWidget(self._section_card("Weak Topic Radar", self.weak_topics_label), 0, 2)
        content_grid.addWidget(self._section_card("Achievement Track", self.achievements_label), 0, 3)
        content_grid.addWidget(self._section_card("Smart Recommendation", self.motivation_label), 1, 2)
        content_grid.addWidget(self._section_card("Priority Alerts", self.notifications_label), 1, 3)

        self.score_chart = ChartCard()
        self.accuracy_chart = ChartCard()
        self.subject_chart = ChartCard()
        content_grid.addWidget(self._section_card("Score Velocity", self.score_chart.canvas), 1, 0)
        content_grid.addWidget(self._section_card("Accuracy Curve", self.accuracy_chart.canvas), 1, 1)
        content_grid.addWidget(self._section_card("Subject Mastery", self.subject_chart.canvas), 2, 0, 1, 2)
        root.addLayout(content_grid)

    def _section_card(self, title: str, body: QWidget) -> QWidget:
        from app.ui.components import CardFrame  # local import to avoid circular import in type checking

        card = CardFrame()
        layout = QVBoxLayout(card)
        heading = QLabel(title)
        heading.setStyleSheet("font-size: 15px; font-weight: 700; color: #F8FAFC;")
        layout.addWidget(heading)
        layout.addWidget(body)
        return card

    def refresh(self) -> None:
        self.leaderboard_service.refresh()
        analytics = self.analytics_service.dashboard_metrics(self.user.id)
        rank = self.leaderboard_service.user_rank(self.user.id) or "-"
        self.rank_card.set_value(str(rank))
        self.xp_card.set_value(str(analytics["xp"]))
        self.streak_card.set_value(str(analytics["streak"]))
        self.tests_card.set_value(str(analytics["tests_attempted"]))
        self.goal_card.update_progress(analytics["goal_progress"], analytics["daily_goal"])

        self._populate_recent_tests(analytics["recent_tests"])
        self.weak_topics_label.setText("\n".join(f"- {topic}" for topic in analytics["weak_topics"]) or "Smart revision insights will appear here as you progress.")
        self.achievements_label.setText(", ".join(APP_BADGES[: min(len(analytics["recent_tests"]) + 1, len(APP_BADGES))]))
        self.motivation_label.setText(random.choice(MOTIVATIONAL_LINES))
        notifications = self.notification_service.unread_for_user(self.user.id)
        self.notifications_label.setText(
            "\n\n".join(f"{item['title']}\n{item['body']}" for item in notifications[:4]) or "No priority alerts right now."
        )
        self._plot_score_trend(analytics["trend"])
        self._plot_accuracy_trend(analytics["accuracy_progress"])
        self._plot_subject_performance(analytics["subject_progress"])

    def _populate_recent_tests(self, rows: list[dict]) -> None:
        self.recent_tests.setRowCount(len(rows))
        for row_index, row in enumerate(rows):
            values = [row["attempted_at"], row["quiz_type"], str(row["score"]), f"{row['accuracy']}%"]
            for column_index, value in enumerate(values):
                self.recent_tests.setItem(row_index, column_index, QTableWidgetItem(value))

    def _plot_score_trend(self, trend: list[dict]) -> None:
        axis = self.score_chart.clear_axes()
        scores = [entry["score"] for entry in trend]
        axis.plot(range(1, len(scores) + 1), scores, color="#2F6BFF", linewidth=2.2, marker="o")
        axis.set_title("Score Trend", color="#F8FAFC")
        axis.grid(color="#00D4FF", alpha=0.16)
        self.score_chart.canvas.draw_idle()

    def _plot_accuracy_trend(self, trend: list[dict]) -> None:
        axis = self.accuracy_chart.clear_axes()
        values = [entry["accuracy"] for entry in trend]
        axis.fill_between(range(1, len(values) + 1), values, color="#22C55E", alpha=0.35)
        axis.plot(range(1, len(values) + 1), values, color="#22C55E", linewidth=2.2)
        axis.set_title("Accuracy Progress", color="#F8FAFC")
        axis.grid(color="#00D4FF", alpha=0.16)
        self.accuracy_chart.canvas.draw_idle()

    def _plot_subject_performance(self, subject_progress: dict[str, float]) -> None:
        axis = self.subject_chart.clear_axes()
        subjects = list(subject_progress.keys())
        scores = list(subject_progress.values())
        axis.bar(subjects, scores, color="#00D4FF")
        axis.set_title("Subject Performance", color="#F8FAFC")
        axis.tick_params(axis="x", rotation=35)
        axis.grid(color="#00D4FF", alpha=0.14, axis="y")
        self.subject_chart.canvas.draw_idle()
