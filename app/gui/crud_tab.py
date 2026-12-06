"""Reusable PyQt6 tab: search box + table + form + Add / Update / Delete / Clear buttons.

Concrete tabs (see tabs.py) only describe their fields and how to build a model object,
so all CRUD behaviour is written once (inheritance + polymorphism in the GUI layer).
"""
from __future__ import annotations

import csv
from dataclasses import dataclass

from app.gui.export_bar import ExportBar
from PyQt6.QtCore import QDate, Qt, pyqtSignal
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDateEdit,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.database import DatabaseError

DATE_FORMAT = "yyyy-MM-dd"


def _reg(manager):
    return getattr(manager, "registry", manager)


def _reg_all(manager) -> list:
    target = _reg(manager)
    if target is None:
        return []
    if hasattr(target, "all"):
        return list(target.all())
    if hasattr(target, "values"):
        return list(target.values())
    if isinstance(target, (list, tuple, set)):
        return list(target)
    return []


def _reg_get(manager, item_id):
    target = _reg(manager)
    if target is not None and hasattr(target, "get"):
        return target.get(item_id)
    return None


@dataclass(frozen=True)
class FieldSpec:
    key: str
    label: str
    kind: str = "text"        # text | multiline | date | int | float | choice | lookup
    options: tuple = ()       # (value, label) pairs for kind="choice"
    tooltip: str = ""
    minimum: int = 1
    maximum: int = 10


