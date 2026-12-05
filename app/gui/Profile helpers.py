"""Helpers used by profiles.py: animated background, hover button, scroll styling and staggered fade."""
from __future__ import annotations

import random

from PyQt6.QtCore import (
    QAbstractAnimation,
    QEasingCurve,
    QPointF,
    QPropertyAnimation,
    QSequentialAnimationGroup,
    Qt,
    QTimer,
)
from PyQt6.QtGui import QColor, QLinearGradient, QPainter, QRadialGradient
from PyQt6.QtWidgets import QGraphicsOpacityEffect, QPushButton, QScrollArea, QWidget


class BackdropMixin:
    """Dark background with soft coloured lights that drift slowly."""

    def _init_backdrop(self, seed: int = 1, fps: int = 20) -> None:
        rng = random.Random(seed)
        colors = ("#3b82f6", "#8b5cf6", "#10b981", "#0ea5e9")
        self._blobs = [
            [rng.random(), rng.random(), rng.uniform(-0.02, 0.02), rng.uniform(-0.02, 0.02), color]
            for color in colors
        ]
        self._backdrop_timer = QTimer(self)
        self._backdrop_timer.setInterval(int(1000 / fps))
        self._backdrop_timer.timeout.connect(self._backdrop_step)

    def _backdrop_start(self) -> None:
        self._backdrop_timer.start()

    def _backdrop_stop(self) -> None:
        self._backdrop_timer.stop()

    def _backdrop_step(self) -> None:
        dt = self._backdrop_timer.interval() / 1000
        for blob in self._blobs:
            for axis in (0, 1):
                blob[axis] += blob[axis + 2] * dt
                if not 0.0 <= blob[axis] <= 1.0:
                    blob[axis] = max(0.0, min(1.0, blob[axis]))
                    blob[axis + 2] = -blob[axis + 2]
        self.update()

    def _paint_backdrop(self, painter: QPainter) -> None:
        rect = self.rect()
        base = QLinearGradient(0, 0, 0, rect.height())
        base.setColorAt(0.0, QColor("#111c33"))
        base.setColorAt(1.0, QColor("#0f172a"))
        painter.fillRect(rect, base)
        radius = max(rect.width(), rect.height()) * 0.35
        for x, y, _, _, color in self._blobs:
            center = QPointF(x * rect.width(), y * rect.height())
            glow = QRadialGradient(center, radius)
            inner, outer = QColor(color), QColor(color)
            inner.setAlpha(48)
            outer.setAlpha(0)
            glow.setColorAt(0.0, inner)
            glow.setColorAt(1.0, outer)
            painter.fillRect(rect, glow)


class HoverButton(QPushButton):
    def __init__(self, text: str = "", parent=None) -> None:
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet(
            "QPushButton { background: #2563eb; color: white; border: none;"
            " border-radius: 8px; padding: 9px 18px; font-weight: 600; }"
            "QPushButton:hover { background: #3b82f6; }"
            "QPushButton:pressed { background: #1d4ed8; }"
        )


def make_scroll_transparent(scroll: QScrollArea, content: QWidget) -> None:
    scroll.setFrameShape(QScrollArea.Shape.NoFrame)
    scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
    scroll.viewport().setAutoFillBackground(False)
    content.setObjectName("ScrollContent")
    content.setStyleSheet("QWidget#ScrollContent { background: transparent; }")


def _clear_effect(widget: QWidget) -> None:
    try:
        widget.setGraphicsEffect(None)
    except RuntimeError:
        pass  # the widget was already deleted


def stagger_fade(parent, widgets, step_ms: int = 80, duration: int = 400) -> list:
    """Fade widgets in one after another and return the running animations."""
    groups = []
    for index, widget in enumerate(widgets):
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
        group.stateChanged.connect(
            lambda new, _old, w=widget: _clear_effect(w) if new == QAbstractAnimation.State.Stopped else None
        )
        group.start()
        groups.append(group)
    return groups