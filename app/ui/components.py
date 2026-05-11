"""Reusable PyQt UI building blocks for the desktop experience."""

from __future__ import annotations

from PyQt6.QtCore import QEasingCurve, QPoint, QPropertyAnimation, QTimer, Qt
from PyQt6.QtGui import QCursor, QFont, QGuiApplication
from PyQt6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)

from app.ui.assets import avatar_photo_pixmap


class CardFrame(QFrame):
    def __init__(self, object_name: str = "card") -> None:
        super().__init__()
        self.setObjectName(object_name)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)


class SectionTitle(QLabel):
    def __init__(self, title: str, subtitle: str = "") -> None:
        text = title if not subtitle else f"{title}\n<span style='font-size:11px; color:#94A3B8;'>{subtitle}</span>"
        super().__init__(text)
        self.setTextFormat(Qt.TextFormat.RichText)
        self.setWordWrap(True)
        self.setStyleSheet("font-size: 18px; font-weight: 700; color: #F8FAFC;")


class BadgeLabel(QLabel):
    def __init__(self, text: str, color: str = "#2563EB") -> None:
        super().__init__(text)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet(
            f"background: {color}; color: white; padding: 4px 10px; border-radius: 10px; font-size: 11px; font-weight: 600;"
        )


class StatusChip(QLabel):
    def __init__(self, text: str, color: str = "#2F6BFF") -> None:
        super().__init__(text)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet(
            f"background: {color}; color: #F8FAFC; padding: 5px 9px; border-radius: 10px; "
            "font-size: 11px; font-weight: 700;"
        )


class FluxSectionHeader(QWidget):
    def __init__(self, title: str, subtitle: str = "", chip: str = "") -> None:
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        title_stack = QVBoxLayout()
        title_stack.setContentsMargins(0, 0, 0, 0)
        heading = QLabel(title)
        heading.setWordWrap(True)
        heading.setStyleSheet("font-size: 20px; font-weight: 850; color: #F8FAFC;")
        title_stack.addWidget(heading)
        if subtitle:
            body = QLabel(subtitle)
            body.setWordWrap(True)
            body.setStyleSheet("font-size: 12px; color: #94A3B8;")
            title_stack.addWidget(body)
        layout.addLayout(title_stack, 1)
        if chip:
            layout.addWidget(StatusChip(chip, "#2F6BFF"), alignment=Qt.AlignmentFlag.AlignTop)


class CompactMetricCard(CardFrame):
    def __init__(self, title: str, value: str, accent: str = "#00D4FF", subtitle: str = "") -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(5)
        self.title_label = QLabel(title)
        self.title_label.setStyleSheet("color: #94A3B8; font-size: 10px; font-weight: 700; text-transform: uppercase;")
        self.value_label = QLabel(value)
        self.value_label.setStyleSheet(f"color: #F8FAFC; font-size: 19px; font-weight: 850; border-left: 3px solid {accent}; padding-left: 9px;")
        layout.addWidget(self.title_label)
        layout.addWidget(self.value_label)
        if subtitle:
            subtitle_label = QLabel(subtitle)
            subtitle_label.setWordWrap(True)
            subtitle_label.setStyleSheet("color: #94A3B8; font-size: 10px;")
            layout.addWidget(subtitle_label)

    def set_value(self, value: str) -> None:
        self.value_label.setText(value)


class InlineFeedbackLabel(QLabel):
    def __init__(self) -> None:
        super().__init__("")
        self.setWordWrap(True)
        self.hide()

    def show_message(self, message: str, level: str = "info") -> None:
        self.setObjectName("feedbackError" if level == "error" else "feedbackInfo")
        self.setText(message)
        self.show()
        self.style().unpolish(self)
        self.style().polish(self)

    def clear_message(self) -> None:
        self.clear()
        self.hide()


class LoadingStrip(CardFrame):
    def __init__(self, message: str = "Loading...") -> None:
        super().__init__("loadingStrip")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        self.label = QLabel(message)
        self.bar = QProgressBar()
        self.bar.setRange(0, 0)
        self.bar.setFixedWidth(140)
        layout.addWidget(self.label)
        layout.addStretch(1)
        layout.addWidget(self.bar)
        self.hide()

    def set_loading(self, active: bool, message: str = "Loading...") -> None:
        self.label.setText(message)
        self.setVisible(active)


