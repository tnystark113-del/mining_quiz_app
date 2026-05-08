"""Smart asset loading, generation, and fallback helpers."""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QColor,
    QConicalGradient,
    QFont,
    QIcon,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PyQt6.QtWidgets import QApplication, QLabel, QStyle, QWidget

from app import get_logger, log_minor_error
from app.config import ASSETS_DIR, DEFAULT_ASSET_DIR, ICONS_DIR, PHOTOS_DIR, WALLPAPERS_DIR


LOGGER = get_logger(__name__)
_ASSETS_READY = False


@dataclass(frozen=True)
class AssetSpec:
    filename: str
    title: str
    accent: str
    symbol: str = ""


WALLPAPER_SPECS = [
    AssetSpec("dashboard_bg.jpg", "Dashboard", "#38BDF8", "D"),
    AssetSpec("login_bg.jpg", "Mining Exam Prep", "#2563EB", "M"),
    AssetSpec("leaderboard_bg.jpg", "Leaderboard", "#F59E0B", "L"),
    AssetSpec("analytics_bg.jpg", "Analytics", "#22C55E", "A"),
    AssetSpec("quiz_bg.jpg", "Quiz Center", "#60A5FA", "Q"),
    AssetSpec("admin_bg.jpg", "Admin Console", "#8B5CF6", "A"),
]

ICON_SPECS = [
    AssetSpec("dashboard", "Dashboard", "#38BDF8", "D"),
    AssetSpec("quiz", "Quiz", "#60A5FA", "Q"),
    AssetSpec("analytics", "Analytics", "#22C55E", "A"),
    AssetSpec("leaderboard", "Leaderboard", "#F59E0B", "L"),
    AssetSpec("admin", "Admin", "#8B5CF6", "A"),
    AssetSpec("settings", "Settings", "#94A3B8", "S"),
    AssetSpec("login", "Login", "#2563EB", "I"),
    AssetSpec("logout", "Logout", "#EF4444", "O"),
    AssetSpec("refresh", "Refresh", "#38BDF8", "R"),
    AssetSpec("import", "Import", "#22C55E", "I"),
    AssetSpec("export", "Export", "#F59E0B", "E"),
    AssetSpec("reports", "Reports", "#06B6D4", "R"),
    AssetSpec("certificates", "Certificates", "#F59E0B", "C"),
    AssetSpec("notifications", "Notifications", "#38BDF8", "N"),
    AssetSpec("bookmarks", "Bookmarks", "#F97316", "B"),
    AssetSpec("timer", "Timer", "#14B8A6", "T"),
    AssetSpec("achievements", "Achievements", "#FACC15", "W"),
    AssetSpec("users", "Users", "#A78BFA", "U"),
    AssetSpec("learning", "Learning", "#22C55E", "L"),
    AssetSpec("update", "Update", "#60A5FA", "U"),
    AssetSpec("save", "Save", "#22C55E", "S"),
    AssetSpec("delete", "Delete", "#EF4444", "X"),
    AssetSpec("approve", "Approve", "#22C55E", "V"),
    AssetSpec("app", "Mining Exam Prep", "#38BDF8", "M"),
    AssetSpec("taskbar", "Mining Exam Prep", "#38BDF8", "M"),
    AssetSpec("executable", "Mining Exam Prep", "#38BDF8", "M"),
    AssetSpec("installer", "Installer", "#2563EB", "M"),
]

PHOTO_SPECS = [
    AssetSpec("default_avatar.png", "Learner", "#38BDF8", "M"),
    AssetSpec("student_avatar.png", "Student", "#22C55E", "S"),
    AssetSpec("faculty_avatar.png", "Faculty", "#F59E0B", "F"),
    AssetSpec("admin_avatar.png", "Admin", "#8B5CF6", "A"),
    AssetSpec("mine_ventilation.png", "Mine Ventilation", "#38BDF8", "V"),
    AssetSpec("drilling_machine.png", "Drilling Machine", "#F59E0B", "D"),
    AssetSpec("mining_machinery.png", "Mining Machinery", "#60A5FA", "M"),
    AssetSpec("geology_illustration.png", "Geology", "#22C55E", "G"),
]


def ensure_asset_folders() -> None:
    for folder in [ASSETS_DIR, WALLPAPERS_DIR, PHOTOS_DIR, ICONS_DIR, DEFAULT_ASSET_DIR]:
        folder.mkdir(parents=True, exist_ok=True)


