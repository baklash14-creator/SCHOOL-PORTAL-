"""Activity tab (Admin): who signed in (and who failed to), and what changed in the portal."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from PyQt6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QVariantAnimation, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.gui.dashboard_tab import KpiCard, RowSlideDelegate
from app.gui.export_bar import ExportBar, table_data
from app.gui.widgets import BackdropMixin, HoverButton, make_scroll_transparent, stagger_fade

LOGIN_HEADERS = ["Time", "Username", "Role", "Result", "Details", "Computer"]
ACTION_HEADERS = ["Time", "User", "Role", "Action", "Details"]
ROW_HEIGHT = 46


class QuickRowDelegate(RowSlideDelegate):
    """Same slide-in as the dashboard, but only the first rows are staggered (long logs stay fast)."""

    STAGGER = 45

    def _progress(self, row: int) -> float:
        return super()._progress(min(row, 14))


class SegmentedToggle(QWidget):
    """Two or more labels with a coloured pill that glides to the chosen one."""

    changed = pyqtSignal(int)

    def __init__(self, labels: list, parent=None) -> None:
        super().__init__(parent)
        self._labels = labels
        self._current = 0
        self._pos = 0.0
        self.setFixedSize(172 * len(labels) + 8, 46)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(420)
        self._anim.setEasingCurve(QEasingCurve.Type.OutBack)
        self._anim.valueChanged.connect(self._on_tick)

    def _on_tick(self, value) -> None:
        self._pos = float(value)
        self.update()

    def set_current(self, index: int) -> None:
        if index == self._current:
            return
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(float(index))
        self._anim.start()
        self._current = index
        self.changed.emit(index)

    def mousePressEvent(self, event) -> None:
        width = (self.width() - 8) / len(self._labels)
        index = int((event.position().x() - 4) // width)
        if 0 <= index < len(self._labels):
            self.set_current(index)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor("#334155"), 1.2))
        painter.setBrush(QColor("#1e293b"))
        painter.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), 23, 23)
        slot = (self.width() - 8) / len(self._labels)
        pill = QRectF(4 + slot * self._pos, 4, slot, self.height() - 8)
        fill = QLinearGradient(pill.topLeft(), pill.bottomRight())
        fill.setColorAt(0.0, QColor("#3b82f6"))
        fill.setColorAt(1.0, QColor("#8b5cf6"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(fill)
        painter.drawRoundedRect(pill, 19, 19)
        font = QFont(self.font())
        font.setPointSizeF(10.5)
        font.setBold(True)
        painter.setFont(font)
        for i, label in enumerate(self._labels):
            near = max(0.0, 1.0 - abs(self._pos - i))
            painter.setPen(QColor("#ffffff") if near > 0.5 else QColor("#94a3b8"))
            painter.drawText(QRectF(4 + slot * i, 4, slot, self.height() - 8), Qt.AlignmentFlag.AlignCenter, label)


def _when(value) -> datetime | None:
    if not isinstance(value, datetime):
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


class ActivityTab(BackdropMixin, QWidget):
    status = pyqtSignal(str)
    changed = pyqtSignal()
    title = "Activity"

    def __init__(self, activity_log, session, parent=None) -> None:
        super().__init__(parent)
        self._log = activity_log
        self._session = session
        self._mode = 0  # 0 = login history, 1 = activity log
        self._logins: list = []
        self._actions: list = []
        self._groups: list = []
        self._init_backdrop(seed=23, fps=20)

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
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(14)

        # summary cards
        self._kpi_row = QWidget()
        self._kpi_row.setObjectName("KpiRow")
        self._kpi_row.setStyleSheet("QWidget#KpiRow { background: transparent; }")
        grid = QGridLayout(self._kpi_row)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(14)
        self._cards = [KpiCard("#10b981"), KpiCard("#ef4444"), KpiCard("#3b82f6")]
        for index, card in enumerate(self._cards):
            card.set_content("Loading", "0", "")
            grid.addWidget(card, 0, index)
        root.addWidget(self._kpi_row)

        # controls
        self._controls = QWidget()
        self._controls.setObjectName("Controls")
        self._controls.setStyleSheet("QWidget#Controls { background: transparent; }")
        bar = QHBoxLayout(self._controls)
        bar.setContentsMargins(0, 0, 0, 0)
        bar.setSpacing(10)
        self._toggle = SegmentedToggle(["Login history", "Activity log"])
        self._toggle.changed.connect(self._on_mode)
        self._search = QLineEdit()
        self._search.setPlaceholderText("Search the list\u2026")
        self._search.setMinimumHeight(40)
        self._search.textChanged.connect(self._fill)
        refresh_btn = HoverButton("Refresh")
        refresh_btn.clicked.connect(self.refresh)
        self._export = ExportBar(self._export_data)
        self._export.exported.connect(self.status.emit)
        bar.addWidget(self._toggle)
        bar.addWidget(self._search, 1)
        bar.addWidget(refresh_btn)
        bar.addWidget(self._export)
        root.addWidget(self._controls)

        # table
        self._table = QTableWidget(0, len(LOGIN_HEADERS))
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setAlternatingRowColors(True)
        self._table.setShowGrid(False)
        self._table.verticalHeader().setVisible(False)
        self._table.verticalHeader().setDefaultSectionSize(ROW_HEIGHT)
        self._table.horizontalHeader().setFixedHeight(46)
        self._table.horizontalHeader().setStretchLastSection(True)
        self._table.setMinimumHeight(420)
        self._table.setStyleSheet(
            "QTableWidget { font-size: 11pt; }"
            "QTableWidget::item { padding: 6px 12px; }"
            "QHeaderView::section { font-size: 10.5pt; padding: 12px 12px; }"
        )
        self._delegate = QuickRowDelegate(self._table)
        self._table.setItemDelegate(self._delegate)
        self._row_anim = QVariantAnimation(self)
        self._row_anim.valueChanged.connect(self._on_row_tick)
        self._row_anim.finished.connect(self._on_rows_done)
        root.addWidget(self._table)
        self._note = QLabel("")
        self._note.setStyleSheet("color: #94a3b8;")
        root.addWidget(self._note)

    # --------------------------------------------------------------------- data
    def refresh(self) -> None:
        if self._log is None:
            return
        self._logins = self._log.logins(500)
        self._actions = self._log.actions(500)
        self._update_cards()
        self._fill(animate=self.isVisible())

    def _update_cards(self) -> None:
        since = datetime.now(timezone.utc) - timedelta(hours=24)

        def recent(rows, key):
            return [r for r in rows if (_when(r.get(key)) or since) >= since]

        recent_logins = recent(self._logins, "logged_at")
        ok = sum(1 for r in recent_logins if r.get("success"))
        failed = len(recent_logins) - ok
        actions = len(recent(self._actions, "created_at"))
        self._cards[0].set_content("Successful sign-ins", str(ok), "last 24 hours")
        self._cards[1].set_content("Failed attempts", str(failed), "last 24 hours")
        self._cards[2].set_content("Changes recorded", str(actions), "last 24 hours")

    def _on_mode(self, index: int) -> None:
        self._mode = index
        self._fill(animate=True)

    @staticmethod
    def _time_text(value) -> str:
        moment = _when(value)
        return moment.astimezone().strftime("%d %b %Y   %H:%M:%S") if moment else ""

    def _fill(self, *_args, animate: bool = False) -> None:
        text = self._search.text().strip().lower()
        if self._mode == 0:
            headers = LOGIN_HEADERS
            rows = [[self._time_text(r.get("logged_at")), r.get("username", ""), r.get("role", ""),
                     "Success" if r.get("success") else "Failed", r.get("detail", ""), r.get("machine", "")]
                    for r in self._logins]
            result_column = 3
        else:
            headers = ACTION_HEADERS
            rows = [[self._time_text(r.get("created_at")), r.get("username", ""), r.get("role", ""),
                     r.get("action", ""), r.get("detail", "")] for r in self._actions]
            result_column = -1
        if text:
            rows = [r for r in rows if text in " ".join(str(x) for x in r).lower()]

        self._table.setColumnCount(len(headers))
        self._table.setHorizontalHeaderLabels(headers)
        self._table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            for c, value in enumerate(row):
                item = QTableWidgetItem(str(value))
                if c == result_column:
                    good = value == "Success"
                    item.setForeground(QColor("#34d399" if good else "#f87171"))
                    font = item.font()
                    font.setBold(True)
                    item.setFont(font)
                item.setToolTip(str(value))
                self._table.setItem(r, c, item)
        self._table.resizeColumnsToContents()
        self._table.horizontalHeader().setStretchLastSection(True)
        total = len(self._logins if self._mode == 0 else self._actions)
        self._note.setText(f"Showing {len(rows)} of the latest {total} entries."
                           if total else "Nothing has been recorded yet.")
        if animate:
            self._play_rows(len(rows))

    def _export_data(self) -> dict:
        headers, rows = table_data(self._table)
        name = "Login history" if self._mode == 0 else "Activity log"
        return {"title": name, "subtitle": f"Exported by {self._session.username}", "headers": headers, "rows": rows}

    # ---------------------------------------------------------------- animation
    def _play_rows(self, count: int) -> None:
        self._delegate.active = count > 0
        total = (min(count, 15) - 1) * QuickRowDelegate.STAGGER + QuickRowDelegate.DURATION if count else 0
        self._row_anim.stop()
        if count:
            self._row_anim.setDuration(max(total, 1))
            self._row_anim.setStartValue(0.0)
            self._row_anim.setEndValue(float(total))
            self._row_anim.start()

    def _on_row_tick(self, value) -> None:
        self._delegate.time = float(value)
        self._table.viewport().update()

    def _on_rows_done(self) -> None:
        self._delegate.active = False
        self._table.viewport().update()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._backdrop_start()
        self.refresh()
        for group in self._groups:
            group.stop()
            group.deleteLater()
        self._groups = stagger_fade(self, [self._kpi_row, self._controls, self._table], step_ms=110, duration=450)
        for card in self._cards:
            card.replay()
        self._play_rows(self._table.rowCount())

    def hideEvent(self, event) -> None:
        self._backdrop_stop()
        super().hideEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        self._paint_backdrop(painter)