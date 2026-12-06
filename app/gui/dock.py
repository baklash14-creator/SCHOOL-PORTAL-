"""Floating bottom dock (like a phone's navigation bar) with painted icons.

- a glowing bubble glides (with a little bounce) to the selected item,
- icons grow and lift when the mouse is over them and shrink when pressed.
"""
from __future__ import annotations

import math

from PyQt6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QTimer, QVariantAnimation, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QWidget

from app.gui.widgets import blend


def _star() -> QPainterPath:
    path = QPainterPath()
    for i in range(10):
        radius = 9.5 if i % 2 == 0 else 4.2
        angle = -math.pi / 2 + i * math.pi / 5
        point = QPointF(12 + radius * math.cos(angle), 12.6 + radius * math.sin(angle))
        path.moveTo(point) if i == 0 else path.lineTo(point)
    path.closeSubpath()
    return path


def _icon_paths(key: str) -> list[QPainterPath]:
    """Simple line icons drawn in a 24 x 24 box."""
    paths: list[QPainterPath] = []

    def new() -> QPainterPath:
        path = QPainterPath()
        paths.append(path)
        return path

    if key == "dashboard":
        for x, y in ((3, 3), (14, 3), (3, 14), (14, 14)):
            new().addRoundedRect(QRectF(x, y, 7, 7), 2, 2)
    elif key == "students":
        new().addEllipse(QPointF(12, 8), 4, 4)
        p = new()
        p.moveTo(4, 21)
        p.quadTo(4, 14, 12, 14)
        p.quadTo(20, 14, 20, 21)
    elif key == "teachers":
        p = new()
        p.moveTo(12, 4)
        p.lineTo(22, 9)
        p.lineTo(12, 14)
        p.lineTo(2, 9)
        p.closeSubpath()
        p = new()
        p.moveTo(6, 11.5)
        p.lineTo(6, 16)
        p.quadTo(12, 20.5, 18, 16)
        p.lineTo(18, 11.5)
    elif key == "departments":
        new().addRoundedRect(QRectF(4, 3, 16, 18), 2, 2)
        new().addRect(QRectF(10, 15, 4, 6))
        for x, y in ((8, 7), (14, 7), (8, 11), (14, 11)):
            p = new()
            p.moveTo(x, y)
            p.lineTo(x + 2, y)
    elif key == "courses":
        p = new()
        p.moveTo(4, 5)
        p.quadTo(8, 3, 12, 5)
        p.quadTo(16, 3, 20, 5)
        p.lineTo(20, 19)
        p.quadTo(16, 17, 12, 19)
        p.quadTo(8, 17, 4, 19)
        p.closeSubpath()
        p = new()
        p.moveTo(12, 5)
        p.lineTo(12, 19)
    elif key == "enrollments":
        new().addRoundedRect(QRectF(5, 4, 14, 17), 2.5, 2.5)
        new().addRoundedRect(QRectF(9, 2, 6, 4), 1.5, 1.5)
        p = new()
        p.moveTo(8.5, 13)
        p.lineTo(11, 15.5)
        p.lineTo(15.5, 10.5)
    elif key == "results":
        paths.append(_star())
    elif key == "reports":
        p = new()
        p.moveTo(6, 3)
        p.lineTo(14, 3)
        p.lineTo(19, 8)
        p.lineTo(19, 21)
        p.lineTo(6, 21)
        p.closeSubpath()
        p = new()
        p.moveTo(14, 3)
        p.lineTo(14, 8)
        p.lineTo(19, 8)
        for y in (13, 17):
            p = new()
            p.moveTo(9, y)
            p.lineTo(16, y)
    elif key == "activity":  # a clock
        new().addEllipse(QPointF(12, 12), 9, 9)
        p = new()
        p.moveTo(12, 7)
        p.lineTo(12, 12)
        p.lineTo(15.5, 14)
    else:  # "profile": an ID card
        new().addRoundedRect(QRectF(3, 5, 18, 14), 3, 3)
        new().addEllipse(QPointF(9, 10.5), 2.2, 2.2)
        p = new()
        p.moveTo(5.5, 16)
        p.quadTo(9, 12.6, 12.5, 16)
        for y in (10, 14):
            p = new()
            p.moveTo(14.5, y)
            p.lineTo(18.5, y)
    return paths


