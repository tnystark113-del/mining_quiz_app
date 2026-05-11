"""Matplotlib-backed chart widgets for PyQt pages."""

from __future__ import annotations

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

from app.ui.components import CardFrame


class ChartCard(CardFrame):
    def __init__(self) -> None:
        super().__init__()
        self.figure = Figure(figsize=(4.2, 2.15), facecolor="#132238")
        self.canvas = FigureCanvas(self.figure)
        self.canvas.setMinimumHeight(150)
        self.canvas.setMaximumHeight(260)

    def clear_axes(self):
        self.figure.clear()
        axis = self.figure.add_subplot(111)
        axis.set_facecolor("#132238")
        axis.tick_params(colors="#CBD5E1")
        for spine in axis.spines.values():
            spine.set_color("#2F6BFF")
        return axis
