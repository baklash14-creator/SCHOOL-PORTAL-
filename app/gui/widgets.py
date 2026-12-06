"""Small reusable animated widgets for the School Portal GUI."""
from __future__ import annotations

import math
import random

from PyQt6.QtCore import (
    QEasingCurve,
    QEvent,
    QObject,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSequentialAnimationGroup,
    Qt,
    QTimer,
    QVariantAnimation,
)
from PyQt6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PyQt6.QtWidgets import (
    QAbstractSpinBox,
    QComboBox,
    QFrame,
    QGraphicsDropShadowEffect,
    QGraphicsOpacityEffect,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QTextEdit,
    QWidget,
)

from app.gui.sounds import sounds  # noqa: E402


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


# =====================================================================================
# Helpers added for the dock, profiles and moving backgrounds
# =====================================================================================
def _clear_effect(widget: QWidget) -> None:
    try:
        widget.setGraphicsEffect(None)
    except RuntimeError:  # widget already closed
        pass


def stagger_fade(parent: QObject, widgets: list, step_ms: int = 70, duration: int = 420) -> list:
    """Fade several widgets in one after another. Returns the animation groups (keep them alive)."""
    groups = []
    for index, widget in enumerate(widgets):
        widget.setGraphicsEffect(None)
        effect = QGraphicsOpacityEffect(widget)
        effect.setOpacity(0.0)
        widget.setGraphicsEffect(effect)
        fade = QPropertyAnimation(effect, b"opacity")
        fade.setDuration(duration)
        fade.setStartValue(0.0)
        fade.setEndValue(1.0)
        fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        group = QSequentialAnimationGroup(parent)
        group.addPause(index * step_ms)
        group.addAnimation(fade)
        group.finished.connect(lambda w=widget: _clear_effect(w))
        group.start()
        groups.append(group)
    return groups


def make_scroll_transparent(scroll: QScrollArea, content: QWidget) -> None:
    """Let a painted background (see Backdrop) show through a scroll area."""
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setStyleSheet(
        "QScrollArea { background: transparent; border: none; }"
        "QScrollArea > QWidget { background: transparent; }"
    )
    content.setObjectName("TransparentContent")
    content.setStyleSheet("QWidget#TransparentContent { background: transparent; }")


class Backdrop:
    """Drifting colour glows plus slowly floating shapes. Call paint() from any paintEvent."""

    COLORS = ("#3b82f6", "#8b5cf6", "#10b981", "#f59e0b", "#ec4899")

    def __init__(self, seed: int = 1, count: int = 16) -> None:
        rng = random.Random(seed)
        self._blobs = [
            {
                "fx": rng.random(), "fy": rng.random(), "r": rng.uniform(220, 340),
                "color": QColor(self.COLORS[i % len(self.COLORS)]),
                "sx": rng.uniform(0.05, 0.12), "sy": rng.uniform(0.04, 0.10),
                "ph": rng.uniform(0, 6.28),
            }
            for i in range(3)
        ]
        self._shapes = [
            {
                "x": rng.random(), "y": rng.random() * 1.2, "size": rng.uniform(14, 70),
                "speed": rng.uniform(0.006, 0.022), "phase": rng.uniform(0, 6.28),
                "sway": rng.uniform(0.01, 0.04),
                "kind": rng.choice(("circle", "ring", "square", "diamond")),
                "color": QColor(rng.choice(self.COLORS)), "spin": rng.uniform(-30, 30),
                "alpha": rng.randint(24, 50),
            }
            for _ in range(count)
        ]

    def paint(self, painter: QPainter, w: float, h: float, t: float) -> None:
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        base = QLinearGradient(0, 0, w * 0.4, h)
        base.setColorAt(0.0, QColor("#0b1220"))
        base.setColorAt(1.0, QColor("#111c33"))
        painter.fillRect(QRectF(0, 0, w, h), base)

        for blob in self._blobs:  # big soft colour glows that drift around
            cx = (blob["fx"] + 0.18 * math.sin(t * blob["sx"] + blob["ph"])) * w
            cy = (blob["fy"] + 0.18 * math.cos(t * blob["sy"] + blob["ph"])) * h
            radius = blob["r"]
            inner, outer = QColor(blob["color"]), QColor(blob["color"])
            inner.setAlpha(46)
            outer.setAlpha(0)
            glow = QRadialGradient(QPointF(cx, cy), radius)
            glow.setColorAt(0.0, inner)
            glow.setColorAt(1.0, outer)
            painter.fillRect(QRectF(cx - radius, cy - radius, radius * 2, radius * 2), glow)

        for shape in self._shapes:  # small shapes that float upwards and sway
            y = ((shape["y"] - t * shape["speed"]) % 1.2) - 0.1
            x = shape["x"] + math.sin(t * 0.4 + shape["phase"]) * shape["sway"]
            size = shape["size"]
            color = QColor(shape["color"])
            color.setAlpha(shape["alpha"])
            painter.save()
            painter.translate(x * w, y * h)
            painter.rotate(t * shape["spin"])
            kind = shape["kind"]
            if kind == "ring":
                painter.setPen(QPen(color, 2.2))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(QPointF(0, 0), size / 2, size / 2)
            else:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(color)
                if kind == "circle":
                    painter.drawEllipse(QPointF(0, 0), size / 2, size / 2)
                else:
                    if kind == "diamond":
                        painter.rotate(45)
                        size *= 0.75
                    painter.drawRoundedRect(QRectF(-size / 2, -size / 2, size, size), 8, 8)
            painter.restore()
        painter.restore()


