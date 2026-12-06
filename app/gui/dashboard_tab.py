"""Interactive Role-Aware Dashboard Tab (Admin, Teacher, Student) with animated KPI cards."""
from __future__ import annotations

import math
import re
import time
from datetime import datetime

from PyQt6.QtCore import (
    QEasingCurve,
    QParallelAnimationGroup,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSequentialAnimationGroup,
    Qt,
    QVariantAnimation,
    pyqtSignal,
)
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QGraphicsOpacityEffect,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QScrollArea,
    QSizePolicy,
    QStyledItemDelegate,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.auth import UserSession
from app.gui.export_bar import ExportBar, table_data
from app.gui.widgets import BackdropMixin, HoverButton, PulseDot, blend, make_scroll_transparent


def _resolve_registry(container):
    return getattr(container, "registry", container)


def _count_items(container) -> int:
    reg = _resolve_registry(container)
    if reg is None:
        return 0
    if hasattr(reg, "__len__"):
        return len(reg)
    if hasattr(reg, "all"):
        return len(reg.all())
    return 0


def _all_items(container) -> list:
    reg = _resolve_registry(container)
    if reg is None:
        return []
    if hasattr(reg, "all"):
        return list(reg.all())
    if hasattr(reg, "values"):
        return list(reg.values())
    if isinstance(reg, (list, tuple, set)):
        return list(reg)
    return []


def _get_item(container, item_id):
    reg = _resolve_registry(container)
    if reg is not None and hasattr(reg, "get"):
        return reg.get(item_id)
    return None


_NUMBER_RE = re.compile(r"^(-?\d+(?:\.\d+)?)(.*)$")


class CapacityCell(QWidget):
    """Progress-bar cell: green -> amber -> red as a course fills up. play() fades it in and fills it."""

    def __init__(self, enrolled, capacity, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("CapacityCell")
        self.setStyleSheet("QWidget#CapacityCell { background: transparent; }")
        enrolled = int(enrolled or 0)
        capacity = int(capacity or 0)
        self._pct = min(100, round(100 * enrolled / capacity)) if capacity else 0
        color = "#10b981" if self._pct < 70 else "#f59e0b" if self._pct < 90 else "#ef4444"
        self._bar = QProgressBar()
        self._bar.setRange(0, 100)
        self._bar.setValue(self._pct)
        self._bar.setTextVisible(True)
        self._bar.setFormat(f"{enrolled}/{capacity}")
        self._bar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._bar.setMinimumHeight(28)
        self._bar.setStyleSheet(
            "QProgressBar { background-color: #0f172a; border: 1px solid #334155;"
            " border-radius: 14px; color: #f8fafc; font-size: 10pt; font-weight: 700; }"
            f"QProgressBar::chunk {{ background-color: {color}; border-radius: 13px; }}"
        )
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 10, 8, 10)
        layout.addWidget(self._bar)
        self._seq = None

    def play(self, delay_ms: int = 0) -> None:
        if self._seq is not None:
            self._seq.stop()
            self._seq.deleteLater()
        effect = QGraphicsOpacityEffect(self)
        effect.setOpacity(0.0)
        self.setGraphicsEffect(effect)
        self._bar.setValue(0)
        fade = QPropertyAnimation(effect, b"opacity")
        fade.setDuration(350)
        fade.setStartValue(0.0)
        fade.setEndValue(1.0)
        fill = QPropertyAnimation(self._bar, b"value")
        fill.setDuration(800)
        fill.setStartValue(0)
        fill.setEndValue(self._pct)
        fill.setEasingCurve(QEasingCurve.Type.OutCubic)
        both = QParallelAnimationGroup()
        both.addAnimation(fade)
        both.addAnimation(fill)
        seq = QSequentialAnimationGroup(self)
        seq.addPause(max(0, int(delay_ms)))
        seq.addAnimation(both)
        seq.finished.connect(self._done)
        self._seq = seq
        seq.start()

    def _done(self) -> None:
        self._bar.setValue(self._pct)
        self.setGraphicsEffect(None)


class RowSlideDelegate(QStyledItemDelegate):
    """Paints table rows sliding in from the right and fading in, one row after another."""

    STAGGER = 70      # ms between rows
    DURATION = 450    # ms for one row
    DISTANCE = 90     # pixels the row travels

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.active = False
        self.time = 0.0

    def _progress(self, row: int) -> float:
        x = (self.time - row * self.STAGGER) / self.DURATION
        x = max(0.0, min(1.0, x))
        return 1.0 - (1.0 - x) ** 3  # ease-out

    def paint(self, painter, option, index) -> None:
        if not self.active:
            super().paint(painter, option, index)
            return
        progress = self._progress(index.row())
        if progress >= 1.0:
            super().paint(painter, option, index)
            return
        painter.save()
        painter.setOpacity(progress)
        painter.translate((1.0 - progress) * self.DISTANCE, 0)
        super().paint(painter, option, index)
        painter.restore()