class ToastFrame(QFrame):
    def __init__(self, host: QWidget, message: str, level: str = "info", timeout_ms: int = 2600) -> None:
        super().__init__(host)
        self.host = host
        self.level = level
        self.setObjectName(f"toast{level.title()}")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        label = QLabel(message)
        label.setWordWrap(True)
        layout.addWidget(label)
        self.adjustSize()
        self.raise_()
        self._animate_in()
        QTimer.singleShot(timeout_ms, self.close)

    def _animate_in(self) -> None:
        end_pos = QPoint(max(self.host.width() - self.width() - 20, 20), 20)
        start_pos = QPoint(end_pos.x(), -self.height())
        self.move(start_pos)
        self.anim = QPropertyAnimation(self, b"pos", self)
        self.anim.setDuration(220)
        self.anim.setStartValue(start_pos)
        self.anim.setEndValue(end_pos)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.anim.start()


class StatCard(CardFrame):
    def __init__(self, title: str, value: str, accent: str = "#2563EB", subtitle: str = "") -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        self.title_label = QLabel(title)
        self.title_label.setStyleSheet("color: #94A3B8; font-size: 11px; text-transform: uppercase;")
        self.value_label = QLabel(value)
        self.value_label.setStyleSheet(f"color: #F8FAFC; font-size: 24px; font-weight: 700; border-left: 3px solid {accent}; padding-left: 10px;")
        self.subtitle_label = QLabel(subtitle)
        self.subtitle_label.setStyleSheet("color: #CBD5E1; font-size: 11px;")
        self.subtitle_label.setWordWrap(True)
        layout.addWidget(self.title_label)
        layout.addWidget(self.value_label)
        if subtitle:
            layout.addWidget(self.subtitle_label)

    def set_value(self, value: str) -> None:
        self.value_label.setText(value)