class BackdropMixin:
    """Add to a QWidget/QDialog:  class X(BackdropMixin, QWidget)  - then call
    self._init_backdrop(), start/stop it in show/hide, and self._paint_backdrop(painter) in paintEvent."""

    ANIMATED_BACKGROUND = True  # set to False on a class to switch the moving background off

    def _init_backdrop(self, seed: int = 1, fps: int = 20) -> None:
        self._backdrop = Backdrop(seed)
        self._backdrop_time = 0.0
        self._backdrop_step = 1.0 / fps
        self._backdrop_timer = QTimer(self)
        self._backdrop_timer.setInterval(int(1000 / fps))
        self._backdrop_timer.timeout.connect(self._backdrop_tick)

    def _backdrop_tick(self) -> None:
        self._backdrop_time += self._backdrop_step
        self.update()

    def _backdrop_start(self) -> None:
        if self.ANIMATED_BACKGROUND and not self._backdrop_timer.isActive():
            self._backdrop_timer.start()

    def _backdrop_stop(self) -> None:
        self._backdrop_timer.stop()

    def _paint_backdrop(self, painter: QPainter) -> None:
        self._backdrop.paint(painter, self.width(), self.height(), self._backdrop_time)


class RippleOverlay(QWidget):
    """Expanding, fading circle drawn on top of a button when it is pressed."""

    def __init__(self, button: QWidget, pos: QPointF) -> None:
        super().__init__(button)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setGeometry(button.rect())
        self._pos = QPointF(pos)
        w, h = button.width(), button.height()
        self._max = math.hypot(max(pos.x(), w - pos.x()), max(pos.y(), h - pos.y()))
        self._t = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(520)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_tick)
        self._anim.finished.connect(self.deleteLater)
        self.show()
        self.raise_()
        self._anim.start()

    def _on_tick(self, value) -> None:
        self._t = float(value)
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()), 8, 8)
        painter.setClipPath(clip)
        color = QColor(255, 255, 255, int(95 * (1.0 - self._t)))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        radius = self._max * self._t
        painter.drawEllipse(self._pos, radius, radius)


class UiEffects(QObject):
    """Application-wide effects:  app.installEventFilter(UiEffects(app))

    - every QPushButton gets a ripple when pressed,
    - text boxes, drop-downs and spin boxes get a soft blue glow while they have focus.
    """

    _GLOW_TYPES = (QLineEdit, QComboBox, QAbstractSpinBox, QPlainTextEdit, QTextEdit)
    _WATCHED = {QEvent.Type.MouseButtonPress, QEvent.Type.FocusIn, QEvent.Type.FocusOut, QEvent.Type.Show}

    def eventFilter(self, obj, event) -> bool:
        kind = event.type()
        if kind not in self._WATCHED:
            return False
        try:
            if kind == QEvent.Type.Show:  # warning / error boxes get the error sound
                if isinstance(obj, QMessageBox) and obj.icon() in (QMessageBox.Icon.Warning, QMessageBox.Icon.Critical):
                    sounds.play("error")
            elif kind == QEvent.Type.MouseButtonPress:
                if (isinstance(obj, QPushButton) and obj.isEnabled()
                        and event.button() == Qt.MouseButton.LeftButton):
                    RippleOverlay(obj, event.position())
                    sounds.play("click")
            elif isinstance(obj, self._GLOW_TYPES):
                if not isinstance(obj.parent(), (QAbstractSpinBox, QComboBox)):  # skip inner editors
                    self._glow(obj, kind == QEvent.Type.FocusIn)
        except RuntimeError:  # a widget was deleted while handling the event
            pass
        return False

    @staticmethod
    def _glow(widget: QWidget, on: bool) -> None:
        effect = widget.graphicsEffect()
        old = getattr(widget, "_glow_anim", None)
        if old is not None:
            old.stop()
        if on:
            if effect is not None and not isinstance(effect, QGraphicsDropShadowEffect):
                return  # another effect is active - leave it alone
            if effect is None:
                effect = QGraphicsDropShadowEffect(widget)
                effect.setOffset(0, 0)
                effect.setColor(QColor(59, 130, 246, 210))
                effect.setBlurRadius(0)
                widget.setGraphicsEffect(effect)
            end = 22.0
        else:
            if not isinstance(effect, QGraphicsDropShadowEffect):
                return
            end = 0.0
        anim = QPropertyAnimation(effect, b"blurRadius", widget)
        anim.setDuration(240)
        anim.setStartValue(effect.blurRadius())
        anim.setEndValue(end)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        if not on:
            anim.finished.connect(lambda w=widget: UiEffects._drop_glow(w))
        widget._glow_anim = anim
        anim.start()

    @staticmethod
    def _drop_glow(widget: QWidget) -> None:
        try:
            if isinstance(widget.graphicsEffect(), QGraphicsDropShadowEffect):
                widget.setGraphicsEffect(None)
        except RuntimeError:
            pass