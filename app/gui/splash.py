"""Lively startup splash screen: bouncing logo, orbiting dots, loading bar, confetti burst.

Click anywhere (or press Esc) to skip it.
"""
from __future__ import annotations

import math
import random
import time
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PyQt6.QtWidgets import QDialog

from app.gui.sounds import sounds

LOGO_FILE = Path(__file__).resolve().parent / "assets" / "login_logo.png"

LOAD_TIME = 2.5   # seconds until the bar is full
HOLD_TIME = 0.55  # seconds of confetti after that
FADE_TIME = 0.30  # seconds to fade the window out

# (time in seconds, progress 0..1): the bar speeds up and slows down like real loading
KEYFRAMES = [(0.0, 0.0), (0.5, 0.10), (1.1, 0.38), (1.5, 0.52), (2.1, 0.86), (LOAD_TIME, 1.0)]
STATUS = [
    (0.12, "Starting up\u2026"),
    (0.40, "Connecting to the database\u2026"),
    (0.70, "Loading students and courses\u2026"),
    (0.99, "Preparing your dashboard\u2026"),
    (2.0, "Ready!"),
]
ACCENTS = ["#3b82f6", "#10b981", "#8b5cf6", "#f59e0b", "#ec4899"]


def _out_back(x: float) -> float:
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * (x - 1.0) ** 3 + c1 * (x - 1.0) ** 2


def _progress_at(t: float) -> float:
    if t <= KEYFRAMES[0][0]:
        return 0.0
    for (t0, p0), (t1, p1) in zip(KEYFRAMES, KEYFRAMES[1:]):
        if t <= t1:
            x = (t - t0) / (t1 - t0)
            x = x * x * (3 - 2 * x)  # smoothstep
            return p0 + (p1 - p0) * x
    return 1.0


