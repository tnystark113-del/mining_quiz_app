"""Flux theme stylesheet for the Mining Exam Prep desktop app."""

from __future__ import annotations

DARK_THEME = """
QWidget {
    background-color: #07111F;
    color: #F8FAFC;
    font-family: "Segoe UI", "Inter", "Poppins";
    font-size: 12px;
    letter-spacing: 0px;
}
QMainWindow, QDialog {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #07111F, stop:0.55 #0E1A2D, stop:1 #07111F);
}
QLabel {
    background: transparent;
}
QFrame#card, QFrame#heroCard {
    background: rgba(19, 34, 56, 0.88);
    border: 1px solid rgba(0, 212, 255, 0.16);
    border-radius: 16px;
}
QFrame#card:hover, QFrame#heroCard:hover {
    border: 1px solid rgba(47, 107, 255, 0.46);
}
QFrame#heroCard {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 rgba(19, 34, 56, 0.95), stop:1 rgba(14, 26, 45, 0.86));
    border: 1px solid rgba(0, 212, 255, 0.34);
}
QFrame#loadingStrip {
    background: rgba(14, 26, 45, 0.96);
    border: 1px solid rgba(0, 212, 255, 0.24);
    border-radius: 14px;
}
QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateTimeEdit, QListWidget, QTableWidget, QTreeWidget {
    background: rgba(7, 17, 31, 0.88);
    border: 1px solid rgba(148, 163, 184, 0.18);
    border-radius: 12px;
    padding: 8px 10px;
    selection-background-color: #2F6BFF;
    selection-color: #F8FAFC;
}
QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {
    border: 1px solid #00D4FF;
}
QPushButton {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2F6BFF, stop:1 #00A6FF);
    color: #F8FAFC;
    border: 1px solid rgba(0, 212, 255, 0.18);
    border-radius: 12px;
    padding: 10px 16px;
    font-weight: 700;
}
QPushButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #00D4FF, stop:1 #2F6BFF);
    border: 1px solid rgba(248, 250, 252, 0.34);
}
QPushButton:pressed {
    background: #1D4ED8;
}
QPushButton:checked {
    border: 2px solid #00D4FF;
}
QPushButton:disabled {
    background: #132238;
    color: #64748B;
    border: 1px solid rgba(148, 163, 184, 0.10);
}
QLabel#feedbackInfo {
    color: #00D4FF;
    padding: 2px 0;
}
QLabel#feedbackError {
    color: #FCA5A5;
    padding: 2px 0;
}
QToolButton {
    background: rgba(19, 34, 56, 0.9);
    border: 1px solid rgba(0, 212, 255, 0.14);
    border-radius: 12px;
    padding: 8px 12px;
}
QCheckBox, QRadioButton {
    spacing: 8px;
    color: #CBD5E1;
}
QGroupBox {
    border: 1px solid rgba(0, 212, 255, 0.12);
    border-radius: 16px;
    margin-top: 12px;
    padding: 14px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 16px;
    padding: 0 6px;
    color: #94A3B8;
    font-size: 12px;
    font-weight: 700;
}
QHeaderView::section {
    background: #132238;
    color: #CBD5E1;
    border: none;
    padding: 9px;
    font-weight: 700;
}
QTableWidget {
    alternate-background-color: rgba(0, 212, 255, 0.035);
    gridline-color: rgba(148, 163, 184, 0.08);
}
QTableWidget::item {
    padding: 6px;
}
QTableWidget::item:selected {
    background: rgba(47, 107, 255, 0.42);
}
QListWidget::item {
    padding: 10px 12px;
    border-radius: 10px;
    margin: 2px;
}
QListWidget::item:selected, QListWidget::item:hover {
    background: rgba(47, 107, 255, 0.28);
    color: #F8FAFC;
}
QScrollArea {
    border: none;
    background: transparent;
}
QScrollBar:vertical {
    background: transparent;
    width: 10px;
}
QScrollBar::handle:vertical {
    background: rgba(0, 212, 255, 0.34);
    border-radius: 5px;
}
QScrollBar:horizontal {
    background: transparent;
    height: 10px;
}
QScrollBar::handle:horizontal {
    background: rgba(0, 212, 255, 0.34);
    border-radius: 5px;
}
QProgressBar {
    background: rgba(7, 17, 31, 0.92);
    border-radius: 10px;
    border: 1px solid rgba(0, 212, 255, 0.14);
    text-align: center;
    color: #F8FAFC;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #22C55E, stop:1 #00D4FF);
    border-radius: 10px;
}
QTabWidget::pane {
    border: 1px solid rgba(0, 212, 255, 0.12);
    border-radius: 16px;
    background: transparent;
}
QTabBar::tab {
    background: #132238;
    color: #CBD5E1;
    padding: 10px 16px;
    border-top-left-radius: 10px;
    border-top-right-radius: 10px;
    margin-right: 4px;
}
QTabBar::tab:selected {
    background: #2F6BFF;
    color: #F8FAFC;
}
QSplitter::handle {
    background: rgba(0, 212, 255, 0.12);
}
QFrame#toastInfo, QFrame#toastSuccess, QFrame#toastWarning, QFrame#toastError {
    border-radius: 14px;
    border: 1px solid rgba(255, 255, 255, 0.14);
}
QFrame#toastInfo {
    background: rgba(47, 107, 255, 0.96);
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