def ensure_default_assets(force: bool = False) -> None:
    """Create missing generated assets once per startup."""
    global _ASSETS_READY
    if _ASSETS_READY and not force:
        return
    ensure_asset_folders()
    for spec in WALLPAPER_SPECS:
        path = WALLPAPERS_DIR / spec.filename
        if force or not path.exists():
            _generate_wallpaper(path, spec)
    for spec in ICON_SPECS:
        png_path = ICONS_DIR / f"{spec.filename}.png"
        svg_path = ICONS_DIR / f"{spec.filename}.svg"
        if force or not svg_path.exists():
            _write_icon_svg(svg_path, spec)
        if force or not png_path.exists():
            _generate_icon_png(png_path, spec)
        if spec.filename in {"app", "taskbar", "executable", "installer"}:
            ico_path = ICONS_DIR / f"{spec.filename}.ico"
            if force or not ico_path.exists():
                _generate_icon_ico(ico_path, spec)
    for spec in PHOTO_SPECS:
        path = PHOTOS_DIR / spec.filename
        if force or not path.exists():
            if "avatar" in spec.filename:
                _generate_avatar(path, spec)
            else:
                _generate_illustration(path, spec)
    _generate_default_placeholders(force=force)
    _ASSETS_READY = True
    LOGGER.info("Smart assets are ready under %s", ASSETS_DIR)


def reset_generated_assets() -> int:
    count = 0
    for spec in WALLPAPER_SPECS:
        path = WALLPAPERS_DIR / spec.filename
        if path.exists():
            path.unlink()
            count += 1
    for spec in ICON_SPECS:
        for suffix in (".png", ".svg"):
            path = ICONS_DIR / f"{spec.filename}{suffix}"
            if path.exists():
                path.unlink()
                count += 1
    for spec in PHOTO_SPECS:
        path = PHOTOS_DIR / spec.filename
        if path.exists():
            path.unlink()
            count += 1
    ensure_default_assets(force=True)
    return count


def replace_asset(category: str, source_path: str | Path, target_filename: str) -> Path:
    import shutil

    folders = {
        "wallpapers": WALLPAPERS_DIR,
        "photos": PHOTOS_DIR,
        "icons": ICONS_DIR,
        "default": DEFAULT_ASSET_DIR,
    }
    folder = folders.get(category)
    if folder is None:
        raise ValueError("Unknown asset category.")
    source = Path(source_path)
    if not source.exists() or not source.is_file():
        raise ValueError("Selected asset file was not found.")
    target = folder / Path(target_filename).name
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    return target


def _generate_wallpaper(path: Path, spec: AssetSpec, width: int = 1920, height: int = 1080) -> None:
    image = QImage(width, height, QImage.Format.Format_RGB32)
    painter = QPainter(image)
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        background = QLinearGradient(0, 0, width, height)
        background.setColorAt(0.0, QColor("#020617"))
        background.setColorAt(0.42, QColor("#0F172A"))
        background.setColorAt(1.0, QColor("#111827"))
        painter.fillRect(image.rect(), background)

        accent = QColor(spec.accent)
        glow = QRadialGradient(QPointF(width * 0.78, height * 0.22), width * 0.52)
        glow.setColorAt(0.0, QColor(accent.red(), accent.green(), accent.blue(), 115))
        glow.setColorAt(0.48, QColor(accent.red(), accent.green(), accent.blue(), 34))
        glow.setColorAt(1.0, QColor(2, 6, 23, 0))
        painter.fillRect(image.rect(), glow)

        lower_glow = QRadialGradient(QPointF(width * 0.18, height * 0.85), width * 0.55)
        lower_glow.setColorAt(0.0, QColor(14, 165, 233, 72))
        lower_glow.setColorAt(1.0, QColor(2, 6, 23, 0))
        painter.fillRect(image.rect(), lower_glow)

        painter.setPen(QPen(QColor(148, 163, 184, 34), 1))
        grid_step = 96
        for x in range(0, width + grid_step, grid_step):
            painter.drawLine(x, 0, int(x - width * 0.18), height)
        for y in range(0, height + grid_step, grid_step):
            painter.drawLine(0, y, width, int(y + height * 0.08))

        painter.setPen(QPen(QColor(accent.red(), accent.green(), accent.blue(), 86), 3))
        horizon = QPainterPath()
        horizon.moveTo(width * 0.05, height * 0.72)
        for i in range(1, 9):
            x = width * (0.05 + i * 0.11)
            y = height * (0.66 + 0.045 * math.sin(i * 0.9))
            horizon.lineTo(x, y)
        painter.drawPath(horizon)

        painter.setBrush(QColor(15, 23, 42, 172))
        painter.setPen(QPen(QColor(148, 163, 184, 55), 2))
        for index, size in enumerate([260, 180, 116]):
            rect = QRectF(width * (0.63 + index * 0.06), height * (0.48 - index * 0.055), size, size)
            painter.drawRoundedRect(rect, 22, 22)

        painter.setPen(QColor(226, 232, 240, 215))
        painter.setFont(QFont("Segoe UI", 54, QFont.Weight.Bold))
        painter.drawText(QRectF(width * 0.08, height * 0.18, width * 0.62, 96), Qt.AlignmentFlag.AlignLeft, spec.title)
        painter.setFont(QFont("Segoe UI", 24, QFont.Weight.Medium))
        painter.setPen(QColor(203, 213, 225, 175))
        painter.drawText(
            QRectF(width * 0.08, height * 0.28, width * 0.62, 80),
            Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap,
            "Mining engineering practice, analytics, and exam readiness.",
        )
    finally:
        painter.end()
    path.parent.mkdir(parents=True, exist_ok=True)
    if not image.save(str(path), "JPG", 92):
        log_minor_error(__name__, "_generate_wallpaper", f"Unable to write wallpaper: {path}")


