"""Student profiles: photos, flip cards that lift and glow, and a big animated profile page.

Photos are saved as  school_portal/photos/student_<id>.png  (no database change needed).
"""
from __future__ import annotations

import math
from pathlib import Path

from PyQt6.QtCore import (
    QEasingCurve,
    QPointF,
    QPropertyAnimation,
    QRectF,
    Qt,
    QVariantAnimation,
    pyqtSignal,
)
from PyQt6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PyQt6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.gui.dashboard_tab import BarChart
from app.gui.export_bar import ExportBar
from app.gui.widgets import (
    BackdropMixin,
    HoverButton,
    blend,
    make_scroll_transparent,
    stagger_fade,
)

PHOTO_DIR = Path(__file__).resolve().parents[2] / "photos"
GRADIENTS = [
    ("#3b82f6", "#8b5cf6"), ("#10b981", "#0ea5e9"), ("#f59e0b", "#ef4444"),
    ("#ec4899", "#8b5cf6"), ("#14b8a6", "#3b82f6"), ("#f97316", "#eab308"),
]
CREDITS_TARGET = 120  # credits that fill the "credits" ring completely


# ======================================================================== data helpers
def _reg(container):
    return getattr(container, "registry", container)


def _all(container) -> list:
    target = _reg(container)
    if target is not None and hasattr(target, "all"):
        return list(target.all())
    return []


def _get(container, item_id):
    target = _reg(container)
    return target.get(item_id) if target is not None and hasattr(target, "get") else None


def _palette(key: str) -> tuple[str, str]:
    return GRADIENTS[sum(ord(ch) for ch in str(key)) % len(GRADIENTS)]


def photo_path(student_id) -> Path:
    return PHOTO_DIR / f"student_{student_id}.png"


