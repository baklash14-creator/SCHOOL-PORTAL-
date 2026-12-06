"""'Export PDF' and 'Export Excel' buttons. One click: the file is saved in
Documents/School Portal Exports and opened straight away."""
from __future__ import annotations

from PyQt6.QtCore import QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QHBoxLayout, QMessageBox, QPushButton, QTableWidget, QWidget

from app.export_files import export_file


def table_data(table: QTableWidget) -> tuple[list, list]:
    """Headers and visible rows of a table, as plain text."""
    columns = [c for c in range(table.columnCount()) if not table.isColumnHidden(c)]
    headers = []
    for c in columns:
        item = table.horizontalHeaderItem(c)
        headers.append(item.text() if item else "")
    rows = []
    for r in range(table.rowCount()):
        if table.isRowHidden(r):
            continue
        row = []
        for c in columns:
            item = table.item(r, c)
            row.append(item.text() if item else "")
        rows.append(row)
    return headers, rows


class ExportBar(QWidget):
    """provider() must return a dict: title, subtitle, headers, rows."""

    exported = pyqtSignal(str)  # message for the status bar

    def __init__(self, provider, parent=None) -> None:
        super().__init__(parent)
        self._provider = provider
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        for label, kind, tip in (
            ("Export PDF", "pdf", "Save what is shown as a PDF and open it"),
            ("Export Excel", "xlsx", "Save what is shown as an Excel file and open it"),
        ):
            button = QPushButton(label)
            button.setObjectName("SecondaryButton")
            button.setToolTip(tip)
            button.clicked.connect(lambda _checked=False, k=kind: self._export(k))
            layout.addWidget(button)

    def _export(self, kind: str) -> None:
        data = self._provider()
        if not data.get("rows"):
            QMessageBox.information(self, "Export", "There is nothing to export yet.")
            return
        try:
            path = export_file(kind, data["title"], data.get("subtitle", ""), data["headers"], data["rows"])
        except OSError as exc:
            QMessageBox.warning(self, "Export failed", str(exc))
            return
        self.exported.emit(f"Exported {len(data['rows'])} rows to {path}")
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))