def _capacity_item(code, title, enrolled, capacity) -> dict:
    """One bar for the chart: enrolled students, with the capacity drawn as a ghost bar behind it."""
    enrolled = int(enrolled or 0)
    capacity = int(capacity or 0)
    pct = round(100 * enrolled / capacity) if capacity else 0
    color = "#10b981" if pct < 70 else "#f59e0b" if pct < 90 else "#ef4444"
    return {
        "label": str(code),
        "value": float(enrolled),
        "ghost": float(capacity) if capacity else None,
        "color": color,
        "detail": f"{title}: {enrolled}/{capacity} seats ({pct}%)",
    }


def _out_back(x: float) -> float:
    """Ease-out with a small overshoot - gives the bars their bounce."""
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * (x - 1.0) ** 3 + c1 * (x - 1.0) ** 2


def _fmt_number(value: float) -> str:
    return str(int(round(value))) if abs(value - round(value)) < 0.05 else f"{value:.1f}"


class BarChart(QWidget):
    """Animated bar chart: bars bounce up one after another, values pop in, and a bar lifts
    with a detail bubble when the mouse is over it. Everything is painted by hand."""

    STAGGER = 90     # ms between bars
    DURATION = 800   # ms for one bar to grow

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFixedHeight(340)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMouseTracking(True)
        self._title = ""
        self._subtitle = ""
        self._legend = ""
        self._fixed_max = None
        self._items: list[dict] = []
        self._start: list[float] = []
        self._time = 1e9  # finished
        self._hover = -1
        self._hover_t = 1.0
        self._anim = QVariantAnimation(self)
        self._anim.valueChanged.connect(self._on_tick)
        self._anim.finished.connect(self._on_done)
        self._hover_anim = QVariantAnimation(self)
        self._hover_anim.setDuration(160)
        self._hover_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._hover_anim.setStartValue(0.0)
        self._hover_anim.setEndValue(1.0)
        self._hover_anim.valueChanged.connect(self._on_hover_tick)

    # ------------------------------------------------------------------ data
    def set_data(self, title: str, subtitle: str, items: list[dict],
                 fixed_max: float | None = None, legend: str = "") -> None:
        """New data: bars glide from where they are now to their new heights."""
        self._start = [self._value(i) for i in range(len(self._items))]
        self._title, self._subtitle, self._legend = title, subtitle, legend
        self._fixed_max = fixed_max
        self._items = list(items)
        self._hover = -1
        self._play(0)

    def replay(self, delay_ms: int = 0) -> None:
        """Grow every bar from zero again (used when the dashboard is shown)."""
        self._start = [0.0] * len(self._items)
        self._play(delay_ms)

    def _play(self, delay_ms: int) -> None:
        count = len(self._items)
        self._anim.stop()
        if count == 0:
            self._time = 1e9
            self.update()
            return
        total = (count - 1) * self.STAGGER + self.DURATION
        self._time = -float(delay_ms)
        self._anim.setDuration(total + int(delay_ms))
        self._anim.setStartValue(-float(delay_ms))
        self._anim.setEndValue(float(total))
        self._anim.start()

    def _on_tick(self, value) -> None:
        self._time = float(value)
        self.update()

    def _on_done(self) -> None:
        self._time = 1e9
        self.update()

    def _on_hover_tick(self, value) -> None:
        self._hover_t = float(value)
        self.update()

    def _ease(self, index: int) -> float:
        if self._time >= 1e8:
            return 1.0
        x = (self._time - index * self.STAGGER) / self.DURATION
        return _out_back(max(0.0, min(1.0, x)))

    def _value(self, index: int) -> float:
        if index >= len(self._items):
            return 0.0
        target = float(self._items[index]["value"])
        start = self._start[index] if index < len(self._start) else 0.0
        return max(0.0, start + (target - start) * self._ease(index))

    # --------------------------------------------------------------- layout
    def _plot(self) -> QRectF:
        left, right, top, bottom = 54, 24, 82, 50
        return QRectF(left, top, max(10, self.width() - left - right),
                      max(10, self.height() - top - bottom))

    def _scale(self) -> tuple[float, float]:
        """(step, max) for the y axis."""
        if self._fixed_max:
            return self._fixed_max / 4.0, float(self._fixed_max)
        top = 0.0
        for item in self._items:
            top = max(top, float(item["value"]), float(item.get("ghost") or 0))
        top = max(top, 1.0)
        raw = top / 4.0
        magnitude = 10 ** math.floor(math.log10(raw))
        step = magnitude * 10
        for mult in (1, 2, 2.5, 5, 10):
            if mult * magnitude >= raw:
                step = mult * magnitude
                break
        return step, step * math.ceil(top / step)

    def _index_at(self, x: float, y: float) -> int:
        plot = self._plot()
        count = len(self._items)
        if count == 0 or x < plot.left() or x > plot.right() or y < plot.top() - 30 or y > self.height():
            return -1
        return min(count - 1, int((x - plot.left()) / (plot.width() / count)))

    # ---------------------------------------------------------------- mouse
    def mouseMoveEvent(self, event) -> None:
        index = self._index_at(event.position().x(), event.position().y())
        if index != self._hover:
            self._hover = index
            if index >= 0:
                self._hover_anim.stop()
                self._hover_anim.start()
            self.setCursor(Qt.CursorShape.PointingHandCursor if index >= 0
                           else Qt.CursorShape.ArrowCursor)
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover = -1
        self.update()
        super().leaveEvent(event)

    # ---------------------------------------------------------------- paint
    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        card = QPainterPath()
        card.addRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 12, 12)
        painter.fillPath(card, QColor("#1e293b"))
        painter.setPen(QPen(QColor("#334155"), 1))
        painter.drawPath(card)

        title_font = QFont(self.font())
        title_font.setPointSizeF(12.5)
        title_font.setBold(True)
        painter.setFont(title_font)
        painter.setPen(QColor("#f8fafc"))
        painter.drawText(QPointF(22, 36), self._title)
        small = QFont(self.font())
        small.setPointSizeF(9)
        painter.setFont(small)
        painter.setPen(QColor("#94a3b8"))
        painter.drawText(QPointF(22, 58), self._subtitle)

        if not self._items:
            painter.drawText(QRectF(0, 0, w, h), Qt.AlignmentFlag.AlignCenter, "No data to show yet")
            return

        if self._legend:  # small swatch + word in the top-right corner
            text_w = QFontMetrics(small).horizontalAdvance(self._legend)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(255, 255, 255, 40))
            painter.drawRoundedRect(QRectF(w - 22 - text_w - 22, 26, 14, 10), 3, 3)
            painter.setPen(QColor("#94a3b8"))
            painter.drawText(QPointF(w - 22 - text_w, 36), self._legend)

        plot = self._plot()
        step, y_max = self._scale()

        # grid lines and y-axis numbers
        ticks = int(round(y_max / step))
        for k in range(ticks + 1):
            y = plot.bottom() - plot.height() * k / ticks
            painter.setPen(QPen(QColor(51, 65, 85, 200 if k else 255), 1))
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            painter.setPen(QColor("#64748b"))
            painter.drawText(QRectF(0, y - 9, plot.left() - 10, 18),
                             Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                             _fmt_number(step * k))

        count = len(self._items)
        slot = plot.width() / count
        bar_w = min(slot * 0.58, 72.0)
        value_font = QFont(self.font())
        value_font.setPointSizeF(9.5)
        value_font.setBold(True)
        label_metrics = QFontMetrics(small)
        hover_pill = None

        for i, item in enumerate(self._items):
            cx = plot.left() + slot * (i + 0.5)
            is_hover = i == self._hover
            color = QColor(item["color"])

            ghost = item.get("ghost")  # capacity outline behind the bar
            if ghost:
                gh = min(ghost / y_max, 1.0) * plot.height()
                painter.setPen(QPen(QColor(148, 163, 184, 90), 1, Qt.PenStyle.DashLine))
                painter.setBrush(QColor(255, 255, 255, 12))
                painter.drawRoundedRect(QRectF(cx - bar_w / 2, plot.bottom() - gh, bar_w, gh), 8, 8)

            ease = self._ease(i)
            bar_h = self._value(i) / y_max * plot.height()
            lift = 7.0 * self._hover_t if is_hover else 0.0
            if bar_h >= 1.0:
                rect = QRectF(cx - bar_w / 2, plot.bottom() - bar_h - lift, bar_w, bar_h + lift)
                gradient = QLinearGradient(rect.topLeft(), rect.bottomLeft())
                gradient.setColorAt(0.0, blend(color, QColor("#ffffff"), 0.45 if is_hover else 0.22))
                gradient.setColorAt(1.0, color)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(gradient)
                painter.drawRoundedRect(rect, min(9.0, bar_w / 2), min(9.0, bar_w / 2))

                alpha = max(0.0, min(1.0, (ease - 0.35) / 0.65))  # value pops in near the end
                if alpha > 0:
                    text_color = QColor("#f8fafc")
                    text_color.setAlphaF(alpha)
                    painter.setFont(value_font)
                    painter.setPen(text_color)
                    painter.drawText(QRectF(cx - 40, rect.top() - 24, 80, 20),
                                     Qt.AlignmentFlag.AlignCenter,
                                     _fmt_number(float(item["value"])))
                if is_hover:
                    hover_pill = (cx, rect.top(), item["detail"], color)

            painter.setFont(small)
            painter.setPen(QColor("#f8fafc") if is_hover else QColor("#94a3b8"))
            label = label_metrics.elidedText(str(item["label"]), Qt.TextElideMode.ElideRight,
                                             int(slot - 6))
            painter.drawText(QRectF(cx - slot / 2, plot.bottom() + 8, slot, 20),
                             Qt.AlignmentFlag.AlignCenter, label)

        if hover_pill:  # detail bubble above the hovered bar
            cx, top, detail, color = hover_pill
            painter.setFont(small)
            pill_w = QFontMetrics(small).horizontalAdvance(detail) + 26
            pill_x = max(10.0, min(cx - pill_w / 2, w - pill_w - 10))
            pill_y = max(8.0, top - 52)
            painter.setPen(QPen(color, 1.4))
            painter.setBrush(QColor("#0f172a"))
            painter.drawRoundedRect(QRectF(pill_x, pill_y, pill_w, 28), 9, 9)
            painter.setPen(QColor("#f8fafc"))
            painter.drawText(QRectF(pill_x, pill_y, pill_w, 28), Qt.AlignmentFlag.AlignCenter, detail)