def save_photo(student_id, source: str) -> bool:
    """Crop the picture to a centred square, shrink it to 400 px and store it."""
    image = QImage(source)
    if image.isNull():
        return False
    side = min(image.width(), image.height())
    image = image.copy((image.width() - side) // 2, (image.height() - side) // 2, side, side)
    image = image.scaled(400, 400, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    PHOTO_DIR.mkdir(parents=True, exist_ok=True)
    return image.save(str(photo_path(student_id)), "PNG")


def avatar_pixmap(info: dict, size: int) -> QPixmap:
    """Round picture: the student's photo, or a coloured circle with their initials."""
    scale = 2  # draw at 2x so the edges stay sharp
    side = size * scale
    pixmap = QPixmap(side, side)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    clip = QPainterPath()
    clip.addEllipse(0, 0, side, side)
    painter.setClipPath(clip)
    path = photo_path(info["id"])
    photo = QPixmap(str(path)) if path.is_file() else QPixmap()
    if not photo.isNull():
        painter.drawPixmap(QRectF(0, 0, side, side), photo, QRectF(photo.rect()))
    else:
        c1, c2 = _palette(info["number"])
        gradient = QLinearGradient(0, 0, side, side)
        gradient.setColorAt(0.0, QColor(c1))
        gradient.setColorAt(1.0, QColor(c2))
        painter.fillRect(QRectF(0, 0, side, side), gradient)
        font = QFont()
        font.setPixelSize(int(side * 0.38))
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor("#ffffff"))
        initials = (info["first"][:1] + info["last"][:1]).upper()
        painter.drawText(QRectF(0, 0, side, side), Qt.AlignmentFlag.AlignCenter, initials)
    painter.end()
    pixmap.setDevicePixelRatio(scale)
    return pixmap


def student_info(services, student) -> dict:
    """Everything the cards and the profile page need, in one dictionary."""
    sid = student.id
    department = _get(getattr(services, "departments", None), student.department_id)
    reports = services.reports
    try:
        gpa = reports.gpa(sid)
    except Exception:  # noqa: BLE001 - a report problem must never break the screen
        gpa = None
    try:
        rows = list(reports.transcript(sid))
    except Exception:  # noqa: BLE001
        rows = []
    live = [r for r in rows if r.get("status") != "Dropped"]
    marks = []
    for r in rows:
        try:
            marks.append(float(r.get("final_mark")))
        except (TypeError, ValueError):
            continue
    credits = 0
    for r in live:
        try:
            credits += int(r.get("credit_hours") or 0)
        except (TypeError, ValueError):
            pass
    active = sum(1 for r in rows if r.get("status") == "Enrolled")
    completed = sum(1 for r in rows if r.get("status") == "Completed")
    path = photo_path(sid)
    info = {
        "id": sid, "first": student.first_name, "last": student.last_name, "name": student.full_name,
        "number": student.student_number, "dept": department.name if department else "General",
        "year": student.year_level, "email": student.email, "phone": student.phone or "-",
        "age": student.age, "gpa": float(gpa) if gpa is not None else None, "active": active,
        "completed": completed, "credits": credits,
        "avg": (sum(marks) / len(marks)) if marks else None,
        "completion": (completed / len(live)) if live else 0.0, "rows": rows,
        "photo_stamp": path.stat().st_mtime if path.is_file() else 0,
    }
    info["sig"] = tuple(info[k] for k in (
        "name", "number", "dept", "year", "email", "phone", "gpa", "active", "completed",
        "credits", "avg", "photo_stamp")) + (len(rows),)
    return info


def _mark_items(rows: list) -> list[dict]:
    items = []
    for r in rows:
        try:
            mark = float(r.get("final_mark"))
        except (TypeError, ValueError):
            continue
        color = "#10b981" if mark >= 70 else "#f59e0b" if mark >= 50 else "#ef4444"
        items.append({
            "label": str(r.get("course_code", "")), "value": mark, "ghost": None, "color": color,
            "detail": f"{r.get('course_title', '')}: {mark:g} ({r.get('letter_grade') or '-'})",
        })
    return items[:12]


def _font(widget: QWidget, points: float, bold: bool = False) -> QFont:
    font = QFont(widget.font())
    font.setPointSizeF(points)
    font.setBold(bold)
    return font


# ================================================================================= card
class StudentCard(QWidget):
    """Flip card: photo on the front, details on the back. It lifts and glows under the mouse."""

    open_profile = pyqtSignal(int)
    W, H, M = 244, 318, 14  # widget size and the margin that leaves room for the lift and glow

    def __init__(self, info: dict, parent=None) -> None:
        super().__init__(parent)
        self.setFixedSize(self.W, self.H)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.info = info
        c1, c2 = _palette(info["number"])
        self._c1, self._c2 = QColor(c1), QColor(c2)
        self._avatar = avatar_pixmap(info, 112)
        self._hover = 0.0
        self._flip = 0.0
        self._flipped = False

        self._hover_anim = QVariantAnimation(self)
        self._hover_anim.setDuration(220)
        self._hover_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._hover_anim.valueChanged.connect(self._on_hover)
        self._flip_anim = QVariantAnimation(self)
        self._flip_anim.setDuration(580)
        self._flip_anim.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._flip_anim.valueChanged.connect(self._on_flip)

    # ---------------------------------------------------------------- animation
    def _on_hover(self, value) -> None:
        self._hover = float(value)
        self.update()

    def _on_flip(self, value) -> None:
        self._flip = float(value)
        self.update()

    def _glide(self, anim: QVariantAnimation, current: float, end: float) -> None:
        anim.stop()
        anim.setStartValue(current)
        anim.setEndValue(end)
        anim.start()

    def enterEvent(self, event) -> None:
        self._glide(self._hover_anim, self._hover, 1.0)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._glide(self._hover_anim, self._hover, 0.0)
        super().leaveEvent(event)

    def _toggle(self) -> None:
        self._flipped = not self._flipped
        self._glide(self._flip_anim, self._flip, 1.0 if self._flipped else 0.0)

    # -------------------------------------------------------------------- mouse
    def _open_button_rect(self) -> QRectF:
        cw, ch = self.W - 2 * self.M, self.H - 2 * self.M
        cx, cy = self.W / 2, self.H / 2 - 6 * self._hover
        return QRectF(cx - cw / 2 + 18, cy + ch / 2 - 54, cw - 36, 38)

    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if self._flipped and self._flip > 0.95 and self._open_button_rect().contains(event.position()):
            self.open_profile.emit(self.info["id"])
            return
        self._toggle()

    def mouseDoubleClickEvent(self, event) -> None:
        self.open_profile.emit(self.info["id"])

    # -------------------------------------------------------------------- paint
    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        hv = self._hover
        cw, ch = self.W - 2 * self.M, self.H - 2 * self.M
        squeeze = max(0.02, abs(math.cos(math.pi * self._flip)))  # card turns like a coin
        scale = 1.0 + 0.025 * hv
        painter.translate(self.W / 2, self.H / 2 - 6 * hv)
        painter.scale(scale * squeeze, scale)
        rect = QRectF(-cw / 2, -ch / 2, cw, ch)

        for i in range(8):  # glow that grows while the mouse is over the card
            glow = QColor(self._c1)
            glow.setAlpha(int(hv * max(0, 34 - i * 4)))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(glow)
            painter.drawRoundedRect(rect.adjusted(-i * 2.2, -i * 2.2, i * 2.2, i * 2.2), 22 + i * 2, 22 + i * 2)

        card = QPainterPath()
        card.addRoundedRect(rect, 20, 20)
        body = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        back = self._flip > 0.5
        body.setColorAt(0.0, QColor("#26354d") if not back else QColor("#1e293b"))
        body.setColorAt(1.0, QColor("#1b2638") if not back else QColor("#0f172a"))
        painter.fillPath(card, body)

        painter.save()
        painter.setClipPath(card)
        band_h = 92 if not back else 54
        band = QLinearGradient(rect.topLeft(), QPointF(rect.right(), rect.top() + band_h))
        band.setColorAt(0.0, self._c1)
        band.setColorAt(1.0, self._c2)
        painter.fillRect(QRectF(rect.left(), rect.top(), cw, band_h), band)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 255, 255, 30))
        painter.drawEllipse(QPointF(rect.right() - 20, rect.top() + 6), 46, 46)
        painter.drawEllipse(QPointF(rect.left() + 26, rect.top() + band_h - 6), 26, 26)
        painter.restore()

        if not back:
            self._paint_front(painter, rect)
        else:
            self._paint_back(painter, rect)

        shade = int((1.0 - squeeze) * 110)  # darker while it is turning
        if shade:
            painter.fillPath(card, QColor(0, 0, 0, shade))
        painter.setPen(QPen(blend(QColor("#334155"), self._c1, hv), 1.4))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(card)

    def _paint_front(self, painter: QPainter, rect: QRectF) -> None:
        info = self.info
        center_y = rect.top() + 92
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#26354d"))
        painter.drawEllipse(QPointF(0, center_y), 60, 60)  # ring that separates photo and band
        painter.drawPixmap(QPointF(-56, center_y - 56), self._avatar)

        name_font = _font(self, 13.5, True)
        painter.setFont(name_font)
        painter.setPen(QColor("#f8fafc"))
        name = QFontMetrics(name_font).elidedText(info["name"], Qt.TextElideMode.ElideRight, int(rect.width() - 24))
        painter.drawText(QRectF(rect.left() + 12, center_y + 66, rect.width() - 24, 26), Qt.AlignmentFlag.AlignCenter, name)

        painter.setFont(_font(self, 9.5))
        painter.setPen(QColor("#94a3b8"))
        painter.drawText(QRectF(rect.left(), center_y + 92, rect.width(), 18), Qt.AlignmentFlag.AlignCenter, info["number"])

        pill_font = _font(self, 8.5, True)
        painter.setFont(pill_font)
        text = QFontMetrics(pill_font).elidedText(info["dept"], Qt.TextElideMode.ElideRight, int(rect.width() - 56))
        pill_w = QFontMetrics(pill_font).horizontalAdvance(text) + 24
        pill = QRectF(-pill_w / 2, center_y + 118, pill_w, 22)
        fill = QColor(self._c1)
        fill.setAlpha(46)
        painter.setPen(QPen(blend(self._c1, QColor("#ffffff"), 0.1), 1))
        painter.setBrush(fill)
        painter.drawRoundedRect(pill, 11, 11)
        painter.setPen(blend(self._c1, QColor("#ffffff"), 0.55))
        painter.drawText(pill, Qt.AlignmentFlag.AlignCenter, text)

        painter.setFont(_font(self, 8.5))
        painter.setPen(QColor(148, 163, 184, 150))
        painter.drawText(QRectF(rect.left(), rect.bottom() - 28, rect.width(), 18), Qt.AlignmentFlag.AlignCenter,
                         "Click to flip")

    def _paint_back(self, painter: QPainter, rect: QRectF) -> None:
        info = self.info
        title_font = _font(self, 11, True)
        painter.setFont(title_font)
        painter.setPen(QColor("#ffffff"))
        title = QFontMetrics(title_font).elidedText(info["name"], Qt.TextElideMode.ElideRight, int(rect.width() - 28))
        painter.drawText(QRectF(rect.left() + 14, rect.top(), rect.width() - 28, 54), Qt.AlignmentFlag.AlignCenter, title)

        rows = [
            ("Email", info["email"]), ("Phone", info["phone"]), ("Year", f"Year {info['year']}"),
            ("Age", str(info["age"])), ("GPA", f"{info['gpa']:.2f}" if info["gpa"] is not None else "-"),
            ("Active courses", str(info["active"])),
        ]
        label_font, value_font = _font(self, 8.5), _font(self, 9.5, True)
        y = rect.top() + 64
        for index, (label, value) in enumerate(rows):
            painter.setFont(label_font)
            painter.setPen(QColor("#94a3b8"))
            painter.drawText(QRectF(rect.left() + 18, y, 90, 26), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, label)
            painter.setFont(value_font)
            painter.setPen(QColor("#f8fafc"))
            shown = QFontMetrics(value_font).elidedText(value, Qt.TextElideMode.ElideRight, int(rect.width() - 36 - 92))
            painter.drawText(QRectF(rect.left() + 108, y, rect.width() - 126, 26),
                             Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, shown)
            if index < len(rows) - 1:
                painter.setPen(QPen(QColor(51, 65, 85, 170), 1))
                painter.drawLine(QPointF(rect.left() + 18, y + 26), QPointF(rect.right() - 18, y + 26))
            y += 27

        button = QRectF(rect.left() + 18, rect.bottom() - 54, rect.width() - 36, 38)
        fill = QLinearGradient(button.topLeft(), button.topRight())
        fill.setColorAt(0.0, self._c1)
        fill.setColorAt(1.0, self._c2)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(fill)
        painter.drawRoundedRect(button, 12, 12)
        painter.setFont(_font(self, 10, True))
        painter.setPen(QColor("#ffffff"))
        painter.drawText(button, Qt.AlignmentFlag.AlignCenter, "Open profile")


