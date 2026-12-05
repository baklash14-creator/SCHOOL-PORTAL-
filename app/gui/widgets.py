"""Small reusable animated widgets for the School Portal GUI."""
from __future__ import annotations

from PyQt6.QtCore import QEasingCurve, QPointF, QPropertyAnimation, Qt, QVariantAnimation
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QGraphicsOpacityEffect, QPushButton, QWidget


def blend(a: QColor, b: QColor, t: float) -> QColor:
    """Colour between a (t=0) and b (t=1)."""
    t = max(0.0, min(1.0, float(t)))
    return QColor(
        round(a.red() + (b.red() - a.red()) * t),
        round(a.green() + (b.green() - a.green()) * t),
        round(a.blue() + (b.blue() - a.blue()) * t),
    )


def fade_in(widget: QWidget, duration: int = 260) -> QPropertyAnimation:
    """Fade a widget from transparent to opaque, then remove the effect again."""
    effect = QGraphicsOpacityEffect(widget)
    effect.setOpacity(0.0)
    widget.setGraphicsEffect(effect)
    anim = QPropertyAnimation(effect, b"opacity", widget)
    anim.setDuration(duration)
    anim.setStartValue(0.0)
    anim.setEndValue(1.0)
    anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def _done() -> None:
        try:
            widget.setGraphicsEffect(None)
        except RuntimeError:  # widget already closed
            pass

    anim.finished.connect(_done)
    anim.start()
    return anim


class PulseDot(QWidget):
    """A small 'live' indicator: a solid dot with a ring that expands and fades, forever."""

    def __init__(self, color: str = "#22c55e", parent=None) -> None:
        super().__init__(parent)
        self.setFixedSize(18, 18)
        self._color = QColor(color)
        self._phase = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(1700)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setLoopCount(-1)
        self._anim.valueChanged.connect(self._on_tick)

    def _on_tick(self, value) -> None:
        self._phase = float(value)
        self.update()

    def start(self) -> None:
        if self._anim.state() != QVariantAnimation.State.Running:
            self._anim.start()

    def stop(self) -> None:
        self._anim.stop()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        center = QPointF(self.width() / 2, self.height() / 2)
        ring = QColor(self._color)
        ring.setAlpha(int(170 * (1.0 - self._phase)))
        painter.setPen(QPen(ring, 1.6))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        radius = 3.5 + 5.0 * self._phase
        painter.drawEllipse(center, radius, radius)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self._color)
        painter.drawEllipse(center, 3.5, 3.5)


class HoverButton(QPushButton):
    """Button whose colours glide to the hover colours instead of jumping."""

    _BG = QColor("#334155")
    _BG_HOVER = QColor("#2563eb")
    _BORDER = QColor("#475569")
    _BORDER_HOVER = QColor("#60a5fa")

    def __init__(self, text: str, parent=None) -> None:
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._t = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(170)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._apply)
        self._apply(0.0)

    def _apply(self, t) -> None:
        self._t = float(t)
        bg = blend(self._BG, self._BG_HOVER, self._t).name()
        border = blend(self._BORDER, self._BORDER_HOVER, self._t).name()
        self.setStyleSheet(
            f"QPushButton {{ background-color: {bg}; color: #f8fafc; border: 1px solid {border};"
            f" border-radius: 8px; padding: 10px 18px; font-weight: 600; }}"
            f"QPushButton:pressed {{ background-color: #1d4ed8; }}"
        )

    def _glide_to(self, end: float) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._t)
        self._anim.setEndValue(end)
        self._anim.start()

    def enterEvent(self, event) -> None:
        self._glide_to(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._glide_to(0.0)
        super().leaveEvent(event)