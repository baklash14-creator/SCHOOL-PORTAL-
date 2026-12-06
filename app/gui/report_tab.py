"""Reports and tools tab: shows database views/functions and calls a stored procedure."""
from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.database import DatabaseError
from app.gui.export_bar import ExportBar, table_data

SUMMARY_COLUMNS = (
    ("code", "Code"),
    ("title", "Title"),
    ("teacher", "Teacher"),
    ("enrolled", "Enrolled"),
    ("capacity", "Capacity"),
    ("seats_left", "Seats left"),
    ("average_mark", "Average mark"),
)
TRANSCRIPT_COLUMNS = (
    ("course_code", "Code"),
    ("course_title", "Title"),
    ("credit_hours", "Credits"),
    ("status", "Status"),
    ("final_mark", "Final mark"),
    ("letter_grade", "Grade"),
)


def _reg_all(container) -> list:
    reg = getattr(container, "registry", container)
    if reg is None:
        return []
    if hasattr(reg, "all"):
        return list(reg.all())
    if hasattr(reg, "values"):
        return list(reg.values())
    if isinstance(reg, (list, tuple, set)):
        return list(reg)
    return []


def make_table(columns) -> QTableWidget:
    table = QTableWidget(0, len(columns))
    table.setHorizontalHeaderLabels([header for _, header in columns])
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setAlternatingRowColors(True)
    table.verticalHeader().setVisible(False)
    table.horizontalHeader().setStretchLastSection(True)
    return table


def fill_table(table: QTableWidget, columns, rows) -> None:
    table.setRowCount(0)
    for row in rows:
        index = table.rowCount()
        table.insertRow(index)
        for column, (key, _) in enumerate(columns):
            value = row.get(key)
            table.setItem(
                index, column, QTableWidgetItem("-" if value is None else str(value))
            )
    table.resizeColumnsToContents()
    table.horizontalHeader().setStretchLastSection(True)