class SplashScreen(QDialog):
    """Frameless animated splash. Use:  SplashScreen().exec()"""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                            | Qt.WindowType.Dialog)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setStyleSheet("QDialog { background: transparent; }")
        self.setFixedSize(580, 420)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._logo = QPixmap(str(LOGO_FILE)) if LOGO_FILE.is_file() else QPixmap()
        if not self._logo.isNull():
            self._logo = self._logo.scaled(
                260, 260, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
            )
        self._particles: list[dict] = []
        self._burst_done = False
        self._t0 = 0.0
        self._last = 0.0
        self._t = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(16)  # ~60 frames per second
        self._timer.timeout.connect(self._tick)

    # --------------------------------------------------------------- control
    def showEvent(self, event) -> None:
        super().showEvent(event)
        screen = self.screen()
        if screen is not None:
            geo = screen.availableGeometry()
            self.move(geo.center().x() - self.width() // 2, geo.center().y() - self.height() // 2)
        self._t0 = self._last = time.monotonic()
        self._timer.start()

    def mousePressEvent(self, event) -> None:
        self._finish()

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key.Key_Escape, Qt.Key.Key_Return, Qt.Key.Key_Space):
            self._finish()
        else:
            super().keyPressEvent(event)

    def _finish(self) -> None:
        self._timer.stop()
        self.setWindowOpacity(1.0)
        self.accept()

    def _tick(self) -> None:
        now = time.monotonic()
        dt = now - self._last
        self._last = now
        self._t = now - self._t0

        if self._t >= LOAD_TIME and not self._burst_done:
            self._burst_done = True
            self._spawn_burst()
        for p in self._particles:
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
            p["vy"] += 420 * dt  # gravity
            p["life"] -= dt * 1.1
        self._particles = [p for p in self._particles if p["life"] > 0]

        end_of_hold = LOAD_TIME + HOLD_TIME
        if self._t >= end_of_hold:
            fade = (self._t - end_of_hold) / FADE_TIME
            if fade >= 1.0:
                self._finish()
                return
            self.setWindowOpacity(max(0.0, 1.0 - fade))
        self.update()

    def _spawn_burst(self) -> None:
        sounds.play("ready")
        cx, cy = self.width() / 2, 150
        for _ in range(46):
            angle = random.uniform(0, 2 * math.pi)
            speed = random.uniform(140, 380)
            self._particles.append({
                "x": cx, "y": cy,
                "vx": math.cos(angle) * speed, "vy": math.sin(angle) * speed - 120,
                "life": random.uniform(0.7, 1.0), "size": random.uniform(3, 6.5),
                "color": QColor(random.choice(ACCENTS)),
            })

    # ----------------------------------------------------------------- paint
    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        t = self._t

        card = QPainterPath()
        card.addRoundedRect(QRectF(8, 8, w - 16, h - 16), 26, 26)
        background = QLinearGradient(0, 0, w, h)
        background.setColorAt(0.0, QColor("#0f172a"))
        background.setColorAt(1.0, QColor("#1e293b"))
        painter.fillPath(card, background)

        painter.save()
        painter.setClipPath(card)
        for index, color in enumerate(("#3b82f6", "#8b5cf6")):  # slowly drifting colour glows
            gx = w * (0.28 + 0.44 * index) + math.sin(t * 0.9 + index * 2) * 50
            gy = 120 + math.cos(t * 0.7 + index) * 36
            glow = QRadialGradient(QPointF(gx, gy), 190)
            c0, c1 = QColor(color), QColor(color)
            c0.setAlpha(70)
            c1.setAlpha(0)
            glow.setColorAt(0.0, c0)
            glow.setColorAt(1.0, c1)
            painter.fillRect(QRectF(0, 0, w, h), glow)
        painter.restore()
        painter.setPen(QPen(QColor("#334155"), 1.4))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(card)

        cx, cy = w / 2, 150.0
        self._paint_orbit(painter, cx, cy, t)
        self._paint_logo(painter, cx, cy, t)
        self._paint_texts(painter, w, t)
        self._paint_bar(painter, w, h, t)

        painter.setPen(Qt.PenStyle.NoPen)  # confetti
        for p in self._particles:
            color = QColor(p["color"])
            color.setAlphaF(max(0.0, min(1.0, p["life"])))
            painter.setBrush(color)
            painter.drawEllipse(QPointF(p["x"], p["y"]), p["size"], p["size"])

    def _paint_orbit(self, painter: QPainter, cx: float, cy: float, t: float) -> None:
        appear = max(0.0, min(1.0, (t - 0.3) / 0.6))
        count = 12
        painter.setPen(Qt.PenStyle.NoPen)
        for i in range(count):
            angle = t * 1.7 + i * 2 * math.pi / count
            radius = (88 + 5 * math.sin(t * 3 + i)) * appear
            color = QColor(ACCENTS[i % len(ACCENTS)])
            color.setAlpha(int((110 + 110 * ((i % 4) / 3)) * appear))
            painter.setBrush(color)
            size = 3.0 + (i % 3) * 1.3
            painter.drawEllipse(QPointF(cx + math.cos(angle) * radius, cy + math.sin(angle) * radius * 0.92),
                                size, size)

    def _paint_logo(self, painter: QPainter, cx: float, cy: float, t: float) -> None:
        pop = _out_back(max(0.0, min(1.0, t / 0.85)))        # bounces in
        pulse = 1.0 + 0.025 * math.sin(t * 4.2) if t > 0.85 else 1.0  # then breathes
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(-18 * (1.0 - min(pop, 1.0)))
        painter.scale(pop * pulse, pop * pulse)
        if not self._logo.isNull():
            painter.drawPixmap(QRectF(-62, -62, 124, 124), self._logo, QRectF(self._logo.rect()))
        else:  # fallback if the logo file is missing
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#2563eb"))
            painter.drawEllipse(QPointF(0, 0), 60, 60)
            font = QFont(self.font())
            font.setPointSizeF(26)
            font.setBold(True)
            painter.setFont(font)
            painter.setPen(QColor("#ffffff"))
            painter.drawText(QRectF(-60, -60, 120, 120), Qt.AlignmentFlag.AlignCenter, "SP")
        painter.restore()

    def _paint_texts(self, painter: QPainter, w: float, t: float) -> None:
        appear = max(0.0, min(1.0, (t - 0.55) / 0.6))
        rise = (1.0 - appear) * 16
        title_font = QFont(self.font())
        title_font.setPointSizeF(21)
        title_font.setBold(True)
        painter.setFont(title_font)
        color = QColor("#ffffff")
        color.setAlphaF(appear)
        painter.setPen(color)
        painter.drawText(QRectF(0, 252 + rise, w, 36), Qt.AlignmentFlag.AlignCenter, "Student Learning Portal")
        sub_font = QFont(self.font())
        sub_font.setPointSizeF(10)
        painter.setFont(sub_font)
        sub = QColor("#94a3b8")
        sub.setAlphaF(appear)
        painter.setPen(sub)
        painter.drawText(QRectF(0, 288 + rise, w, 22), Qt.AlignmentFlag.AlignCenter,
                         "Your academic workspace is getting ready")

    def _paint_bar(self, painter: QPainter, w: float, h: float, t: float) -> None:
        progress = _progress_at(t)
        left, right = 90.0, w - 90.0
        top, height = h - 82.0, 12.0
        track = QRectF(left, top, right - left, height)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#0f172a"))
        painter.drawRoundedRect(track, 6, 6)

        fill_w = track.width() * progress
        if fill_w > 1:
            fill = QRectF(left, top, fill_w, height)
            gradient = QLinearGradient(fill.topLeft(), fill.topRight())
            gradient.setColorAt(0.0, QColor("#3b82f6"))
            gradient.setColorAt(0.6, QColor("#8b5cf6"))
            gradient.setColorAt(1.0, QColor("#10b981"))
            painter.setBrush(gradient)
            painter.drawRoundedRect(fill, 6, 6)

            painter.save()  # shine that sweeps across the filled part
            clip = QPainterPath()
            clip.addRoundedRect(fill, 6, 6)
            painter.setClipPath(clip)
            sweep = ((t * 0.9) % 1.0) * (fill_w + 80) - 40
            shine = QLinearGradient(left + sweep - 30, 0, left + sweep + 30, 0)
            shine.setColorAt(0.0, QColor(255, 255, 255, 0))
            shine.setColorAt(0.5, QColor(255, 255, 255, 110))
            shine.setColorAt(1.0, QColor(255, 255, 255, 0))
            painter.fillRect(fill, shine)
            painter.restore()

        small = QFont(self.font())
        small.setPointSizeF(9.5)
        painter.setFont(small)
        painter.setPen(QColor("#cbd5e1"))
        status = STATUS[-1][1]
        for limit, text in STATUS:
            if progress < limit:
                status = text
                break
        painter.drawText(QRectF(left, top + 18, 300, 22), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                         status)
        painter.setPen(QColor("#f8fafc"))
        painter.drawText(QRectF(right - 80, top + 18, 80, 22), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                         f"{int(round(progress * 100))}%")