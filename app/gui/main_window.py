"""Main window: modern header banner, role-aware Dashboard, role-scoped tabs, and Switch User / Logout."""
from __future__ import annotations

from PyQt6.QtCore import QEasingCurve, QParallelAnimationGroup, QPoint, QPropertyAnimation, pyqtSignal
from PyQt6.QtGui import QAction, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.activity import ActivityLog
from app.auth import UserSession
from app.database import Database, DatabaseError
from app.gui.activity_tab import ActivityTab
from app.gui.dashboard_tab import DashboardTab
from app.gui.dock import FloatingDock
from app.gui.profiles import MyProfileTab, ProfilesTab
from app.gui.sounds import sounds
from app.gui.report_tab import ReportTab
from app.gui.tabs import (
    CoursesTab,
    DepartmentsTab,
    EnrollmentsTab,
    ResultsTab,
    StudentsTab,
    TeachersTab,
)
from app.services import services


def _dock_icon(label: str) -> str:
    """Pick the dock icon from the tab name."""
    text = label.lower()
    for word, icon in (
        ("dashboard", "dashboard"), ("activity", "activity"), ("profile", "profile"), ("student", "students"),
        ("teacher", "teachers"), ("department", "departments"), ("course", "courses"),
        ("enroll", "enrollments"), ("result", "results"), ("transcript", "reports"),
        ("report", "reports"),
    ):
        if word in text:
            return icon
    return "dashboard"


