"""Analytics dashboard with charts and performance summaries."""

from __future__ import annotations

from PyQt6.QtWidgets import QGridLayout, QLabel, QTextEdit, QVBoxLayout, QWidget

from app.services.analytics import AnalyticsService
from app.ui.assets import apply_optional_wallpaper
from app.ui.chart_widgets import ChartCard
from app.ui.components import CardFrame, SectionTitle, StatCard


class AnalyticsWidget(QWidget):
    def __init__(self, user, analytics_service: AnalyticsService) -> None:
        super().__init__()
        self.user = user
        self.analytics_service = analytics_service
        self._build()
        self.refresh()

    def _build(self) -> None:
        self.setObjectName("analyticsPage")
        apply_optional_wallpaper(self, "analytics_bg.jpg", object_name="analyticsPage", overlay="rgba(15, 23, 42, 0.78)")
        root = QVBoxLayout(self)
        root.addWidget(SectionTitle("Analytics", "Score trends, subject comparison, and weak-topic heatmap"))

        stats = QGridLayout()
        self.average_card = StatCard("Average Score", "0", accent="#2563EB")
        self.accuracy_card = StatCard("Accuracy", "0%", accent="#22C55E")
        self.speed_card = StatCard("Speed", "0", accent="#F59E0B")
        self.weak_card = StatCard("Weak Topics", "0", accent="#EF4444")
        stats.addWidget(self.average_card, 0, 0)
        stats.addWidget(self.accuracy_card, 0, 1)
        stats.addWidget(self.speed_card, 0, 2)
        stats.addWidget(self.weak_card, 0, 3)
        root.addLayout(stats)

        self.line_chart = ChartCard()
        self.bar_chart = ChartCard()
        self.pie_chart = ChartCard()
        chart_grid = QGridLayout()
        chart_grid.addWidget(self._wrap_chart("Line Chart", self.line_chart), 0, 0)
        chart_grid.addWidget(self._wrap_chart("Bar Chart", self.bar_chart), 0, 1)
        chart_grid.addWidget(self._wrap_chart("Pie Chart", self.pie_chart), 1, 0, 1, 2)
        root.addLayout(chart_grid)

        self.heatmap_text = QTextEdit()
        self.heatmap_text.setReadOnly(True)
        root.addWidget(self._wrap_chart("Weak Topic Heatmap", self.heatmap_text))

    def _wrap_chart(self, title: str, body: QWidget) -> QWidget:
        card = CardFrame()
        layout = QVBoxLayout(card)
        heading = QLabel(title)
        heading.setStyleSheet("font-size: 15px; font-weight: 700;")
        layout.addWidget(heading)
        layout.addWidget(body.canvas if hasattr(body, "canvas") else body)
        return card

    def refresh(self) -> None:
        metrics = self.analytics_service.dashboard_metrics(self.user.id)
        self.average_card.set_value(str(metrics["average_score"]))
        self.accuracy_card.set_value(f"{metrics['accuracy']}%")
        self.speed_card.set_value(str(metrics["speed_qpm"]))
        self.weak_card.set_value(str(len(metrics["weak_topics"])))
        self._plot_line(metrics["trend"])
        self._plot_bar(metrics["subject_progress"])
        self._plot_pie(metrics["topic_heatmap"])
        self.heatmap_text.setText(
            "\n".join(f"{topic}: {count}" for topic, count in metrics["topic_heatmap"].items()) or "No weak-topic data yet."
        )

    def _plot_line(self, trend: list[dict]) -> None:
        axis = self.line_chart.clear_axes()
        axis.plot(range(1, len(trend) + 1), [row["score"] for row in trend], color="#2563EB", linewidth=2.2)
        axis.set_title("Score Trend", color="#F8FAFC")
        axis.grid(color="#334155", alpha=0.3)
        self.line_chart.canvas.draw_idle()

    def _plot_bar(self, subject_progress: dict[str, float]) -> None:
        axis = self.bar_chart.clear_axes()
        axis.bar(subject_progress.keys(), subject_progress.values(), color="#22C55E")
        axis.set_title("Subject Comparison", color="#F8FAFC")
        axis.tick_params(axis="x", rotation=30)
        axis.grid(color="#334155", alpha=0.2, axis="y")
        self.bar_chart.canvas.draw_idle()

    def _plot_pie(self, topic_heatmap: dict[str, int]) -> None:
        axis = self.pie_chart.clear_axes()
        if topic_heatmap:
            axis.pie(topic_heatmap.values(), labels=topic_heatmap.keys(), autopct="%1.0f%%", textprops={"color": "#F8FAFC"})
        axis.set_title("Weak Topic Share", color="#F8FAFC")
        self.pie_chart.canvas.draw_idle()