class CrudTab(QWidget):
    changed = pyqtSignal()    # data was added / updated / deleted
    status = pyqtSignal(str)  # message for the main window's status bar
    activity = pyqtSignal(str, str)  # (action, details) for the activity log

    title = ""
    columns: tuple = ()
    fields: tuple = ()

    def __init__(self, manager, parent=None, *, read_only: bool = False):
        super().__init__(parent)
        self._manager = manager
        self._read_only = read_only
        self._selected_id = None
        self._inputs: dict[str, QWidget] = {}
        self._visible_rows: list[list[str]] = []
        self._build_ui()

    # ------------------------------------------------------------------ hooks
    def row_values(self, item) -> list:
        raise NotImplementedError

    def build_item(self, values: dict, item_id=None):
        raise NotImplementedError

    def item_to_form(self, item) -> dict:
        return item.to_dict()

    def lookup_options(self, key: str) -> list:
        return []

    def before_save(self, item) -> None:
        """Cross-record validation; raise ValueError to stop the save."""

    def on_created(self, item) -> str:
        """Hook triggered only when a brand-new record is inserted."""
        return self.after_save(item)

    def after_save(self, item) -> str:
        return "Saved."

    # --------------------------------------------------------------------- UI
    def _build_ui(self) -> None:
        self._search = QLineEdit()
        self._search.setPlaceholderText("Search (Ctrl+F)")
        self._search.setClearButtonEnabled(True)
        self._search.setAccessibleName(f"Search {self.title}")
        self._search.textChanged.connect(self._fill_table)
        QShortcut(QKeySequence("Ctrl+F"), self, activated=self._search.setFocus)

        self._table = QTableWidget(0, len(self.columns) + 1)
        self._table.setHorizontalHeaderLabels(["ID", *self.columns])
        self._table.setAccessibleName(f"{self.title} table")
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.setAlternatingRowColors(True)
        self._table.verticalHeader().setVisible(False)
        self._table.horizontalHeader().setStretchLastSection(True)
        self._table.itemSelectionChanged.connect(self._on_select)

        self._count = QLabel()
        export_btn = QPushButton("Export CSV")
        export_btn.setObjectName("SecondaryButton")
        export_btn.setToolTip(
            "Save the rows currently shown to a CSV file (contains personal data - handle with care)"
        )
        export_btn.clicked.connect(self._export_csv)

        bottom = QHBoxLayout()
        bottom.addWidget(self._count, 1)
        bottom.addWidget(export_btn)
        export_bar = ExportBar(self._export_data)
        export_bar.exported.connect(self.status.emit)
        bottom.addWidget(export_bar)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.addWidget(self._search)
        left_layout.addWidget(self._table, 1)
        left_layout.addLayout(bottom)

        form_box = QGroupBox(f"{self.title} details")
        form = QFormLayout(form_box)
        for spec in self.fields:
            widget = self._make_input(spec)
            self._inputs[spec.key] = widget
            form.addRow(f"{spec.label}:", widget)

        self._add_btn = QPushButton("Add new")
        self._update_btn = QPushButton("Update selected")
        self._delete_btn = QPushButton("Delete selected")
        self._delete_btn.setObjectName("DangerButton")
        self._clear_btn = QPushButton("Clear form")
        self._clear_btn.setObjectName("SecondaryButton")
        self._add_btn.setToolTip("Save the form as a new record")
        self._update_btn.setToolTip("Save changes to the record selected in the table")
        self._delete_btn.setToolTip("Permanently delete the selected record")
        self._clear_btn.setToolTip("Empty the form and clear the selection")
        self._add_btn.clicked.connect(self._add)
        self._update_btn.clicked.connect(self._update)
        self._delete_btn.clicked.connect(self._delete)
        self._clear_btn.clicked.connect(self._clear_form)

        buttons = QHBoxLayout()
        for button in (self._add_btn, self._update_btn, self._delete_btn, self._clear_btn):
            buttons.addWidget(button)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.addWidget(form_box)
        right_layout.addLayout(buttons)
        right_layout.addStretch(1)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)

        layout = QVBoxLayout(self)
        layout.addWidget(splitter)
        self._update_buttons()

    def _make_input(self, spec: FieldSpec) -> QWidget:
        if spec.kind == "multiline":
            widget = QPlainTextEdit()
            widget.setFixedHeight(70)
        elif spec.kind == "date":
            widget = QDateEdit(QDate.currentDate())
            widget.setCalendarPopup(True)
            widget.setDisplayFormat(DATE_FORMAT)
        elif spec.kind == "int":
            widget = QSpinBox()
            widget.setRange(spec.minimum, spec.maximum)
        elif spec.kind == "float":
            widget = QDoubleSpinBox()
            widget.setDecimals(2)
            widget.setRange(spec.minimum, spec.maximum)
        elif spec.kind == "choice":
            widget = QComboBox()
            for value, label in spec.options:
                widget.addItem(label, value)
        elif spec.kind == "lookup":
            widget = QComboBox()
        else:
            widget = QLineEdit()
        widget.setToolTip(spec.tooltip or spec.label)
        widget.setAccessibleName(spec.label)
        return widget

    # ------------------------------------------------------- reading / writing
    def _read(self, spec: FieldSpec):
        widget = self._inputs[spec.key]
        if spec.kind == "multiline":
            return widget.toPlainText()
        if spec.kind == "date":
            return widget.date().toString(DATE_FORMAT)
        if spec.kind in ("int", "float"):
            return widget.value()
        if spec.kind in ("choice", "lookup"):
            return widget.currentData()
        return widget.text()

    def _write(self, spec: FieldSpec, value) -> None:
        widget = self._inputs[spec.key]
        if spec.kind == "multiline":
            widget.setPlainText("" if value is None else str(value))
        elif spec.kind == "date":
            date = QDate.fromString(str(value), DATE_FORMAT)
            if date.isValid():
                widget.setDate(date)
        elif spec.kind == "int":
            widget.setValue(int(value))
        elif spec.kind == "float":
            widget.setValue(float(value))
        elif spec.kind in ("choice", "lookup"):
            index = widget.findData(value)
            if index >= 0:
                widget.setCurrentIndex(index)
        else:
            widget.setText("" if value is None else str(value))

    def _collect(self) -> dict:
        return {spec.key: self._read(spec) for spec in self.fields}

    def _clear_form(self) -> None:
        self._selected_id = None
        self._table.clearSelection()
        for spec in self.fields:
            widget = self._inputs[spec.key]
            if spec.kind == "date":
                widget.setDate(QDate.currentDate())
            elif spec.kind in ("int", "float"):
                widget.setValue(spec.minimum)
            elif spec.kind in ("choice", "lookup"):
                if widget.count():
                    widget.setCurrentIndex(0)
            elif spec.kind == "multiline":
                widget.clear()
            else:
                widget.clear()
        self._update_buttons()

    def _update_buttons(self) -> None:
        if self._read_only:
            self._add_btn.setEnabled(False)
            self._update_btn.setEnabled(False)
            self._delete_btn.setEnabled(False)
            return
        has_selection = self._selected_id is not None
        self._update_btn.setEnabled(has_selection)
        self._delete_btn.setEnabled(has_selection)

    # ----------------------------------------------------------------- table
    def refresh(self) -> None:
        for spec in self.fields:
            if spec.kind == "lookup":
                self._reload_lookup(spec)
        self._fill_table()

    def _reload_lookup(self, spec: FieldSpec) -> None:
        combo = self._inputs[spec.key]
        current = combo.currentData()
        combo.blockSignals(True)
        combo.clear()
        for value, label in self.lookup_options(spec.key):
            combo.addItem(label, value)
        index = combo.findData(current)
        if index >= 0:
            combo.setCurrentIndex(index)
        combo.blockSignals(False)

    def visible_items(self) -> list:
        return _reg_all(self._manager)

    def _fill_table(self) -> None:
        needle = self._search.text().strip().lower()
        items = self.visible_items()
        self._visible_rows = []
        self._table.setRowCount(0)
        for item in items:
            cells = [str(cell) for cell in self.row_values(item)]
            if needle and needle not in " ".join([str(item.id), *cells]).lower():
                continue
            row = self._table.rowCount()
            self._table.insertRow(row)
            id_cell = QTableWidgetItem(str(item.id))
            id_cell.setData(Qt.ItemDataRole.UserRole, item.id)
            self._table.setItem(row, 0, id_cell)
            for column, text in enumerate(cells, start=1):
                self._table.setItem(row, column, QTableWidgetItem(text))
            self._visible_rows.append([str(item.id), *cells])
        self._table.resizeColumnsToContents()
        self._table.horizontalHeader().setStretchLastSection(True)
        self._count.setText(f"{len(self._visible_rows)} of {len(items)} shown")

    def _on_select(self) -> None:
        rows = self._table.selectionModel().selectedRows()
        if not rows:
            self._selected_id = None
        else:
            self._selected_id = self._table.item(rows[0].row(), 0).data(
                Qt.ItemDataRole.UserRole
            )
            record = _reg_get(self._manager, self._selected_id)
            if record is not None:
                data = self.item_to_form(record)
                for spec in self.fields:
                    if spec.key in data:
                        self._write(spec, data[spec.key])
        self._update_buttons()

    # ------------------------------------------------------------------ CRUD
    def _describe(self, item) -> str:
        try:
            text = item.describe() if hasattr(item, "describe") else str(item)
        except Exception:  # noqa: BLE001
            text = str(item)
        return f"{self.title}: {text}"

    def _export_data(self) -> dict:
        return {
            "title": self.title,
            "subtitle": f"{len(self._visible_rows)} records",
            "headers": ["ID", *self.columns],
            "rows": [[str(v) for v in row] for row in self._visible_rows],
        }

    def _warn(self, message: str) -> None:
        QMessageBox.warning(self, "Cannot save", message)

    def _add(self) -> None:
        try:
            item = self.build_item(self._collect())
            self.before_save(item)
            if hasattr(self._manager, "add"):
                self._manager.add(item)
            else:
                _reg(self._manager).add(item)
        except (ValueError, DatabaseError) as exc:
            self._warn(str(exc))
            return
        self._clear_form()
        self.refresh()
        self.activity.emit("Added", self._describe(item))
        self.changed.emit()
        self.status.emit(self.on_created(item))

    def _update(self) -> None:
        if self._selected_id is None:
            return
        old = _reg_get(self._manager, self._selected_id)
        try:
            item = self.build_item(self._collect(), self._selected_id)
            if hasattr(old, "created_at") and hasattr(item, "created_at"):
                item.created_at = old.created_at
            self.before_save(item)
            if hasattr(self._manager, "update"):
                self._manager.update(item)
            else:
                _reg(self._manager).update(item)
        except (ValueError, DatabaseError) as exc:
            self._warn(str(exc))
            return
        self._clear_form()
        self.refresh()
        self.activity.emit("Updated", self._describe(item))
        self.changed.emit()
        self.status.emit(self.after_save(item))

    def _delete(self) -> None:
        if self._selected_id is None:
            return
        answer = QMessageBox.question(
            self,
            "Confirm delete",
            "Delete the selected record? This cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        old = _reg_get(self._manager, self._selected_id)
        what = self._describe(old) if old is not None else f"{self.title}: record {self._selected_id}"
        try:
            if hasattr(self._manager, "delete"):
                self._manager.delete(self._selected_id)
            else:
                _reg(self._manager).delete(self._selected_id)
        except (ValueError, DatabaseError) as exc:
            QMessageBox.warning(self, "Cannot delete", str(exc))
            return
        self._clear_form()
        self.refresh()
        self.activity.emit("Deleted", what)
        self.changed.emit()
        self.status.emit("Record deleted.")

    def _export_csv(self) -> None:
        default = f"{self.title.lower().replace(' ', '_')}.csv"
        path, _ = QFileDialog.getSaveFileName(
            self, "Export CSV", default, "CSV files (*.csv)"
        )
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(["ID", *self.columns])
                writer.writerows(self._visible_rows)
        except OSError as exc:
            QMessageBox.warning(self, "Export failed", str(exc))
            return
        self.status.emit(f"Exported {len(self._visible_rows)} rows to {path}")