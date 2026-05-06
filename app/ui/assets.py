"""Optional asset loading helpers for wallpapers, icons, and photos."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon, QPainter, QPainterPath, QPixmap
from PyQt6.QtWidgets import QApplication, QLabel, QStyle, QWidget

from app.config import DEFAULT_ASSET_DIR, ICONS_DIR, PHOTOS_DIR, WALLPAPERS_DIR


def _first_existing(paths: list[Path]) -> Path | None:
    for path in paths:
        if path.exists() and path.is_file():
            return path
    return None


def wallpaper_path(filename: str) -> Path | None:
    return _first_existing([WALLPAPERS_DIR / filename, DEFAULT_ASSET_DIR / filename])


def photo_path(filename: str) -> Path | None:
    return _first_existing([PHOTOS_DIR / filename, DEFAULT_ASSET_DIR / filename])


def icon_path(filename: str) -> Path | None:
    return _first_existing([ICONS_DIR / filename, DEFAULT_ASSET_DIR / filename])


def application_icon() -> QIcon:
    for filename in ("app.ico", "app.png", "dashboard.png"):
        path = icon_path(filename)
        if path is not None:
            return QIcon(str(path))
    return QIcon()


def optional_icon(
    filename: str,
    *,
    fallback: QStyle.StandardPixmap | None = None,
    widget: QWidget | None = None,
) -> QIcon:
    path = icon_path(filename)
    if path is not None:
        return QIcon(str(path))
    if fallback is None:
        return QIcon()
    style = widget.style() if widget is not None else QApplication.style()
    return style.standardIcon(fallback) if style is not None else QIcon()


def avatar_photo_pixmap(role: str | None, size: int = 48) -> QPixmap:
    candidates = []
    if role:
        candidates.append(f"{role.lower()}_avatar.png")
    candidates.append("default_avatar.png")
    source = _first_existing([path for name in candidates if (path := photo_path(name)) is not None])
    if source is None:
        return QPixmap()
    return circular_photo(source, size)


def circular_photo(path: Path, size: int) -> QPixmap:
    source = QPixmap(str(path))
    if source.isNull():
        return QPixmap()
    scaled = source.scaled(
        size,
        size,
        Qt.AspectRatioMode.KeepAspectRatioByExpanding,
        Qt.TransformationMode.SmoothTransformation,
    )
    target = QPixmap(size, size)
    target.fill(Qt.GlobalColor.transparent)
    painter = QPainter(target)
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        clip = QPainterPath()
        clip.addEllipse(0, 0, size, size)
        painter.setClipPath(clip)
        painter.drawPixmap(0, 0, scaled)
    finally:
        painter.end()
    return target


def apply_optional_wallpaper(
    widget: QWidget,
    filename: str,
    *,
    object_name: str,
    overlay: str = "rgba(15, 23, 42, 0.82)",
    radius: int = 20,
) -> bool:
    path = wallpaper_path(filename)
    if path is None:
        return False
    widget.setObjectName(object_name)
    widget.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    radius_rule = f"border-radius: {radius}px;" if radius else ""
    widget.setStyleSheet(
        "\n".join(
            filter(
                None,
                [
                    widget.styleSheet().strip(),
                    f"""
QWidget#{object_name} {{
    background-color: {overlay};
    background-image: url("{path.as_posix()}");
    background-position: center;
    background-repeat: no-repeat;
    {radius_rule}
}}
""".strip(),
                ],
            )
        )
    )
    return True


def optional_photo_label(filename: str, *, width: int, height: int, rounded: int = 16) -> QLabel:
    label = QLabel()
    label.setFixedSize(width, height)
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    label.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    path = photo_path(filename)
    if path is None:
        label.hide()
        return label
    pixmap = QPixmap(str(path))
    if pixmap.isNull():
        label.hide()
        return label
    label.setPixmap(
        pixmap.scaled(
            width,
            height,
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
    )
    label.setStyleSheet(f"border-radius: {rounded}px; border: 1px solid rgba(148, 163, 184, 0.18);")
    return label