def _generate_icon_png(path: Path, spec: AssetSpec, size: int = 256) -> None:
    image = _icon_image(spec, size=size)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not image.save(str(path), "PNG"):
        log_minor_error(__name__, "_generate_icon_png", f"Unable to write icon: {path}")


def _generate_icon_ico(path: Path, spec: AssetSpec, size: int = 256) -> None:
    image = _icon_image(spec, size=size)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not image.save(str(path), "ICO"):
        log_minor_error(__name__, "_generate_icon_ico", f"ICO writer is unavailable; keeping PNG icon for {spec.filename}.")


def _icon_image(spec: AssetSpec, size: int = 256) -> QImage:
    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        accent = QColor(spec.accent)
        bg = QLinearGradient(0, 0, size, size)
        bg.setColorAt(0.0, QColor(15, 23, 42))
        bg.setColorAt(1.0, QColor(30, 41, 59))
        painter.setBrush(bg)
        painter.setPen(QPen(QColor(accent.red(), accent.green(), accent.blue(), 180), 6))
        painter.drawRoundedRect(QRectF(14, 14, size - 28, size - 28), 42, 42)
        _draw_symbol(painter, spec.filename, QRectF(50, 50, size - 100, size - 100), accent, spec.symbol)
    finally:
        painter.end()
    return image


def _write_icon_svg(path: Path, spec: AssetSpec) -> None:
    symbol = (spec.symbol or spec.title[:1]).upper()
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 256 256">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#0f172a"/>
      <stop offset="1" stop-color="#1e293b"/>
    </linearGradient>
  </defs>
  <rect x="14" y="14" width="228" height="228" rx="42" fill="url(#bg)" stroke="{spec.accent}" stroke-width="6"/>
  <circle cx="128" cy="128" r="58" fill="{spec.accent}" fill-opacity="0.16" stroke="{spec.accent}" stroke-width="8"/>
  <text x="128" y="146" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="72" font-weight="700" fill="#f8fafc">{symbol}</text>
</svg>
"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(svg, encoding="utf-8")