class KpiCard(QFrame):
    """One statistic card, painted by hand so it can animate smoothly.

    - the number counts up whenever it changes,
    - the card glides to a lighter colour with an accent border when the mouse is over it.
    """

    def __init__(self, accent: str = "#2563eb", parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("KpiCard")
        self.setMinimumHeight(124)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        self._accent = QColor(accent)
        self._hover = 0.0
        # Only the labels are styled by stylesheet (scoped by object name); the card is painted below.
        self.setStyleSheet(
            """
            QLabel { background: transparent; border: none; padding: 0; }
            QLabel#KpiTitle { color: #94a3b8; font-size: 8.5pt; font-weight: 700; }
            QLabel#KpiValue { color: #f8fafc; font-size: 24pt; font-weight: 800; }
            QLabel#KpiSub   { color: #64748b; font-size: 8.5pt; }
            """
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 14, 18, 14)
        layout.setSpacing(4)
        self._title = QLabel("METRIC")
        self._title.setObjectName("KpiTitle")
        self._value = QLabel("0")
        self._value.setObjectName("KpiValue")
        self._value.setMinimumHeight(44)
        self._sub = QLabel("")
        self._sub.setObjectName("KpiSub")
        self._sub.setWordWrap(True)
        layout.addWidget(self._title)
        layout.addWidget(self._value)
        layout.addWidget(self._sub)
        layout.addStretch(1)

        self._target = 0.0
        self._shown = 0.0
        self._decimals = 0
        self._suffix = ""
        self._has_number = False
        self._count = QVariantAnimation(self)
        self._count.setDuration(900)
        self._count.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._count.valueChanged.connect(self._on_tick)
        self._count.finished.connect(self._on_done)

        self._glide = QVariantAnimation(self)
        self._glide.setDuration(180)
        self._glide.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._glide.valueChanged.connect(self._on_hover_tick)

    # ------------------------------------------------------------ painting
    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        t = self._hover
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        path = QPainterPath()
        path.addRoundedRect(rect, 12, 12)

        painter.fillPath(path, blend(QColor("#1e293b"), QColor("#26354d"), t))

        painter.save()
        painter.setClipPath(path)
        glow = QColor(self._accent)
        glow.setAlpha(int(26 + 34 * t))  # soft decorative circle in the top-right corner
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(glow)
        radius = 52 + 8 * t
        painter.drawEllipse(QPointF(rect.right() - 14, rect.top() + 10), radius, radius)
        painter.fillRect(QRectF(rect.left(), rect.top(), 4 + 2 * t, rect.height()), self._accent)
        painter.restore()

        painter.setPen(QPen(blend(QColor("#334155"), self._accent, t), 1.2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)

    def _on_hover_tick(self, value) -> None:
        self._hover = float(value)
        self.update()

    def _glide_to(self, end: float) -> None:
        self._glide.stop()
        self._glide.setStartValue(self._hover)
        self._glide.setEndValue(end)
        self._glide.start()

    def enterEvent(self, event) -> None:
        self._glide_to(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._glide_to(0.0)
        super().leaveEvent(event)

    # ------------------------------------------------------------- content
    def _render(self, number: float) -> None:
        self._value.setText(f"{number:.{self._decimals}f}{self._suffix}")

    def _on_tick(self, value) -> None:
        self._shown = float(value)
        self._render(self._shown)

    def _on_done(self) -> None:
        self._shown = self._target
        self._render(self._target)

    def set_content(self, title: str, value: str, subtitle: str) -> None:
        self._title.setText(title.upper())
        self._sub.setText(subtitle)
        self._count.stop()
        match = _NUMBER_RE.match(value.strip())
        if not match:  # e.g. "-" : show as plain text
            self._has_number = False
            self._value.setText(value)
            return
        digits = match.group(1)
        self._has_number = True
        self._target = float(digits)
        self._suffix = match.group(2)
        self._decimals = len(digits.split(".")[1]) if "." in digits else 0
        if self._target == self._shown:
            self._render(self._target)
            return
        self._count.setStartValue(self._shown)
        self._count.setEndValue(self._target)
        self._count.start()

    def replay(self) -> None:
        """Count up from zero again (used when the dashboard is shown)."""
        if not self._has_number:
            return
        self._count.stop()
        self._shown = 0.0
        self._count.setStartValue(0.0)
        self._count.setEndValue(self._target)
        self._count.start()


class DashboardTab(BackdropMixin, QWidget):
    """Role-adaptive overview dashboard with live KPI cards, summary tables, and quick actions."""

    status = pyqtSignal(str)
    changed = pyqtSignal()
    navigate_to = pyqtSignal(str)  # emits tab label keyword to jump directly
    title = "Dashboard"

    ROW_HEIGHT = 52
    HEADER_HEIGHT = 46
    ROWS_START_DELAY = 640  # ms: rows start sliding after the table card has faded in

    def __init__(self, services, session: UserSession, parent=None) -> None:
        super().__init__(parent)
        self._init_backdrop(seed=2, fps=20)
        self._services = services
        self._session = session
        self._cards: list[KpiCard] = []
        self._cols = 0
        self._bar_col = None
        self._groups: list[QSequentialAnimationGroup] = []
        self._animated: list[QWidget] = []
        self._last_entrance = 0.0
        self._build_ui()

    def _build_ui(self) -> None:
        # The whole dashboard scrolls, so the big table never gets squeezed.
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        content.setObjectName("DashboardContent")
        scroll.setWidget(content)
        make_scroll_transparent(scroll, content)  # lets the moving background show through
        outer.addWidget(scroll)
        root = QVBoxLayout(content)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(16)

        # Welcome banner (scoped by object name so the labels inside stay clean)
        welcome = QFrame()
        welcome.setObjectName("WelcomeBanner")
        welcome.setStyleSheet(
            "QFrame#WelcomeBanner { background: qlineargradient(x1:0, y1:0, x2:1, y2:0,"
            " stop:0 #1e3a8a, stop:1 #1e293b); border: 1px solid #334155; border-radius: 12px; }"
            "QFrame#WelcomeBanner QLabel { background: transparent; border: none; padding: 0; }"
        )
        w_layout = QHBoxLayout(welcome)
        w_layout.setContentsMargins(22, 18, 22, 18)
        left_col = QVBoxLayout()
        left_col.setSpacing(4)
        hour = datetime.now().hour
        part = "Good morning" if hour < 12 else "Good afternoon" if hour < 17 else "Good evening"
        greeting = QLabel(f"{part}, {self._session.display_name}")
        greeting.setStyleSheet("color: #ffffff; font-size: 15pt; font-weight: 700;")
        role_note = {
            "Admin": "Administrator Overview \u2014 Full academic registry, enrollment metrics & department analytics.",
            "Teacher": "Faculty Workspace \u2014 Your assigned courses, student rosters & assessment grading status.",
            "Student": "Student Academic Portal \u2014 Your active courses, current grades & cumulative GPA.",
        }[self._session.role]
        sub = QLabel(role_note)
        sub.setWordWrap(True)
        sub.setStyleSheet("color: #bfdbfe; font-size: 9.5pt;")
        left_col.addWidget(greeting)
        left_col.addWidget(sub)

        right_col = QVBoxLayout()
        right_col.setSpacing(8)
        role_pill = QLabel(f"ROLE: {self._session.role.upper()}")
        role_pill.setStyleSheet(
            "background-color: #2563eb; color: #ffffff; font-weight: 700;"
            " padding: 6px 14px; border-radius: 14px;"
        )
        live_row = QHBoxLayout()
        live_row.setSpacing(4)
        live_row.addStretch(1)
        self._live_dot = PulseDot("#22c55e")
        live_text = QLabel("Live data")
        live_text.setStyleSheet("color: #86efac; font-size: 8.5pt; font-weight: 600;")
        live_row.addWidget(self._live_dot)
        live_row.addWidget(live_text)
        right_col.addWidget(role_pill, 0, Qt.AlignmentFlag.AlignRight)
        right_col.addLayout(live_row)

        w_layout.addLayout(left_col, 1)
        w_layout.addLayout(right_col)
        root.addWidget(welcome)

        # 4 KPI cards - the grid re-flows (4 / 2 / 1 columns) as the window is resized
        self._kpi_grid = QGridLayout()
        self._kpi_grid.setSpacing(14)
        for accent in ("#3b82f6", "#10b981", "#8b5cf6", "#f59e0b"):
            card = KpiCard(accent)
            card.set_content("Metric", "0", "Loading...")
            self._cards.append(card)
        self._reflow_cards(4)
        root.addLayout(self._kpi_grid)

        # Quick action bar
        actions_box = QGroupBox("Quick Navigation")
        act_layout = QHBoxLayout(actions_box)
        act_layout.setSpacing(10)
        if self._session.is_admin:
            shortcuts = [
                ("+ Register Student", "Students"),
                ("+ Register Teacher", "Teachers"),
                ("Manage Courses", "Courses"),
                ("Enrollments", "Enrollments"),
                ("Academic Reports", "Reports"),
            ]
        elif self._session.is_teacher:
            shortcuts = [
                ("Record / Edit Results", "Results"),
                ("View Courses", "Courses"),
                ("Class Enrollments", "Enrollments"),
                ("Course Reports", "Reports"),
            ]
        else:
            shortcuts = [
                ("My Courses & Enrollments", "Enrollments"),
                ("My Assessment Scores", "Results"),
                ("Official Transcript & GPA", "Reports"),
            ]
        for label, target in shortcuts:
            btn = HoverButton(label)
            btn.clicked.connect(lambda checked, t=target: self.navigate_to.emit(t))
            act_layout.addWidget(btn)
        act_layout.addStretch(1)
        root.addWidget(actions_box)

        # Animated bar chart
        self._chart = BarChart()
        root.addWidget(self._chart)

        # Main dashboard table
        table_title = {
            "Admin": "Live Course Capacity & Performance Overview",
            "Teacher": "My Assigned Courses & Enrollment Status",
            "Student": "My Academic Transcript & Course Progress",
        }[self._session.role]
        table_box = QGroupBox(table_title)
        t_layout = QVBoxLayout(table_box)
        self._table_title = table_title
        table_export = ExportBar(self._export_data)
        table_export.exported.connect(self.status.emit)
        t_layout.addWidget(table_export, 0, Qt.AlignmentFlag.AlignRight)
        self._table = QTableWidget(0, 6)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setAlternatingRowColors(True)
        self._table.setShowGrid(False)
        self._table.verticalHeader().setVisible(False)
        self._table.verticalHeader().setDefaultSectionSize(self.ROW_HEIGHT)
        self._table.horizontalHeader().setFixedHeight(self.HEADER_HEIGHT)
        self._table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._table.setStyleSheet(
            "QTableWidget { font-size: 11.5pt; }"
            "QTableWidget::item { padding: 6px 14px; }"
            "QHeaderView::section { font-size: 10.5pt; padding: 12px 14px; }"
        )
        self._row_delegate = RowSlideDelegate(self._table)
        self._table.setItemDelegate(self._row_delegate)
        self._row_anim = QVariantAnimation(self)
        self._row_anim.valueChanged.connect(self._on_row_tick)
        self._row_anim.finished.connect(self._on_rows_done)
        self._table.horizontalHeader().setStretchLastSection(True)
        t_layout.addWidget(self._table)
        root.addWidget(table_box, 1)  # only the table grows when the window is maximized

        # Order of the staggered entrance animation
        self._animated = [welcome, *self._cards, actions_box, self._chart, table_box]

    # ------------------------------------------------------------ responsive
    def _reflow_cards(self, width: int) -> None:
        cols = 4 if width >= 900 else 2 if width >= 520 else 1
        if cols == self._cols:
            return
        self._cols = cols
        for card in self._cards:
            self._kpi_grid.removeWidget(card)
        for index, card in enumerate(self._cards):
            self._kpi_grid.addWidget(card, index // cols, index % cols)
        for column in range(4):
            self._kpi_grid.setColumnStretch(column, 1 if column < cols else 0)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._reflow_cards(self.width())

    # -------------------------------------------------------------- animation
    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._live_dot.start()
        self._backdrop_start()
        now = time.monotonic()
        if now - self._last_entrance > 1.0:  # ignore repeated show events
            self._last_entrance = now
            self._play_entrance()

    def hideEvent(self, event) -> None:
        self._live_dot.stop()  # no needless repainting while another tab is open
        self._backdrop_stop()
        super().hideEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        self._paint_backdrop(painter)

    def _play_entrance(self) -> None:
        for group in self._groups:
            group.stop()
            group.deleteLater()
        self._groups = []
        for index, widget in enumerate(self._animated):
            widget.setGraphicsEffect(None)
            effect = QGraphicsOpacityEffect(widget)
            effect.setOpacity(0.0)
            widget.setGraphicsEffect(effect)
            fade = QPropertyAnimation(effect, b"opacity")
            fade.setDuration(420)
            fade.setStartValue(0.0)
            fade.setEndValue(1.0)
            fade.setEasingCurve(QEasingCurve.Type.OutCubic)
            group = QSequentialAnimationGroup(self)
            group.addPause(index * 80)
            group.addAnimation(fade)
            # remove the effect at the end so the widget is drawn normally again
            group.finished.connect(lambda w=widget: w.setGraphicsEffect(None))
            self._groups.append(group)
            group.start()
        for card in self._cards:
            card.replay()
        self._chart.replay(delay_ms=520)
        self._play_rows()

    def _play_rows(self) -> None:
        count = self._table.rowCount()
        stagger = RowSlideDelegate.STAGGER
        self._row_delegate.active = count > 0
        self._row_delegate.time = -float(self.ROWS_START_DELAY)
        total = self.ROWS_START_DELAY + max(count - 1, 0) * stagger + RowSlideDelegate.DURATION
        self._row_anim.stop()
        self._row_anim.setDuration(total)
        self._row_anim.setStartValue(-float(self.ROWS_START_DELAY))
        self._row_anim.setEndValue(float(total - self.ROWS_START_DELAY))
        if count:
            self._row_anim.start()
        if self._bar_col is not None:
            for row in range(count):
                cell = self._table.cellWidget(row, self._bar_col)
                if isinstance(cell, CapacityCell):
                    cell.play(self.ROWS_START_DELAY + row * stagger)

    def _on_row_tick(self, value) -> None:
        self._row_delegate.time = float(value)
        self._table.viewport().update()

    def _on_rows_done(self) -> None:
        self._row_delegate.active = False
        self._table.viewport().update()

    def _export_data(self) -> dict:
        headers, rows = table_data(self._table)
        return {"title": self._table_title, "subtitle": f"Exported by {self._session.username}",
                "headers": headers, "rows": rows}

    def _fit_table_height(self) -> None:
        """Show every row (the page scrolls instead of the table)."""
        rows = self._table.rowCount()
        height = self.HEADER_HEIGHT + rows * self.ROW_HEIGHT + 8
        self._table.setFixedHeight(max(height, 280))

    def _set_kpi(self, idx: int, title: str, value: str, subtitle: str) -> None:
        self._cards[idx].set_content(title, value, subtitle)

    def refresh(self) -> None:
        s = self._services
        self._bar_col = None
        if self._session.is_admin:
            total_students = _count_items(s.students)
            total_teachers = _count_items(s.teachers)
            total_courses = _count_items(s.courses)
            all_enrs = _all_items(s.enrollments)
            active_enr = sum(1 for e in all_enrs if getattr(e, "status", None) == "Enrolled")
            dept_count = _count_items(getattr(s, "departments", None))
            assess_count = _count_items(getattr(s, "assessments", None))

            self._set_kpi(
                0,
                "Total Students",
                str(total_students),
                f"Across {dept_count} departments",
            )
            self._set_kpi(
                1,
                "Faculty Members",
                str(total_teachers),
                "Active teaching staff",
            )
            self._set_kpi(
                2,
                "Active Courses",
                str(total_courses),
                "Theory, Practical & Capstone",
            )
            self._set_kpi(
                3,
                "Active Enrollments",
                str(active_enr),
                f"{assess_count} graded assessments",
            )

            self._bar_col = 3
            rows = s.reports.course_summary() if hasattr(s.reports, "course_summary") else []
            headers = ["Code", "Course Title", "Teacher", "Enrolled", "Seats Left", "Avg Mark"]
            self._table.setColumnCount(len(headers))
            self._table.setHorizontalHeaderLabels(headers)
            self._table.setRowCount(0)
            for r in rows:
                idx = self._table.rowCount()
                self._table.insertRow(idx)
                vals = [
                    str(r.get("code", "")),
                    str(r.get("title", "")),
                    str(r.get("teacher", "")),
                    f"{r.get('enrolled', 0)}/{r.get('capacity', 0)}",
                    str(r.get("seats_left", "")),
                    str(r.get("average_mark") if r.get("average_mark") is not None else "-"),
                ]
                for c, v in enumerate(vals):
                    self._table.setItem(idx, c, QTableWidgetItem(v))
                self._table.setCellWidget(
                    idx, 3, CapacityCell(r.get("enrolled"), r.get("capacity"))
                )

            self._chart.set_data(
                "Enrollment by Course",
                "Enrolled students vs. course capacity",
                [
                    _capacity_item(r.get("code", ""), r.get("title", ""),
                                   r.get("enrolled"), r.get("capacity"))
                    for r in rows[:12]
                ],
                legend="Capacity",
            )

        elif self._session.is_teacher:
            tid = self._session.teacher_id
            my_courses = [
                c for c in _all_items(s.courses) if getattr(c, "teacher_id", None) == tid
            ]
            my_course_ids = {getattr(c, "id", None) for c in my_courses}
            my_enrs = [
                e
                for e in _all_items(s.enrollments)
                if getattr(e, "course_id", None) in my_course_ids
                and getattr(e, "status", None) == "Enrolled"
            ]
            my_enr_ids = {getattr(e, "id", None) for e in my_enrs}
            my_scores = [
                a
                for a in _all_items(getattr(s, "assessments", None))
                if getattr(a, "enrollment_id", None) in my_enr_ids
            ]

            self._set_kpi(
                0, "Assigned Courses", str(len(my_courses)), "Current semester load"
            )
            self._set_kpi(
                1, "Enrolled Students", str(len(my_enrs)), "Across your classes"
            )
            self._set_kpi(
                2, "Scores Recorded", str(len(my_scores)), "Assessment entries submitted"
            )
            avg = (
                round(sum(getattr(a, "score", 0) for a in my_scores) / len(my_scores), 1)
                if my_scores
                else 0
            )
            self._set_kpi(
                3,
                "Class Score Avg",
                f"{avg}%" if my_scores else "-",
                "Mean assessment score",
            )

            self._bar_col = 4
            headers = ["Code", "Course Title", "Type", "Credits", "Enrolled", "Capacity"]
            self._table.setColumnCount(len(headers))
            self._table.setHorizontalHeaderLabels(headers)
            self._table.setRowCount(0)
            for c in my_courses:
                idx = self._table.rowCount()
                self._table.insertRow(idx)
                cid = getattr(c, "id", None)
                count = sum(1 for e in my_enrs if getattr(e, "course_id", None) == cid)
                vals = [
                    str(getattr(c, "code", "")),
                    str(getattr(c, "title", "")),
                    str(getattr(c, "type_label", "")),
                    str(getattr(c, "credit_hours", "")),
                    str(count),
                    str(getattr(c, "capacity", "")),
                ]
                for col, v in enumerate(vals):
                    self._table.setItem(idx, col, QTableWidgetItem(v))
                self._table.setCellWidget(
                    idx, 4, CapacityCell(count, getattr(c, "capacity", 0))
                )

            chart_items = []
            for c in my_courses:
                cid = getattr(c, "id", None)
                taken = sum(1 for e in my_enrs if getattr(e, "course_id", None) == cid)
                chart_items.append(
                    _capacity_item(getattr(c, "code", ""), getattr(c, "title", ""),
                                   taken, getattr(c, "capacity", 0))
                )
            self._chart.set_data(
                "Enrollment by Course",
                "Your classes: enrolled students vs. capacity",
                chart_items[:12],
                legend="Capacity",
            )

        else:  # Student
            sid = self._session.student_id
            my_enrs = [
                e for e in _all_items(s.enrollments) if getattr(e, "student_id", None) == sid
            ]
            active_enrs = [e for e in my_enrs if getattr(e, "status", None) == "Enrolled"]
            completed = [e for e in my_enrs if getattr(e, "status", None) == "Completed"]
            gpa = s.reports.gpa(sid) if (sid and hasattr(s.reports, "gpa")) else None
            credits = sum(
                getattr(course, "credit_hours", 0)
                for e in my_enrs
                if getattr(e, "status", None) != "Dropped"
                and (course := _get_item(s.courses, getattr(e, "course_id", None))) is not None
            )
            self._set_kpi(
                0,
                "Cumulative GPA",
                f"{gpa:.2f}" if gpa is not None else "-",
                "4.00 grading scale",
            )
            self._set_kpi(
                1, "Active Courses", str(len(active_enrs)), "Currently enrolled"
            )
            self._set_kpi(
                2, "Total Credits", str(credits), "Active & completed credits"
            )
            self._set_kpi(
                3, "Completed Courses", str(len(completed)), "Finished modules"
            )

            transcript = (
                s.reports.transcript(sid)
                if (sid and hasattr(s.reports, "transcript"))
                else []
            )
            headers = [
                "Course Code",
                "Course Title",
                "Credits",
                "Status",
                "Final Mark",
                "Letter Grade",
            ]
            self._table.setColumnCount(len(headers))
            self._table.setHorizontalHeaderLabels(headers)
            self._table.setRowCount(0)
            for r in transcript:
                idx = self._table.rowCount()
                self._table.insertRow(idx)
                vals = [
                    str(r.get("course_code", "")),
                    str(r.get("course_title", "")),
                    str(r.get("credit_hours", "")),
                    str(r.get("status", "")),
                    str(r.get("final_mark") if r.get("final_mark") is not None else "-"),
                    str(r.get("letter_grade") if r.get("letter_grade") is not None else "-"),
                ]
                for col, v in enumerate(vals):
                    self._table.setItem(idx, col, QTableWidgetItem(v))

            marks = []
            for r in transcript:
                try:
                    mark = float(r.get("final_mark"))
                except (TypeError, ValueError):
                    continue  # no mark yet
                color = "#10b981" if mark >= 70 else "#f59e0b" if mark >= 50 else "#ef4444"
                marks.append({
                    "label": str(r.get("course_code", "")),
                    "value": mark,
                    "ghost": None,
                    "color": color,
                    "detail": f"{r.get('course_title', '')}: {mark:g} ({r.get('letter_grade') or '-'})",
                })
            self._chart.set_data(
                "My Final Marks", "Final mark per course (out of 100)", marks[:12], fixed_max=100
            )

        self._table.resizeColumnsToContents()
        if self._bar_col is not None:  # keep room for the progress bars
            self._table.setColumnWidth(
                self._bar_col, max(self._table.columnWidth(self._bar_col), 200)
            )
        self._table.horizontalHeader().setStretchLastSection(True)
        self._fit_table_height()