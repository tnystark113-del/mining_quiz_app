"""Modern stylesheet helpers for the Mining Exam Prep desktop app."""

from __future__ import annotations

DARK_THEME = """
QWidget {
    background-color: #121826;
    color: #F8FAFC;
    font-family: "Segoe UI";
    font-size: 12px;
}
QMainWindow, QDialog {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0F172A, stop:1 #111827);
}
QLabel {
    background: transparent;
}
QFrame#card, QFrame#heroCard {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #1E293B, stop:1 #172033);
    border: 1px solid rgba(148, 163, 184, 0.12);
    border-radius: 20px;
}
QFrame#heroCard {
    border: 1px solid rgba(37, 99, 235, 0.35);
}
QFrame#loadingStrip {
    background: rgba(30, 41, 59, 0.96);
    border: 1px solid rgba(59, 130, 246, 0.22);
    border-radius: 16px;
}
QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateTimeEdit, QListWidget, QTableWidget, QTreeWidget {
    background: #0F172A;
    border: 1px solid rgba(148, 163, 184, 0.16);
    border-radius: 14px;
    padding: 8px 10px;
    selection-background-color: #1D4ED8;
    selection-color: white;
}
QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {
    border: 1px solid #2563EB;
}
QPushButton {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2563EB, stop:1 #1D4ED8);
    color: white;
    border: none;
    border-radius: 14px;
    padding: 10px 16px;
    font-weight: 600;
}
QPushButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #3B82F6, stop:1 #2563EB);
}
QPushButton:disabled {
    background: #334155;
    color: #94A3B8;
}
QLabel#feedbackInfo {
    color: #93C5FD;
    padding: 2px 0;
}
QLabel#feedbackError {
    color: #FCA5A5;
    padding: 2px 0;
}
QToolButton {
    background: #1E293B;
    border: 1px solid rgba(148, 163, 184, 0.12);
    border-radius: 12px;
    padding: 8px 12px;
}
QCheckBox, QRadioButton {
    spacing: 8px;
}
QGroupBox {
    border: 1px solid rgba(148, 163, 184, 0.10);
    border-radius: 18px;
    margin-top: 12px;
    padding: 14px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 16px;
    padding: 0 6px;
    color: #CBD5E1;
    font-size: 12px;
    font-weight: 700;
}
QHeaderView::section {
    background: #172033;
    color: #CBD5E1;
    border: none;
    padding: 8px;
    font-weight: 600;
}
QTableWidget {
    alternate-background-color: rgba(255, 255, 255, 0.03);
    gridline-color: rgba(148, 163, 184, 0.08);
}
QTableWidget::item:selected {
    background: rgba(37, 99, 235, 0.35);
}
QListWidget::item {
    padding: 10px 12px;
    border-radius: 10px;
    margin: 2px;
}
QListWidget::item:selected, QListWidget::item:hover {
    background: rgba(37, 99, 235, 0.25);
}
QScrollBar:vertical {
    background: transparent;
    width: 10px;
}
QScrollBar::handle:vertical {
    background: rgba(148, 163, 184, 0.35);
    border-radius: 5px;
}
QProgressBar {
    background: #0F172A;
    border-radius: 10px;
    border: 1px solid rgba(148, 163, 184, 0.12);
    text-align: center;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #22C55E, stop:1 #16A34A);
    border-radius: 10px;
}
QTabWidget::pane {
    border: 1px solid rgba(148, 163, 184, 0.12);
    border-radius: 18px;
    background: transparent;
}
QTabBar::tab {
    background: #172033;
    color: #CBD5E1;
    padding: 10px 16px;
    border-top-left-radius: 12px;
    border-top-right-radius: 12px;
    margin-right: 4px;
}
QTabBar::tab:selected {
    background: #2563EB;
    color: white;
}
QSplitter::handle {
    background: rgba(148, 163, 184, 0.10);
}
QFrame#toastInfo, QFrame#toastSuccess, QFrame#toastWarning, QFrame#toastError {
    border-radius: 14px;
    border: 1px solid rgba(255, 255, 255, 0.12);
}
QFrame#toastInfo {
    background: rgba(37, 99, 235, 0.95);
}
QFrame#toastSuccess {
    background: rgba(34, 197, 94, 0.95);
}
QFrame#toastWarning {
    background: rgba(245, 158, 11, 0.95);
}
QFrame#toastError {
    background: rgba(239, 68, 68, 0.96);
}
"""

LIGHT_THEME = DARK_THEME