def _draw_symbol(painter: QPainter, name: str, rect: QRectF, accent: QColor, fallback: str) -> None:
    painter.setPen(QPen(QColor("#F8FAFC"), 11, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    cx = rect.center().x()
    cy = rect.center().y()
    w = rect.width()
    h = rect.height()
    if name in {"refresh", "update"}:
        painter.drawArc(QRectF(rect.x() + w * 0.12, rect.y() + h * 0.12, w * 0.76, h * 0.76), 35 * 16, 280 * 16)
        painter.drawLine(QPointF(cx + w * 0.34, cy - h * 0.22), QPointF(cx + w * 0.44, cy - h * 0.43))
        painter.drawLine(QPointF(cx + w * 0.34, cy - h * 0.22), QPointF(cx + w * 0.14, cy - h * 0.28))
    elif name in {"import", "login"}:
        painter.drawLine(QPointF(cx, rect.y() + h * 0.12), QPointF(cx, rect.y() + h * 0.68))
        painter.drawLine(QPointF(cx, rect.y() + h * 0.68), QPointF(cx - w * 0.22, rect.y() + h * 0.46))
        painter.drawLine(QPointF(cx, rect.y() + h * 0.68), QPointF(cx + w * 0.22, rect.y() + h * 0.46))
        painter.drawLine(QPointF(rect.x() + w * 0.22, rect.y() + h * 0.82), QPointF(rect.x() + w * 0.78, rect.y() + h * 0.82))
    elif name in {"export", "logout"}:
        painter.drawLine(QPointF(cx, rect.y() + h * 0.68), QPointF(cx, rect.y() + h * 0.12))
        painter.drawLine(QPointF(cx, rect.y() + h * 0.12), QPointF(cx - w * 0.22, rect.y() + h * 0.34))
        painter.drawLine(QPointF(cx, rect.y() + h * 0.12), QPointF(cx + w * 0.22, rect.y() + h * 0.34))
        painter.drawLine(QPointF(rect.x() + w * 0.22, rect.y() + h * 0.82), QPointF(rect.x() + w * 0.78, rect.y() + h * 0.82))
    elif name in {"delete"}:
        painter.drawLine(QPointF(rect.x() + w * 0.22, rect.y() + h * 0.22), QPointF(rect.x() + w * 0.78, rect.y() + h * 0.78))
        painter.drawLine(QPointF(rect.x() + w * 0.78, rect.y() + h * 0.22), QPointF(rect.x() + w * 0.22, rect.y() + h * 0.78))
    elif name in {"approve", "save"}:
        painter.drawLine(QPointF(rect.x() + w * 0.18, cy), QPointF(rect.x() + w * 0.42, rect.y() + h * 0.72))
        painter.drawLine(QPointF(rect.x() + w * 0.42, rect.y() + h * 0.72), QPointF(rect.x() + w * 0.82, rect.y() + h * 0.26))
    elif name in {"timer"}:
        painter.drawEllipse(QRectF(rect.x() + w * 0.18, rect.y() + h * 0.18, w * 0.64, h * 0.64))
        painter.drawLine(QPointF(cx, cy), QPointF(cx, cy - h * 0.24))
        painter.drawLine(QPointF(cx, cy), QPointF(cx + w * 0.2, cy + h * 0.12))
    else:
        painter.setBrush(QColor(accent.red(), accent.green(), accent.blue(), 72))
        painter.setPen(QPen(accent, 8))
        painter.drawEllipse(QRectF(rect.x() + w * 0.14, rect.y() + h * 0.14, w * 0.72, h * 0.72))
        painter.setPen(QColor("#F8FAFC"))
        painter.setFont(QFont("Segoe UI", int(w * 0.5), QFont.Weight.Bold))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, (fallback or name[:1]).upper())


def _generate_avatar(path: Path, spec: AssetSpec, size: int = 512) -> None:
    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        accent = QColor(spec.accent)
        bg = QConicalGradient(QPointF(size / 2, size / 2), -45)
        bg.setColorAt(0.0, QColor("#0F172A"))
        bg.setColorAt(0.38, accent)
        bg.setColorAt(1.0, QColor("#020617"))
        painter.setBrush(bg)
        painter.setPen(QPen(QColor(226, 232, 240, 55), 5))
        painter.drawEllipse(QRectF(16, 16, size - 32, size - 32))
        painter.setBrush(QColor(226, 232, 240, 230))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(size * 0.34, size * 0.2, size * 0.32, size * 0.32))
        painter.drawRoundedRect(QRectF(size * 0.22, size * 0.56, size * 0.56, size * 0.22), 54, 54)
        painter.setPen(QColor("#0F172A"))
        painter.setFont(QFont("Segoe UI", int(size * 0.13), QFont.Weight.Bold))
        painter.drawText(QRectF(0, size * 0.66, size, size * 0.18), Qt.AlignmentFlag.AlignCenter, spec.symbol)
    finally:
        painter.end()
    path.parent.mkdir(parents=True, exist_ok=True)
    if not image.save(str(path), "PNG"):
        log_minor_error(__name__, "_generate_avatar", f"Unable to write avatar: {path}")