class HeroBanner(CardFrame):
    def __init__(self, title: str, subtitle: str, chip_text: str = "") -> None:
        super().__init__("heroCard")
        layout = QHBoxLayout(self)
        layout.setSpacing(14)
        self.leading_layout = QVBoxLayout()
        self.leading_layout.setContentsMargins(0, 0, 0, 0)
        self.leading_layout.addStretch(1)
        layout.addLayout(self.leading_layout)
        content_layout = QVBoxLayout()
        title_label = QLabel(title)
        title_label.setStyleSheet("font-size: 26px; font-weight: 800; color: #F8FAFC;")
        subtitle_label = QLabel(subtitle)
        subtitle_label.setStyleSheet("font-size: 13px; color: #CBD5E1;")
        subtitle_label.setWordWrap(True)
        content_layout.addWidget(title_label)
        content_layout.addWidget(subtitle_label)
        if chip_text:
            content_layout.addWidget(BadgeLabel(chip_text, "#1D4ED8"), alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addLayout(content_layout, 1)

    def set_leading_widget(self, widget: QWidget | None) -> None:
        while self.leading_layout.count():
            item = self.leading_layout.takeAt(0)
            child = item.widget()
            if child is not None:
                child.setParent(None)
        if widget is None:
            self.leading_layout.addStretch(1)
            return
        self.leading_layout.addWidget(widget, alignment=Qt.AlignmentFlag.AlignTop)
        self.leading_layout.addStretch(1)


class ProgressCard(CardFrame):
    def __init__(self, title: str, current: int, maximum: int, accent: str = "#22C55E") -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        self.label = QLabel(title)
        self.label.setStyleSheet("font-size: 12px; color: #CBD5E1;")
        self.value_label = QLabel(f"{current} / {maximum}")
        self.value_label.setStyleSheet("font-size: 20px; font-weight: 700; color: #F8FAFC;")
        self.bar = QProgressBar()
        self.bar.setRange(0, max(maximum, 1))
        self.bar.setValue(min(current, maximum))
        self.bar.setStyleSheet(
            f"QProgressBar {{ background: #0F172A; border-radius: 8px; height: 14px; border: 1px solid #1E293B; }}"
            f"QProgressBar::chunk {{ background: {accent}; border-radius: 8px; }}"
        )
        layout.addWidget(self.label)
        layout.addWidget(self.value_label)
        layout.addWidget(self.bar)

    def update_progress(self, current: int, maximum: int) -> None:
        self.bar.setRange(0, max(maximum, 1))
        self.bar.setValue(min(current, max(maximum, 1)))
        self.value_label.setText(f"{current} / {maximum}")


def labeled_value(title: str, value: str, color: str = "#F8FAFC") -> QWidget:
    widget = QWidget()
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(0, 0, 0, 0)
    title_label = QLabel(title)
    title_label.setStyleSheet("font-size: 11px; color: #94A3B8;")
    value_label = QLabel(value)
    value_label.setStyleSheet(f"font-size: 14px; font-weight: 600; color: {color};")
    value_label.setWordWrap(True)
    layout.addWidget(title_label)
    layout.addWidget(value_label)
    return widget


def horizontal_badges(values: list[str], color: str = "#2563EB") -> QWidget:
    wrapper = QWidget()
    layout = QHBoxLayout(wrapper)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(6)
    if not values:
        layout.addWidget(BadgeLabel("None", "#334155"))
    for value in values:
        layout.addWidget(BadgeLabel(value, color))
    layout.addStretch(1)
    return wrapper


def avatar_label(name: str, color: str, role: str | None = None) -> QLabel:
    initials = "".join(part[:1].upper() for part in name.split()[:2]) or "M"
    label = QLabel()
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    label.setFixedSize(52, 52)
    label.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
    label.setStyleSheet(
        f"background: {color}; color: white; border-radius: 26px; border: 2px solid rgba(255,255,255,0.12);"
    )
    avatar = avatar_photo_pixmap(role, 48)
    if avatar.isNull():
        label.setText(initials)
    else:
        label.setPixmap(avatar)
    return label


def show_toast(target: QWidget | None, message: str, level: str = "info", timeout_ms: int = 2600) -> None:
    if target is None:
        return
    host = target.window() if target.window() is not None else target
    ToastFrame(host, message, level=level, timeout_ms=timeout_ms)


def fade_in_widget(widget: QWidget, duration_ms: int = 140) -> None:
    widget.setVisible(True)
    effect = QGraphicsOpacityEffect(widget)
    effect.setOpacity(0.0)
    widget.setGraphicsEffect(effect)
    animation = QPropertyAnimation(effect, b"opacity", widget)
    animation.setDuration(duration_ms)
    animation.setStartValue(0.0)
    animation.setEndValue(1.0)
    animation.setEasingCurve(QEasingCurve.Type.OutCubic)

    def clear_effect() -> None:
        widget.setGraphicsEffect(None)

    animation.finished.connect(clear_effect)
    widget._flux_fade_animation = animation
    animation.start()


def screen_available_geometry(widget: QWidget | None) -> object:
    if widget is not None:
        handle = widget.windowHandle()
        if handle is not None and handle.screen() is not None:
            return handle.screen().availableGeometry()
        screen = widget.screen()
        if screen is not None:
            return screen.availableGeometry()
    screen = QGuiApplication.screenAt(QCursor.pos())
    if screen is None:
        screen = QGuiApplication.primaryScreen()
    return screen.availableGeometry() if screen is not None else None


def apply_screen_safe_geometry(
    widget: QWidget,
    *,
    preferred_width: int,
    preferred_height: int,
    min_width: int = 420,
    min_height: int = 320,
    padding: int = 24,
) -> None:
    available = screen_available_geometry(widget)
    if available is None:
        widget.resize(preferred_width, preferred_height)
        return

    def _bounded_dimension(preferred: int, minimum: int, available_size: int) -> int:
        usable = max(available_size - (padding * 2), min(available_size, minimum))
        return max(min(preferred, usable), min(minimum, usable))

    width = _bounded_dimension(preferred_width, min_width, available.width())
    height = _bounded_dimension(preferred_height, min_height, available.height())
    widget.resize(width, height)
    widget.move(
        available.x() + max((available.width() - width) // 2, 0),
        available.y() + max((available.height() - height) // 2, 0),
    )