_ICON_CACHE: dict[str, list[QPainterPath]] = {}


def draw_icon(painter: QPainter, key: str, center: QPointF, size: float, color: QColor) -> None:
    if key not in _ICON_CACHE:
        _ICON_CACHE[key] = _icon_paths(key)
    painter.save()
    painter.translate(center.x() - size / 2, center.y() - size / 2)
    painter.scale(size / 24.0, size / 24.0)
    painter.setPen(QPen(color, 1.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for path in _ICON_CACHE[key]:
        painter.drawPath(path)
    painter.restore()


class FloatingDock(QWidget):
    """The dock itself. Add items, then listen to currentChanged(int)."""

    currentChanged = pyqtSignal(int)
    HEIGHT = 98
    MAX_ITEM_WIDTH = 96

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFixedHeight(self.HEIGHT)
        self.setMouseTracking(True)
        self._items: list[tuple[str, str]] = []
        self._current = -1
        self._hover = -1
        self._pressed = -1
        self._hover_amt: list[float] = []
        self._press_amt: list[float] = []
        self._pos = 0.0  # bubble position in "item units" (resize-safe)

        self._bubble = QVariantAnimation(self)
        self._bubble.setDuration(480)
        self._bubble.setEasingCurve(QEasingCurve.Type.OutBack)  # small bounce at the end
        self._bubble.valueChanged.connect(self._on_bubble)

        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._step)

    # ------------------------------------------------------------------ API
    def add_item(self, label: str, icon: str) -> None:
        self._items.append((label, icon))
        self._hover_amt.append(0.0)
        self._press_amt.append(0.0)
        if self._current == -1:
            self._current = 0
            self._pos = 0.0
        self.update()

    def current(self) -> int:
        return self._current

    def set_current(self, index: int, emit: bool = False) -> None:
        if index == self._current or not 0 <= index < len(self._items):
            return
        self._bubble.stop()
        self._bubble.setStartValue(self._pos)
        self._bubble.setEndValue(float(index))
        self._bubble.start()
        self._current = index
        if emit:
            self.currentChanged.emit(index)
        self.update()

    # --------------------------------------------------------------- geometry
    def _layout(self) -> tuple[float, float, QRectF]:
        count = max(1, len(self._items))
        item_w = min(float(self.MAX_ITEM_WIDTH), (self.width() - 40.0) / count)
        total = item_w * count + 24.0
        x0 = (self.width() - total) / 2.0
        return x0, item_w, QRectF(x0, 12, total, 68)

    def _index_at(self, pos: QPointF) -> int:
        x0, item_w, pill = self._layout()
        if not pill.contains(pos):
            return -1
        index = int((pos.x() - (x0 + 12)) / item_w)
        return index if 0 <= index < len(self._items) else -1

    # ------------------------------------------------------------- animation
    def _on_bubble(self, value) -> None:
        self._pos = float(value)
        self.update()

    def _wake(self) -> None:
        if not self._timer.isActive():
            self._timer.start()

    def _step(self) -> None:
        settled = True
        for i in range(len(self._items)):
            hover_target = 1.0 if i == self._hover else 0.0
            press_target = 1.0 if i == self._pressed else 0.0
            self._hover_amt[i] += (hover_target - self._hover_amt[i]) * 0.28
            self._press_amt[i] += (press_target - self._press_amt[i]) * 0.40
            if abs(hover_target - self._hover_amt[i]) < 0.01:
                self._hover_amt[i] = hover_target
            if abs(press_target - self._press_amt[i]) < 0.01:
                self._press_amt[i] = press_target
            if self._hover_amt[i] != hover_target or self._press_amt[i] != press_target:
                settled = False
        if settled:
            self._timer.stop()
        self.update()

    # ------------------------------------------------------------------ mouse
    def mouseMoveEvent(self, event) -> None:
        index = self._index_at(event.position())
        if index != self._hover:
            self._hover = index
            self.setCursor(Qt.CursorShape.PointingHandCursor if index >= 0 else Qt.CursorShape.ArrowCursor)
            self._wake()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover = -1
        self._pressed = -1
        self._wake()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._pressed = self._index_at(event.position())
            self._wake()

    def mouseReleaseEvent(self, event) -> None:
        index = self._index_at(event.position())
        if event.button() == Qt.MouseButton.LeftButton and index >= 0 and index == self._pressed:
            self.set_current(index, emit=True)
        self._pressed = -1
        self._wake()

    # ------------------------------------------------------------------ paint
    def paintEvent(self, event) -> None:
        if not self._items:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        x0, item_w, pill = self._layout()

        for i in range(9):  # soft shadow under the floating pill
            grow = i * 1.6
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(0, 0, 0, max(0, 22 - i * 2)))
            painter.drawRoundedRect(pill.adjusted(-grow, -grow + 6, grow, grow + 6), 32 + grow, 32 + grow)

        body = QLinearGradient(pill.topLeft(), pill.bottomLeft())
        body.setColorAt(0.0, QColor(36, 50, 71, 245))
        body.setColorAt(1.0, QColor(15, 23, 42, 250))
        painter.setBrush(body)
        painter.setPen(QPen(QColor("#334155"), 1.2))
        painter.drawRoundedRect(pill, 32, 32)
        painter.setPen(QPen(QColor(255, 255, 255, 28), 1))  # light edge on top
        painter.drawLine(QPointF(pill.left() + 30, pill.top() + 1), QPointF(pill.right() - 30, pill.top() + 1))

        # glowing bubble behind the selected item
        bubble_cx = x0 + 12 + item_w * (self._pos + 0.5)
        bubble = QRectF(bubble_cx - (item_w - 8) / 2, pill.top() + 7, item_w - 8, pill.height() - 14)
        for i in range(5):
            glow = QColor("#3b82f6")
            glow.setAlpha(16 - i * 3)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(glow)
            painter.drawRoundedRect(bubble.adjusted(-i * 2.5, -i * 2.5, i * 2.5, i * 2.5), 24 + i * 2, 24 + i * 2)
        fill = QLinearGradient(bubble.topLeft(), bubble.bottomRight())
        fill.setColorAt(0.0, QColor("#3b82f6"))
        fill.setColorAt(1.0, QColor("#8b5cf6"))
        painter.setBrush(fill)
        painter.drawRoundedRect(bubble, 24, 24)

        label_font = QFont(self.font())
        label_font.setPointSizeF(8)
        show_labels = item_w >= 66
        for i, (label, icon) in enumerate(self._items):
            cx = x0 + 12 + item_w * (i + 0.5)
            hover, press = self._hover_amt[i], self._press_amt[i]
            is_current = i == self._current
            near = max(0.0, 1.0 - abs(self._pos - i))  # how much the bubble is over this item
            color = blend(blend(QColor("#94a3b8"), QColor("#e2e8f0"), hover), QColor("#ffffff"), near)

            scale = 1.0 + 0.22 * hover - 0.16 * press + 0.06 * near
            lift = -4.0 * hover
            show_label = show_labels or is_current
            icon_cy = pill.center().y() + lift - (7 if show_label else 0)
            draw_icon(painter, icon, QPointF(cx, icon_cy), 25.0 * scale, color)

            if show_label:
                label_font.setBold(is_current)
                painter.setFont(label_font)
                painter.setPen(color)
                text = QFontMetrics(label_font).elidedText(label, Qt.TextElideMode.ElideRight, int(item_w - 8))
                painter.drawText(QRectF(cx - item_w / 2, pill.center().y() + 9 + lift * 0.5, item_w, 18),
                                 Qt.AlignmentFlag.AlignCenter, text)