def _generate_illustration(path: Path, spec: AssetSpec, width: int = 1200, height: int = 760) -> None:
    image = QImage(width, height, QImage.Format.Format_ARGB32)
    image.fill(QColor("#08111F"))
    painter = QPainter(image)
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        accent = QColor(spec.accent)
        gradient = QLinearGradient(0, 0, width, height)
        gradient.setColorAt(0, QColor("#020617"))
        gradient.setColorAt(0.55, QColor("#111827"))
        gradient.setColorAt(1, QColor("#0F172A"))
        painter.fillRect(image.rect(), gradient)
        painter.setPen(QPen(QColor(148, 163, 184, 34), 2))
        for y in range(130, height, 110):
            painter.drawLine(0, y, width, y + 38)
        painter.setPen(QPen(accent, 8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(QColor(accent.red(), accent.green(), accent.blue(), 34))
        if "ventilation" in spec.filename:
            tunnel = QPainterPath()
            tunnel.moveTo(width * 0.12, height * 0.72)
            tunnel.cubicTo(width * 0.24, height * 0.18, width * 0.76, height * 0.18, width * 0.88, height * 0.72)
            tunnel.closeSubpath()
            painter.drawPath(tunnel)
            for i in range(5):
                x = width * (0.24 + i * 0.12)
                painter.drawLine(QPointF(x, height * 0.54), QPointF(x + 100, height * 0.48))
        elif "geology" in spec.filename:
            for i, color in enumerate(["#1E293B", "#164E63", "#365314", "#78350F", "#581C87"]):
                path_layer = QPainterPath()
                y = height * (0.24 + i * 0.11)
                path_layer.moveTo(0, y)
                for x in range(0, width + 80, 80):
                    path_layer.lineTo(x, y + math.sin(x / 140 + i) * 34)
                path_layer.lineTo(width, height)
                path_layer.lineTo(0, height)
                path_layer.closeSubpath()
                painter.fillPath(path_layer, QColor(color))
        else:
            painter.drawRoundedRect(QRectF(width * 0.18, height * 0.48, width * 0.48, height * 0.18), 32, 32)
            painter.drawEllipse(QRectF(width * 0.23, height * 0.62, 120, 120))
            painter.drawEllipse(QRectF(width * 0.53, height * 0.62, 120, 120))
            painter.drawLine(QPointF(width * 0.62, height * 0.46), QPointF(width * 0.78, height * 0.24))
            painter.drawLine(QPointF(width * 0.78, height * 0.24), QPointF(width * 0.85, height * 0.54))
        painter.setPen(QColor(248, 250, 252, 230))
        painter.setFont(QFont("Segoe UI", 44, QFont.Weight.Bold))
        painter.drawText(QRectF(72, 72, width - 144, 70), Qt.AlignmentFlag.AlignLeft, spec.title)
    finally:
        painter.end()
    path.parent.mkdir(parents=True, exist_ok=True)
    if not image.save(str(path), "PNG"):
        log_minor_error(__name__, "_generate_illustration", f"Unable to write illustration: {path}")


def _generate_default_placeholders(force: bool = False) -> None:
    placeholder = DEFAULT_ASSET_DIR / "placeholder.png"
    if force or not placeholder.exists():
        _generate_illustration(placeholder, AssetSpec("placeholder.png", "Mining Exam Prep", "#38BDF8", "M"), width=960, height=540)
    fallback_icon = DEFAULT_ASSET_DIR / "fallback_icon.png"
    if force or not fallback_icon.exists():
        _generate_icon_png(fallback_icon, AssetSpec("fallback_icon", "Fallback", "#38BDF8", "M"))


def _first_existing(paths: list[Path]) -> Path | None:
    for path in paths:
        if path.exists() and path.is_file():
            return path
    return None


def wallpaper_path(filename: str) -> Path | None:
    ensure_default_assets()
    return _first_existing([WALLPAPERS_DIR / filename, DEFAULT_ASSET_DIR / filename])


def photo_path(filename: str) -> Path | None:
    ensure_default_assets()
    return _first_existing([PHOTOS_DIR / filename, DEFAULT_ASSET_DIR / filename])


def icon_path(filename: str) -> Path | None:
    ensure_default_assets()
    requested = Path(filename)
    candidates = [ICONS_DIR / requested.name, DEFAULT_ASSET_DIR / requested.name]
    if requested.suffix == "":
        candidates.extend([ICONS_DIR / f"{requested.name}.png", DEFAULT_ASSET_DIR / f"{requested.name}.png"])
    return _first_existing(candidates)


def application_icon() -> QIcon:
    ensure_default_assets()
    for filename in ("app.ico", "app.png", "taskbar.png", "executable.png", "dashboard.png"):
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
    ensure_default_assets()
    path = icon_path(filename)
    if path is not None:
        return QIcon(str(path))
    if fallback is None:
        return QIcon()
    style = widget.style() if widget is not None else QApplication.style()
    return style.standardIcon(fallback) if style is not None else QIcon()


def avatar_photo_pixmap(role: str | None, size: int = 48) -> QPixmap:
    ensure_default_assets()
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
    ensure_default_assets()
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
        path = DEFAULT_ASSET_DIR / "placeholder.png"
    if not path.exists():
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