# ================================================================================ rings
class RingGauge(QWidget):
    """Progress ring that sweeps round while its number counts up."""

    def __init__(self, label: str, color: str, parent=None) -> None:
        super().__init__(parent)
        self.setFixedSize(170, 196)
        self._label = label
        self._color = QColor(color)
        self._fraction = 0.0
        self._value = 0.0
        self._decimals = 0
        self._suffix = ""
        self._text = None
        self._t = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(1200)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_tick)

    def set_target(self, fraction: float, value: float | None, decimals: int = 0, suffix: str = "") -> None:
        self._fraction = max(0.0, min(1.0, float(fraction)))
        self._text = None if value is not None else "-"
        self._value = float(value) if value is not None else 0.0
        self._decimals, self._suffix = decimals, suffix
        self.replay()

    def replay(self) -> None:
        self._anim.stop()
        self._anim.start()

    def _on_tick(self, value) -> None:
        self._t = float(value)
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx, cy, radius, thick = self.width() / 2, 84.0, 62.0, 13.0
        ring = QRectF(cx - radius, cy - radius, radius * 2, radius * 2)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor("#334155"), thick, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawEllipse(ring)

        sweep = self._fraction * self._t
        if sweep > 0.002:
            glow = QColor(self._color)
            glow.setAlpha(46)
            painter.setPen(QPen(glow, thick + 9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawArc(ring, 90 * 16, -int(360 * 16 * sweep))
            painter.setPen(QPen(self._color, thick, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawArc(ring, 90 * 16, -int(360 * 16 * sweep))
            angle = math.radians(90 - 360 * sweep)  # bright dot at the tip
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#ffffff"))
            painter.drawEllipse(QPointF(cx + radius * math.cos(angle), cy - radius * math.sin(angle)), 3.2, 3.2)

        text = self._text if self._text is not None else f"{self._value * self._t:.{self._decimals}f}{self._suffix}"
        painter.setFont(_font(self, 19, True))
        painter.setPen(QColor("#f8fafc"))
        painter.drawText(QRectF(cx - 52, cy - 20, 104, 40), Qt.AlignmentFlag.AlignCenter, text)
        painter.setFont(_font(self, 9.5, True))
        painter.setPen(QColor("#94a3b8"))
        painter.drawText(QRectF(0, 166, self.width(), 24), Qt.AlignmentFlag.AlignCenter, self._label)


class AvatarRing(QWidget):
    """Big photo with a GPA ring around it and a small light that circles the ring."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFixedSize(210, 210)
        self._info = None
        self._avatar = QPixmap()
        self._fraction = 0.0
        self._color = QColor("#3b82f6")
        self._t = 0.0
        self._orbit = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(1300)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_tick)
        self._loop = QVariantAnimation(self)
        self._loop.setDuration(5200)
        self._loop.setStartValue(0.0)
        self._loop.setEndValue(1.0)
        self._loop.setLoopCount(-1)
        self._loop.valueChanged.connect(self._on_orbit)

    def set_info(self, info: dict, fraction: float) -> None:
        self._info = info
        self._avatar = avatar_pixmap(info, 150)
        self._fraction = max(0.0, min(1.0, fraction))
        self._color = QColor(_palette(info["number"])[0])
        self.replay()

    def replay(self) -> None:
        self._anim.stop()
        self._anim.start()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._loop.start()

    def hideEvent(self, event) -> None:
        self._loop.stop()
        super().hideEvent(event)

    def _on_tick(self, value) -> None:
        self._t = float(value)
        self.update()

    def _on_orbit(self, value) -> None:
        self._orbit = float(value)
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        cx = cy = 105.0
        radius = 96.0
        ring = QRectF(cx - radius, cy - radius, radius * 2, radius * 2)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(255, 255, 255, 46), 9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawEllipse(ring)
        sweep = self._fraction * self._t
        if sweep > 0.002:
            painter.setPen(QPen(QColor("#ffffff"), 9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawArc(ring, 90 * 16, -int(360 * 16 * sweep))
        if not self._avatar.isNull():
            painter.drawPixmap(QPointF(cx - 75, cy - 75), self._avatar)

        angle = 2 * math.pi * self._orbit - math.pi / 2  # circling light
        spark = QPointF(cx + radius * math.cos(angle), cy + radius * math.sin(angle))
        for size, alpha in ((9, 40), (6, 90)):
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(255, 255, 255, alpha))
            painter.drawEllipse(spark, size, size)
        painter.setBrush(QColor("#ffffff"))
        painter.drawEllipse(spark, 3.2, 3.2)


# ============================================================================ profile page
class ProfileHeader(QFrame):
    """Gradient card at the top of the profile page."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._c1, self._c2 = QColor("#3b82f6"), QColor("#8b5cf6")

    def set_colors(self, c1: str, c2: str) -> None:
        self._c1, self._c2 = QColor(c1), QColor(c2)
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        path = QPainterPath()
        path.addRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 18, 18)
        gradient = QLinearGradient(0, 0, w, h)
        gradient.setColorAt(0.0, self._c1)
        gradient.setColorAt(1.0, blend(self._c2, QColor("#0f172a"), 0.45))
        painter.fillPath(path, gradient)
        painter.save()
        painter.setClipPath(path)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 255, 255, 24))
        painter.drawEllipse(QPointF(w - 40, 10), 120, 120)
        painter.drawEllipse(QPointF(w * 0.55, h + 20), 90, 90)
        painter.restore()


class StudentProfileView(QWidget):
    """Large profile page: photo with GPA ring, four animated rings and a marks chart."""

    photo_changed = pyqtSignal(int)
    message = pyqtSignal(str)  # for the status bar

    def __init__(self, can_edit_photo: bool = True, parent=None) -> None:
        super().__init__(parent)
        self._info = None
        self._groups: list = []
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        make_scroll_transparent(scroll, content)
        scroll.setWidget(content)
        outer.addWidget(scroll)
        root = QVBoxLayout(content)
        root.setContentsMargins(22, 22, 22, 22)
        root.setSpacing(18)

        # header: photo ring + name and contact lines
        self._header = ProfileHeader()
        h_layout = QHBoxLayout(self._header)
        h_layout.setContentsMargins(24, 22, 24, 22)
        h_layout.setSpacing(24)
        self._avatar_ring = AvatarRing()
        h_layout.addWidget(self._avatar_ring)
        text_col = QVBoxLayout()
        text_col.setSpacing(6)
        self._name = QLabel("")
        self._name.setStyleSheet("background: transparent; color: #ffffff; font-size: 24pt; font-weight: 800;")
        self._meta = QLabel("")
        self._meta.setStyleSheet("background: transparent; color: #e0e7ff; font-size: 11pt; font-weight: 600;")
        self._contact = QLabel("")
        self._contact.setStyleSheet("background: transparent; color: #dbeafe; font-size: 10pt;")
        text_col.addStretch(1)
        text_col.addWidget(self._name)
        text_col.addWidget(self._meta)
        text_col.addWidget(self._contact)
        row = QHBoxLayout()
        row.setSpacing(10)
        if can_edit_photo:
            self._photo_btn = HoverButton("Change photo\u2026")
            self._photo_btn.clicked.connect(self._choose_photo)
            row.addWidget(self._photo_btn)
        transcript_export = ExportBar(self._transcript_data)
        transcript_export.exported.connect(self.message.emit)
        row.addWidget(transcript_export)
        row.addStretch(1)
        text_col.addSpacing(8)
        text_col.addLayout(row)
        text_col.addStretch(1)
        h_layout.addLayout(text_col, 1)
        root.addWidget(self._header)

        # four rings
        self._rings_card = QFrame()
        self._rings_card.setObjectName("RingsCard")
        self._rings_card.setStyleSheet(
            "QFrame#RingsCard { background-color: #1e293b; border: 1px solid #334155; border-radius: 16px; }"
        )
        r_layout = QHBoxLayout(self._rings_card)
        r_layout.setContentsMargins(18, 16, 18, 8)
        self._gpa = RingGauge("GPA (of 4.00)", "#3b82f6")
        self._credits = RingGauge(f"Credits (of {CREDITS_TARGET})", "#10b981")
        self._completion = RingGauge("Course completion", "#8b5cf6")
        self._average = RingGauge("Average mark", "#f59e0b")
        self._gauges = [self._gpa, self._credits, self._completion, self._average]
        for gauge in self._gauges:
            r_layout.addStretch(1)
            r_layout.addWidget(gauge)
        r_layout.addStretch(1)
        root.addWidget(self._rings_card)

        self._chart = BarChart()
        root.addWidget(self._chart)
        root.addStretch(1)

        self._animated = [self._header, self._rings_card, self._chart]

    # ------------------------------------------------------------------------ data
    def show_student(self, info: dict) -> None:
        self._info = info
        c1, c2 = _palette(info["number"])
        self._header.set_colors(c1, c2)
        gpa = info["gpa"]
        self._avatar_ring.set_info(info, (gpa or 0.0) / 4.0)
        self._name.setText(info["name"])
        self._meta.setText(f"{info['number']}   \u2022   {info['dept']}   \u2022   Year {info['year']}")
        self._contact.setText(f"{info['email']}   \u2022   {info['phone']}   \u2022   Age {info['age']}")
        self._gpa.set_target((gpa or 0.0) / 4.0, gpa, 2)
        self._credits.set_target(min(1.0, info["credits"] / CREDITS_TARGET), info["credits"])
        self._completion.set_target(info["completion"], info["completion"] * 100, 0, "%")
        avg = info["avg"]
        self._average.set_target((avg or 0.0) / 100.0, avg, 1, "%")
        self._chart.set_data("Final marks", "Final mark per course (out of 100)", _mark_items(info["rows"]),
                             fixed_max=100)

    def replay(self) -> None:
        """Play the entrance again (used when the page is shown)."""
        for group in self._groups:
            group.stop()
            group.deleteLater()
        self._groups = stagger_fade(self, self._animated, step_ms=110, duration=480)
        self._avatar_ring.replay()
        for gauge in self._gauges:
            gauge.replay()
        self._chart.replay(delay_ms=450)

    def _transcript_data(self) -> dict:
        info = self._info or {}
        rows = [[str(r.get(key) if r.get(key) is not None else "-")
                 for key in ("course_code", "course_title", "credit_hours", "status", "final_mark", "letter_grade")]
                for r in info.get("rows", [])]
        gpa = info.get("gpa")
        return {
            "title": f"Transcript - {info.get('name', 'student')}",
            "subtitle": f"{info.get('number', '')}   |   {info.get('dept', '')}   |   GPA {gpa:.2f}" if gpa is not None
            else f"{info.get('number', '')}   |   {info.get('dept', '')}",
            "headers": ["Code", "Title", "Credits", "Status", "Final mark", "Grade"],
            "rows": rows,
        }

    def _choose_photo(self) -> None:
        if not self._info:
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose a photo", "", "Pictures (*.png *.jpg *.jpeg *.jfif *.bmp *.webp)")
        if not path:
            return
        if not save_photo(self._info["id"], path):
            QMessageBox.warning(self, "Photo", "That file could not be read as a picture.")
            return
        self._info = dict(self._info, photo_stamp=photo_path(self._info["id"]).stat().st_mtime)
        self.show_student(self._info)
        self.photo_changed.emit(self._info["id"])


class StudentProfileDialog(BackdropMixin, QDialog):
    """Profile page in its own window, with a moving background and a soft fade-in."""

    def __init__(self, info: dict, can_edit_photo: bool, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Student profile \u2014 {info['name']}")
        self.resize(1040, 800)
        self._init_backdrop(seed=5, fps=20)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 14)
        self.view = StudentProfileView(can_edit_photo)
        layout.addWidget(self.view, 1)
        row = QHBoxLayout()
        row.setContentsMargins(22, 0, 22, 0)
        row.addStretch(1)
        close = HoverButton("Close")
        close.clicked.connect(self.accept)
        row.addWidget(close)
        layout.addLayout(row)
        self.view.show_student(info)
        self._fade = None

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._backdrop_start()
        self.view.replay()
        self.setWindowOpacity(0.0)
        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(280)
        self._fade.setStartValue(0.0)
        self._fade.setEndValue(1.0)
        self._fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade.start()

    def hideEvent(self, event) -> None:
        self._backdrop_stop()
        super().hideEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        self._paint_backdrop(painter)


# ================================================================================== tabs
class ProfilesTab(BackdropMixin, QWidget):
    """Grid of flip cards (Admin: all students, Teacher: students in their classes)."""

    status = pyqtSignal(str)
    changed = pyqtSignal()
    title = "Profiles"

    def __init__(self, services, session, parent=None) -> None:
        super().__init__(parent)
        self._services = services
        self._session = session
        self._infos: list[dict] = []
        self._signature = None
        self._cards: list[StudentCard] = []
        self._cols = 0
        self._groups: list = []
        self._init_backdrop(seed=11, fps=20)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 8)
        root.setSpacing(12)
        top = QHBoxLayout()
        self._search = QLineEdit()
        self._search.setPlaceholderText("Search by name, student number or department\u2026")
        self._search.setMinimumHeight(40)
        self._search.textChanged.connect(self._apply_filter)
        self._count = QLabel("")
        self._count.setStyleSheet("color: #94a3b8; font-weight: 600;")
        top.addWidget(self._search, 1)
        top.addWidget(self._count)
        root.addLayout(top)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        make_scroll_transparent(self._scroll, content)
        self._scroll.setWidget(content)
        self._grid = QGridLayout(content)
        self._grid.setContentsMargins(0, 4, 0, 10)
        self._grid.setHorizontalSpacing(6)
        self._grid.setVerticalSpacing(2)
        self._empty = QLabel("No students to show.")
        self._empty.setStyleSheet("color: #94a3b8; font-size: 12pt;")
        self._empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(self._scroll, 1)

    # ------------------------------------------------------------------------ data
    def _students(self) -> list:
        students = _all(self._services.students)
        if self._session.is_teacher:
            tid = self._session.teacher_id
            course_ids = {c.id for c in _all(self._services.courses) if getattr(c, "teacher_id", None) == tid}
            mine = {e.student_id for e in _all(self._services.enrollments)
                    if getattr(e, "course_id", None) in course_ids and getattr(e, "status", None) == "Enrolled"}
            students = [s for s in students if s.id in mine]
        return sorted(students, key=lambda s: (s.last_name.lower(), s.first_name.lower()))

    def refresh(self) -> None:
        infos = [student_info(self._services, s) for s in self._students()]
        signature = [i["sig"] for i in infos]
        self._infos = infos
        if signature == self._signature:
            return  # nothing changed: keep the cards (and their flip state) as they are
        self._signature = signature
        for card in self._cards:
            card.setParent(None)
            card.deleteLater()
        self._cards = []
        for info in infos:
            card = StudentCard(info)
            card.open_profile.connect(self._open_profile)
            self._cards.append(card)
        self._apply_filter(self._search.text())
        if self.isVisible():
            self._play_entrance()

    # ----------------------------------------------------------------------- layout
    def _visible_cards(self) -> list[StudentCard]:
        text = self._search.text().strip().lower()
        if not text:
            return list(self._cards)
        return [c for c in self._cards
                if text in f"{c.info['name']} {c.info['number']} {c.info['dept']}".lower()]

    def _apply_filter(self, _text="") -> None:
        shown = self._visible_cards()
        self._count.setText(f"{len(shown)} student{'s' if len(shown) != 1 else ''}")
        self._reflow(force=True)

    def _reflow(self, force: bool = False) -> None:
        usable = max(self._scroll.viewport().width() - 10, StudentCard.W)
        cols = max(1, int(usable // (StudentCard.W + 6)))
        if cols == self._cols and not force:
            return
        self._cols = cols
        while self._grid.count():
            self._grid.takeAt(0)
        shown = self._visible_cards()
        shown_ids = {id(c) for c in shown}
        for card in self._cards:
            card.setVisible(id(card) in shown_ids)
        for index, card in enumerate(shown):
            self._grid.addWidget(card, index // cols, index % cols)
        rows = (len(shown) + cols - 1) // cols
        self._grid.setRowStretch(rows, 1)
        self._grid.setColumnStretch(cols, 1)
        if not shown:
            self._grid.addWidget(self._empty, 0, 0, 1, max(1, cols))
            self._empty.show()
        else:
            self._empty.hide()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._reflow()

    # -------------------------------------------------------------------- animation
    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._backdrop_start()
        self._reflow(force=True)
        self._play_entrance()

    def hideEvent(self, event) -> None:
        self._backdrop_stop()
        super().hideEvent(event)

    def _play_entrance(self) -> None:
        for group in self._groups:
            group.stop()
            group.deleteLater()
        self._groups = stagger_fade(self, self._visible_cards()[:24], step_ms=55, duration=420)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        self._paint_backdrop(painter)

    # ----------------------------------------------------------------------- profile
    def _open_profile(self, student_id: int) -> None:
        info = next((i for i in self._infos if i["id"] == student_id), None)
        if info is None:
            return
        dialog = StudentProfileDialog(info, can_edit_photo=self._session.is_admin, parent=self)
        dialog.view.photo_changed.connect(self._on_photo_changed)
        dialog.view.message.connect(self.status.emit)
        dialog.exec()

    def _on_photo_changed(self, student_id: int) -> None:
        self.status.emit("Photo saved.")
        self.refresh()


class MyProfileTab(BackdropMixin, QWidget):
    """The student's own profile page."""

    status = pyqtSignal(str)
    changed = pyqtSignal()
    title = "My Profile"

    def __init__(self, services, session, parent=None) -> None:
        super().__init__(parent)
        self._services = services
        self._session = session
        self._signature = None
        self._init_backdrop(seed=17, fps=20)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self._view = StudentProfileView(can_edit_photo=True)
        self._view.photo_changed.connect(lambda _id: self.status.emit("Photo saved."))
        self._view.message.connect(self.status.emit)
        layout.addWidget(self._view)

    def refresh(self) -> None:
        student = _get(self._services.students, self._session.student_id)
        if student is None:
            return
        info = student_info(self._services, student)
        if info["sig"] == self._signature:
            return
        self._signature = info["sig"]
        self._view.show_student(info)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._backdrop_start()
        self._view.replay()

    def hideEvent(self, event) -> None:
        self._backdrop_stop()
        super().hideEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        self._paint_backdrop(painter)