class MainWindow(QMainWindow):
    logout_requested = pyqtSignal()

    def __init__(self, db: Database, session: UserSession) -> None:
        super().__init__()

        self._session = session
        if db is not None and hasattr(services, "db") and services.db is not db:
            self._services = type(services)(db)
        else:
            self._services = services

        self.setWindowTitle(
            f"School Portal — {session.role} Portal ({session.display_name})"
        )

        self._activity = ActivityLog(db) if db is not None else None

        # Top Modern Portal Header
        header = QFrame()
        header.setObjectName("PortalHeader")

        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(16, 10, 16, 10)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)

        title_lbl = QLabel("Student Learning Portal")
        title_lbl.setObjectName("PortalTitle")

        sub_lbl = QLabel(
            f"Signed in as {session.display_name}  •  Role: {session.role}"
        )
        sub_lbl.setObjectName("PortalSubtitle")

        title_col.addWidget(title_lbl)
        title_col.addWidget(sub_lbl)

        # EmailJS Status
        email_service = getattr(self._services, "email", None) or getattr(
            self._services, "mailer", None
        )

        email_state = (
            "EmailJS Live"
            if email_service is not None
            and getattr(email_service, "is_configured", False)
            else "EmailJS Sandbox"
        )

        badge = QLabel(
            f"{session.role.upper()} PORTAL  •  {email_state}"
        )
        badge.setObjectName("PortalBadge")

        logout_btn = QPushButton("Switch Role / Logout")
        logout_btn.setObjectName("SecondaryButton")
        logout_btn.clicked.connect(self._logout)

        header_layout.addLayout(title_col, 1)
        header_layout.addWidget(badge)
        header_layout.addWidget(logout_btn)

        # Build Role-Scoped Tabs
        self._tabs = QTabWidget()

        dashboard = DashboardTab(self._services, session)
        dashboard.navigate_to.connect(self._jump_to_tab)

        if session.is_admin:
            self._pages = [
                (dashboard, "&Dashboard"),
                (StudentsTab(self._services), "&Students"),
                (ProfilesTab(self._services, session), "&Profiles"),
                (TeachersTab(self._services), "&Teachers"),
                (DepartmentsTab(self._services), "&Departments"),
                (CoursesTab(self._services), "&Courses"),
                (EnrollmentsTab(self._services), "&Enrollments"),
                (ResultsTab(self._services), "Res&ults"),
                (ReportTab(self._services), "&Reports"),
                (ActivityTab(self._activity, session), "&Activity"),
            ]

        elif session.is_teacher:
            self._pages = [
                (dashboard, "&Dashboard"),
                (CoursesTab(self._services, session=session), "&Courses"),
                (ProfilesTab(self._services, session), "&Profiles"),
                (EnrollmentsTab(self._services, session=session), "&Enrollments"),
                (ResultsTab(self._services, session=session), "Res&ults"),
                (ReportTab(self._services, session=session), "&Reports"),
            ]

        else:  # Student
            self._pages = [
                (dashboard, "&Dashboard"),
                (MyProfileTab(self._services, session), "My &Profile"),
                (
                    EnrollmentsTab(self._services, session=session),
                    "My &Enrollments",
                ),
                (
                    ResultsTab(self._services, session=session),
                    "My Res&ults",
                ),
                (
                    ReportTab(self._services, session=session),
                    "My &Transcript",
                ),
            ]

        for page, label in self._pages:
            self._tabs.addTab(page, label)
            page.status.connect(self._on_status)
            if hasattr(page, "activity"):
                page.activity.connect(self._log_activity)

        for page, _ in self._pages:
            page.changed.connect(self._refresh_pages)

        # Floating bottom dock replaces the tab bar
        try:
            self._tabs.tabBar().hide()
        except Exception:  # noqa: BLE001 - fall back to a zero-height tab bar
            self._tabs.setStyleSheet("QTabBar::tab { height: 0px; width: 0px; margin: 0; padding: 0; }")
        self._dock = FloatingDock()
        for _page, label in self._pages:
            clean = label.replace("&", "")
            self._dock.add_item(clean[3:] if clean.startswith("My ") else clean, _dock_icon(clean))
        self._dock.currentChanged.connect(self._tabs.setCurrentIndex)
        self._tabs.currentChanged.connect(lambda index: self._dock.set_current(index))
        for number in range(min(9, len(self._pages))):  # Ctrl+1 ... Ctrl+9 jump to a page
            shortcut = QShortcut(QKeySequence(f"Ctrl+{number + 1}"), self)
            shortcut.activated.connect(lambda n=number: self._tabs.setCurrentIndex(n))

        # Pages slide left / right when switching tabs
        self._dashboard = dashboard
        self._last_index = 0
        self._page_group = None
        self._page_anim_widget = None
        self._page_anim_end = None
        self._tabs.currentChanged.connect(self._animate_tab_change)

        # Main Container
        container = QWidget()

        container_layout = QVBoxLayout(container)
        container_layout.setContentsMargins(0, 0, 0, 0)
        container_layout.setSpacing(0)

        container_layout.addWidget(header)

        tab_wrapper = QWidget()

        tab_layout = QVBoxLayout(tab_wrapper)
        tab_layout.setContentsMargins(12, 12, 12, 8)
        tab_layout.addWidget(self._tabs)

        container_layout.addWidget(tab_wrapper, 1)
        container_layout.addWidget(self._dock)

        self.setCentralWidget(container)

        self._build_menu()

        self.reload_all()

    def _finish_page_animation(self) -> None:
        if self._page_group is not None:
            self._page_group.stop()
            self._page_group.deleteLater()
            self._page_group = None
        page = self._page_anim_widget
        if page is not None:
            try:
                page.setGraphicsEffect(None)
                if self._page_anim_end is not None:
                    page.move(self._page_anim_end)
            except RuntimeError:
                pass
        self._page_anim_widget = None

    def _animate_tab_change(self, index: int) -> None:
        sounds.play("switch")
        direction = 1 if index > self._last_index else -1  # new page comes from the right / left
        self._last_index = index
        page = self._tabs.widget(index)
        if page is None:
            return
        self._finish_page_animation()
        end = page.pos()
        start = end + QPoint(direction * int(page.width() * 0.45), 0)

        group = QParallelAnimationGroup(self)
        slide = QPropertyAnimation(page, b"pos")
        slide.setDuration(360)
        slide.setStartValue(start)
        slide.setEndValue(end)
        slide.setEasingCurve(QEasingCurve.Type.OutCubic)
        group.addAnimation(slide)
        if page is not self._dashboard:  # the dashboard has its own fade-in of its parts
            effect = QGraphicsOpacityEffect(page)
            effect.setOpacity(0.0)
            page.setGraphicsEffect(effect)
            fade = QPropertyAnimation(effect, b"opacity")
            fade.setDuration(360)
            fade.setStartValue(0.0)
            fade.setEndValue(1.0)
            group.addAnimation(fade)
        group.finished.connect(self._finish_page_animation)
        self._page_group = group
        self._page_anim_widget = page
        self._page_anim_end = end
        page.move(start)
        group.start()

    def _jump_to_tab(self, keyword: str) -> None:
        for i, (_, label) in enumerate(self._pages):
            if keyword.lower() in label.replace("&", "").lower():
                self._tabs.setCurrentIndex(i)
                return

    def _on_status(self, message: str) -> None:
        self.statusBar().showMessage(message, 8000)
        lower = message.lower()
        if not any(word in lower for word in ("fail", "error", "cannot", "not ")):
            sounds.play("success")
        for prefix, action in (("Exported", "Export"), ("Photo saved", "Photo"), ("Transfer completed", "Transfer")):
            if message.startswith(prefix) and prefix != "Transfer completed":  # transfers are logged by the report tab
                self._log_activity(action, message)

    def _log_activity(self, action: str, detail: str) -> None:
        if self._activity is not None:
            self._activity.record(self._session.username, self._session.role, action, detail)

    def _logout(self) -> None:
        self._log_activity("Logout", "Signed out")
        self.logout_requested.emit()
        self.close()

    def _build_menu(self) -> None:
        file_menu = self.menuBar().addMenu("&File")

        reload_action = QAction("&Reload from database", self)
        reload_action.setShortcut("F5")
        reload_action.triggered.connect(self.reload_all)

        switch_action = QAction("&Switch User / Logout", self)
        switch_action.setShortcut("Ctrl+L")
        switch_action.triggered.connect(self._logout)

        quit_action = QAction("&Quit", self)
        quit_action.setShortcut("Ctrl+Q")
        quit_action.triggered.connect(self.close)

        file_menu.addAction(reload_action)
        file_menu.addAction(switch_action)
        file_menu.addSeparator()
        file_menu.addAction(quit_action)

        view_menu = self.menuBar().addMenu("&View")
        sound_action = QAction("&Sound effects", self)
        sound_action.setCheckable(True)
        sound_action.setChecked(sounds.enabled)
        sound_action.setShortcut("Ctrl+M")
        sound_action.toggled.connect(sounds.set_enabled)
        view_menu.addAction(sound_action)

        if self._session.is_admin:
            email_menu = self.menuBar().addMenu("&Notifications")

            preview_action = QAction(
                "Preview &Welcome Email Template", self
            )
            preview_action.triggered.connect(
                self._preview_welcome_email
            )

            email_menu.addAction(preview_action)

        help_menu = self.menuBar().addMenu("&Help")

        about_action = QAction("&About", self)
        about_action.triggered.connect(self._about)

        help_menu.addAction(about_action)

    def _preview_welcome_email(self) -> None:
        students = self._services.students.registry.all()

        if not students:
            QMessageBox.information(
                self,
                "Welcome Email Preview",
                "Add a student first to preview their welcome email.",
            )
            return

        sample = students[0]

        dept_registry = getattr(
            getattr(self._services, "departments", None), "registry", None
        )
        dept = dept_registry.get(sample.department_id) if dept_registry else None
        dept_name = dept.name if dept else "General"

        mailer = getattr(self._services, "email", None) or getattr(
            self._services, "mailer", None
        )
        if mailer is None or not hasattr(mailer, "build_welcome_message"):
            QMessageBox.information(
                self,
                "Welcome Email Preview",
                f"<b>To:</b> {sample.email}<br>"
                f"<b>Student:</b> {getattr(sample, 'full_name', getattr(sample, 'display_name', sample.email))}<br>"
                f"<b>Department:</b> {dept_name}",
            )
            return

        msg = mailer.build_welcome_message(sample, dept_name)

        if hasattr(msg, "get_payload"):
            payload = msg.get_payload(0)
            raw_body = payload.get_payload(decode=True) if hasattr(payload, "get_payload") else None
            plain = (
                raw_body.decode("utf-8", errors="replace")
                if isinstance(raw_body, (bytes, bytearray))
                else str(payload)
            )
            subject = msg["Subject"]
            recipient = msg["To"]
        elif isinstance(msg, dict):
            subject = msg.get("subject", "Welcome to School Portal")
            recipient = msg.get("to_email", sample.email)
            plain = msg.get("body", str(msg))
        else:
            subject = "Welcome to School Portal"
            recipient = sample.email
            plain = str(msg)

        QMessageBox.information(
            self,
            f"Welcome Email Preview — {sample.email}",
            f"<b>Subject:</b> {subject}<br>"
            f"<b>To:</b> {recipient}<br><hr>"
            f"<pre style='white-space:pre-wrap;"
            f"font-family:Segoe UI,Tahoma;'>{plain}</pre>",
        )

    def _refresh_pages(self) -> None:
        for page, _ in self._pages:
            page.refresh()

    def reload_all(self) -> None:
        try:
            if hasattr(self._services, "load_all"):
                self._services.load_all()
        except DatabaseError as exc:
            QMessageBox.critical(
                self,
                "Database error",
                str(exc),
            )
            return

        self._refresh_pages()

        self.statusBar().showMessage(
            f"Loaded portal data for {self._session.display_name}.",
            4000,
        )

    def _about(self) -> None:
        QMessageBox.about(
            self,
            "About School Portal",
            "<b>School Portal</b> - Role-Based Student Learning Management System.<br>"
            "Supports Admin, Teacher, and Student portals with interactive Dashboards.<br>"
            "Python (OOP + PyQt6) front end with a PostgreSQL back end; MIT licence.",
        )