class ReportTab(QWidget):
    changed = pyqtSignal()  # the database changed through a stored procedure
    status = pyqtSignal(str)
    activity = pyqtSignal(str, str)  # (action, details) for the activity log
    title = "Reports"

    def __init__(self, services, parent=None, *, session=None):
        super().__init__(parent)
        self._services = services
        self._session = session
        self._build_ui()

    def _build_ui(self) -> None:
        # --- course summary (database view v_course_summary)
        self._summary = make_table(SUMMARY_COLUMNS)
        summary_box = QGroupBox("Course summary (database view v_course_summary)")
        summary_layout = QVBoxLayout(summary_box)
        summary_layout.addWidget(self._summary)
        summary_export = ExportBar(lambda: self._table_export("Course summary", self._summary))
        summary_export.exported.connect(self.status.emit)
        summary_layout.addWidget(summary_export, 0, Qt.AlignmentFlag.AlignRight)

        # --- transcript (database functions fn_get_transcript / fn_student_gpa)
        self._student = QComboBox()
        self._student.setAccessibleName("Student for transcript")
        show_btn = QPushButton("Show transcript")
        show_btn.clicked.connect(self._show_transcript)
        self._gpa = QLabel("GPA: -")
        top = QHBoxLayout()
        top.addWidget(self._student, 1)
        top.addWidget(show_btn)
        top.addWidget(self._gpa)
        self._transcript = make_table(TRANSCRIPT_COLUMNS)
        transcript_box = QGroupBox(
            "Student transcript (functions fn_get_transcript, fn_student_gpa)"
        )
        box_layout = QVBoxLayout(transcript_box)
        box_layout.addLayout(top)
        box_layout.addWidget(self._transcript)
        transcript_export = ExportBar(self._transcript_export)
        transcript_export.exported.connect(self.status.emit)
        box_layout.addWidget(transcript_export, 0, Qt.AlignmentFlag.AlignRight)

        # --- transfer (stored procedure sp_transfer_student, all-or-nothing)
        # Only created and added to layout if user is an Admin
        if not self._session or self._session.is_admin:
            self._t_student = QComboBox()
            self._t_from = QComboBox()
            self._t_to = QComboBox()
            for combo, name in (
                (self._t_student, "Student to transfer"),
                (self._t_from, "Transfer from course"),
                (self._t_to, "Transfer to course"),
            ):
                combo.setAccessibleName(name)
            transfer_btn = QPushButton("Transfer student")
            transfer_btn.setToolTip(
                "Drops the old course and enrols in the new one, or does neither if the new course is full"
            )
            transfer_btn.clicked.connect(self._transfer)
            row = QHBoxLayout()
            for label, combo in (
                ("Student:", self._t_student),
                ("From:", self._t_from),
                ("To:", self._t_to),
            ):
                row.addWidget(QLabel(label))
                row.addWidget(combo, 1)
            row.addWidget(transfer_btn)
            transfer_box = QGroupBox(
                "Transfer a student between courses (stored procedure sp_transfer_student)"
            )
            QVBoxLayout(transfer_box).addLayout(row)

        layout = QVBoxLayout(self)
        layout.addWidget(summary_box, 3)
        layout.addWidget(transcript_box, 3)
        if not self._session or self._session.is_admin:
            layout.addWidget(transfer_box)

    def _table_export(self, title: str, table) -> dict:
        headers, rows = table_data(table)
        user = getattr(self._session, "username", "")
        return {"title": title, "subtitle": f"Exported by {user}" if user else "", "headers": headers, "rows": rows}

    def _transcript_export(self) -> dict:
        if self._transcript.rowCount() == 0:
            self._show_transcript()  # fill it first, so one click is enough
        name = self._student.currentText() or "student"
        data = self._table_export(f"Transcript - {name}", self._transcript)
        data["subtitle"] = f"{name}   |   {self._gpa.text()}"
        return data

    def refresh(self) -> None:
        all_students = _reg_all(getattr(self._services, "students", None))
        if self._session and self._session.is_student:
            all_students = [
                s for s in all_students if s.id == self._session.student_id
            ]
        students = [
            (s.id, f"{s.full_name} ({s.student_number})") for s in all_students
        ]
        courses = [
            (c.id, f"{c.code} - {c.title}")
            for c in _reg_all(getattr(self._services, "courses", None))
        ]

        combos_to_refresh = [(self._student, students)]
        if hasattr(self, "_t_student") and self._t_student is not None:
            combos_to_refresh.extend(
                [
                    (self._t_student, students),
                    (self._t_from, courses),
                    (self._t_to, courses),
                ]
            )

        for combo, items in combos_to_refresh:
            current = combo.currentData()
            combo.clear()
            for value, label in items:
                combo.addItem(label, value)
            index = combo.findData(current)
            if index >= 0:
                combo.setCurrentIndex(index)
        try:
            if hasattr(self._services.reports, "course_summary"):
                fill_table(
                    self._summary,
                    SUMMARY_COLUMNS,
                    self._services.reports.course_summary(),
                )
        except DatabaseError as exc:
            QMessageBox.warning(self, "Report error", str(exc))

    def _show_transcript(self) -> None:
        student_id = self._student.currentData()
        if student_id is None:
            return
        try:
            rows = self._services.reports.transcript(student_id)
            gpa = self._services.reports.gpa(student_id)
        except DatabaseError as exc:
            QMessageBox.warning(self, "Report error", str(exc))
            return
        fill_table(self._transcript, TRANSCRIPT_COLUMNS, rows)
        self._gpa.setText(f"GPA: {gpa if gpa is not None else '-'}")

    def _transfer(self) -> None:
        student_id, source, target = (
            self._t_student.currentData(),
            self._t_from.currentData(),
            self._t_to.currentData(),
        )
        if None in (student_id, source, target):
            QMessageBox.warning(self, "Transfer", "Choose a student and two courses.")
            return
        try:
            self._services.reports.transfer_student(student_id, source, target)
        except DatabaseError as exc:
            QMessageBox.warning(
                self, "Transfer failed - nothing was changed", str(exc)
            )
            return
        self.activity.emit(
            "Transfer",
            f"{self._t_student.currentText()}: {self._t_from.currentText()} -> {self._t_to.currentText()}",
        )
        self.status.emit("Transfer completed.")
        self.changed.emit()