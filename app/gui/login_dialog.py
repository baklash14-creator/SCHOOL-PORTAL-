"""Animated Role-Based Login Window for Admin, Teacher, and Student portals.

Animations: staggered fade-in, slowly moving gradient banner, role drop-down with a turning
arrow, colour change per role, typewriter "Fill Demo Credentials", and a shake on a wrong login.
"""
from __future__ import annotations

import math
from pathlib import Path

from PyQt6.QtCore import (
    QEasingCurve,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSequentialAnimationGroup,
    Qt,
    QTimer,
    QVariantAnimation,
)
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QGradient,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.auth import AuthService, UserSession
from app.database import DatabaseError
from app.gui.sounds import sounds
from app.gui.widgets import BackdropMixin, blend, fade_in


LOGO_FILE = Path(__file__).resolve().parent / "assets" / "login_logo.png"


class GradientBanner(QFrame):
    """Header card whose gradient slowly drifts (seamless loop) and follows the role colour."""

    def __init__(self, accent: str, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("LoginBanner")
        self._accent = QColor(accent)
        self._phase = 0.0
        self.setMinimumHeight(128)
        # Optional: put your own picture at app/gui/assets/login_logo.png and it replaces the drawn logo.
        self._logo = QPixmap(str(LOGO_FILE)) if LOGO_FILE.is_file() else QPixmap()
        if not self._logo.isNull():
            self._logo = self._logo.scaled(
                92, 92, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
        self.setStyleSheet("QLabel { background: transparent; border: none; padding: 0; }")
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(9000)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setLoopCount(-1)
        self._anim.valueChanged.connect(self._on_tick)

    def set_accent(self, color: QColor) -> None:
        self._accent = QColor(color)
        self.update()

    def start(self) -> None:
        if self._anim.state() != QVariantAnimation.State.Running:
            self._anim.start()

    def stop(self) -> None:
        self._anim.stop()

    def _on_tick(self, value) -> None:
        self._phase = float(value)
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect())
        path = QPainterPath()
        path.addRoundedRect(rect, 14, 14)
        w, h = rect.width(), rect.height()
        # Moving the start point along the gradient axis by 2 x its length gives a seamless loop.
        sx, sy = 2 * w * self._phase, 2 * h * self._phase
        gradient = QLinearGradient(sx, sy, sx + w, sy + h)
        gradient.setSpread(QGradient.Spread.ReflectSpread)
        gradient.setColorAt(0.0, self._accent)
        gradient.setColorAt(1.0, blend(self._accent, QColor("#0f172a"), 0.62))
        painter.fillPath(path, QBrush(gradient))

        painter.save()
        painter.setClipPath(path)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 255, 255, 22))
        painter.drawEllipse(QPointF(w - 30, 12), 70, 70)
        painter.drawEllipse(QPointF(w - 95, h - 6), 46, 46)
        painter.restore()
        self._paint_logo(painter, w, h)

    def _paint_logo(self, painter: QPainter, w: float, h: float) -> None:
        """Round badge on the right that floats gently up and down."""
        bob = 3.5 * math.sin(self._phase * 2 * math.pi * 3)  # 3 slow bobs per loop
        cx, cy = w - 74, h / 2 + bob
        radius = 46.0
        badge = QPainterPath()
        badge.addEllipse(QPointF(cx, cy), radius, radius)

        painter.save()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 255, 255, 34))
        painter.drawPath(badge)
        if not self._logo.isNull():  # your own image, clipped to the circle
            painter.setClipPath(badge)
            painter.drawPixmap(QPoint(int(cx - 46), int(cy - 46)), self._logo)
            painter.setClipping(False)
        else:  # built-in graduation cap
            painter.setBrush(QColor(255, 255, 255, 235))
            cap = QPolygonF([QPointF(cx - 26, cy - 6), QPointF(cx, cy - 19),
                             QPointF(cx + 26, cy - 6), QPointF(cx, cy + 7)])
            painter.drawPolygon(cap)
            base = QPainterPath()
            base.moveTo(cx - 14, cy + 0.5)
            base.lineTo(cx - 14, cy + 11)
            base.quadTo(cx, cy + 20, cx + 14, cy + 11)
            base.lineTo(cx + 14, cy + 0.5)
            base.lineTo(cx, cy + 7)
            base.closeSubpath()
            painter.setBrush(QColor(255, 255, 255, 190))
            painter.drawPath(base)
            painter.setPen(QPen(QColor(255, 255, 255, 235), 2.2, Qt.PenStyle.SolidLine,
                                Qt.PenCapStyle.RoundCap))
            painter.drawLine(QPointF(cx + 21, cy - 5), QPointF(cx + 21, cy + 10))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#fde68a"))
            painter.drawEllipse(QPointF(cx + 21, cy + 12), 3.4, 3.4)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(255, 255, 255, 120), 1.6))
        painter.drawPath(badge)
        painter.restore()


class RoleCombo(QComboBox):
    """Drop-down (scroll-down) role selector with a chevron that turns when it opens."""

    def __init__(self, accent: str, parent=None) -> None:
        super().__init__(parent)
        self.setView(QListView())
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(48)
        self._arrow = 0.0
        self._turn_anim = QVariantAnimation(self)
        self._turn_anim.setDuration(200)
        self._turn_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._turn_anim.valueChanged.connect(self._on_turn)
        self.set_accent(QColor(accent))

    def set_accent(self, color: QColor) -> None:
        accent = QColor(color).name()
        self.setStyleSheet(
            f"""
            QComboBox {{
                background-color: #0f172a; color: #f8fafc; border: 2px solid {accent};
                border-radius: 10px; padding: 8px 44px 8px 14px;
                font-size: 11pt; font-weight: 700;
            }}
            QComboBox::drop-down {{ border: none; width: 40px; }}
            QComboBox QAbstractItemView {{
                background-color: #1e293b; color: #f8fafc; border: 1px solid #334155;
                selection-background-color: {accent}; selection-color: #ffffff;
                outline: 0; padding: 4px;
            }}
            QComboBox QAbstractItemView::item {{ min-height: 38px; padding-left: 10px; }}
            """
        )

    def _on_turn(self, value) -> None:
        self._arrow = float(value)
        self.update()

    def _turn(self, end: float) -> None:
        self._turn_anim.stop()
        self._turn_anim.setStartValue(self._arrow)
        self._turn_anim.setEndValue(end)
        self._turn_anim.start()

    def showPopup(self) -> None:
        self._turn(1.0)
        super().showPopup()

    def hidePopup(self) -> None:
        self._turn(0.0)
        super().hidePopup()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate(self.width() - 24, self.height() / 2)
        painter.rotate(180 * self._arrow)
        painter.setPen(QPen(QColor("#e2e8f0"), 2.4, Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawPolyline(QPolygonF([QPointF(-6, -3), QPointF(0, 3), QPointF(6, -3)]))


class LoginDialog(BackdropMixin, QDialog):
    """Role-selecting login dialog with quick-fill demo credential helpers."""

    ROLE_HINTS = {
        "Admin": ("admin", "admin123", "Full system access: manage students, faculty, courses, grades & reports."),
        "Teacher": ("alpha.conteh@school.example", "teacher123", "Faculty access: view assigned courses, manage class lists & record student scores."),
        "Student": ("STU-2026-001", "student123", "Student access: view enrolled courses, check assessment marks, GPA & transcript."),
    }
    ROLE_LABELS = {"Admin": "Administrator", "Teacher": "Teacher", "Student": "Student"}
    ROLE_ACCENTS = {"Admin": "#3b82f6", "Teacher": "#10b981", "Student": "#8b5cf6"}

    def __init__(self, auth_service: AuthService, parent=None) -> None:
        super().__init__(parent)
        self._init_backdrop(seed=3, fps=24)
        self._auth = auth_service
        self.session: UserSession | None = None
        self._selected_role = "Admin"
        self._accent = QColor(self.ROLE_ACCENTS["Admin"])
        self._accent_from = QColor(self._accent)
        self._accent_to = QColor(self._accent)
        self._groups: list[QSequentialAnimationGroup] = []
        self._desc_fade: QPropertyAnimation | None = None
        self._shake_anim: QPropertyAnimation | None = None
        self._type_queue: list[tuple[QLineEdit, str]] = []
        self.setWindowTitle("School Portal \u2014 Sign In")
        self.setFixedWidth(480)
        self._build_ui()

    # ------------------------------------------------------------------- UI
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 24, 26, 24)
        root.setSpacing(14)

        # Animated header banner
        self._banner = GradientBanner(self.ROLE_ACCENTS["Admin"])
        b_layout = QVBoxLayout(self._banner)
        b_layout.setContentsMargins(22, 20, 140, 20)
        b_layout.setSpacing(4)
        title = QLabel("Student Learning Portal")
        title.setStyleSheet("color: #ffffff; font-size: 17pt; font-weight: 800;")
        sub = QLabel("Choose your role and sign in")
        sub.setStyleSheet("color: #e0e7ff; font-size: 9.5pt;")
        b_layout.addWidget(title)
        b_layout.addWidget(sub)
        root.addWidget(self._banner)

        # Role selector: a drop-down list
        role_wrap = QWidget()
        role_wrap.setObjectName("RoleWrap")
        role_wrap.setStyleSheet("QWidget#RoleWrap { background: transparent; }")
        role_layout = QVBoxLayout(role_wrap)
        role_layout.setContentsMargins(0, 0, 0, 0)
        role_layout.setSpacing(6)
        role_caption = QLabel("I am signing in as")
        role_caption.setStyleSheet("color: #94a3b8; font-size: 9pt; font-weight: 600;")
        self._role_combo = RoleCombo(self.ROLE_ACCENTS["Admin"])
        for role in ("Admin", "Teacher", "Student"):
            self._role_combo.addItem(self.ROLE_LABELS[role], role)
        self._role_combo.currentIndexChanged.connect(self._on_role_changed)
        role_layout.addWidget(role_caption)
        role_layout.addWidget(self._role_combo)
        root.addWidget(role_wrap)

        # Role description
        self._desc_lbl = QLabel()
        self._desc_lbl.setObjectName("RoleDesc")
        self._desc_lbl.setWordWrap(True)
        root.addWidget(self._desc_lbl)

        # Credentials form (styles scoped by object name so labels stay clean)
        form_card = QFrame()
        form_card.setObjectName("LoginForm")
        form_card.setStyleSheet(
            "QFrame#LoginForm { background-color: #1e293b; border: 1px solid #334155; border-radius: 12px; }"
            "QFrame#LoginForm QLabel { background: transparent; border: none; padding: 0;"
            " font-weight: 600; color: #f8fafc; }"
            "QFrame#LoginForm QCheckBox { background: transparent; color: #94a3b8; }"
        )
        f_layout = QVBoxLayout(form_card)
        f_layout.setContentsMargins(18, 16, 18, 16)
        f_layout.setSpacing(8)

        self._user_lbl = QLabel("Username:")
        self._username = QLineEdit()
        self._username.setMinimumHeight(38)
        pw_lbl = QLabel("Password:")
        self._password = QLineEdit()
        self._password.setMinimumHeight(38)
        self._password.setEchoMode(QLineEdit.EchoMode.Password)
        self._password.setPlaceholderText("Enter password")
        self._username.returnPressed.connect(self._password.setFocus)
        self._password.returnPressed.connect(self._attempt_login)
        show_pw = QCheckBox("Show password")
        show_pw.toggled.connect(
            lambda on: self._password.setEchoMode(
                QLineEdit.EchoMode.Normal if on else QLineEdit.EchoMode.Password
            )
        )
        self._username.textChanged.connect(self._clear_error)
        self._password.textChanged.connect(self._clear_error)

        f_layout.addWidget(self._user_lbl)
        f_layout.addWidget(self._username)
        f_layout.addWidget(pw_lbl)
        f_layout.addWidget(self._password)
        f_layout.addWidget(show_pw)
        root.addWidget(form_card)

        # Inline error message (space is reserved so the window never jumps)
        self._error = QLabel("")
        self._error.setWordWrap(True)
        self._error.setMinimumHeight(40)
        root.addWidget(self._error)

        # Action buttons
        btn_wrap = QWidget()
        btn_wrap.setObjectName("BtnWrap")
        btn_wrap.setStyleSheet("QWidget#BtnWrap { background: transparent; }")
        btn_row = QHBoxLayout(btn_wrap)
        btn_row.setContentsMargins(0, 0, 0, 0)
        btn_row.setSpacing(10)
        demo_btn = QPushButton("Fill Demo Credentials")
        demo_btn.setObjectName("SecondaryButton")
        demo_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        demo_btn.setMinimumHeight(40)
        demo_btn.clicked.connect(self._fill_demo)
        self._login_btn = QPushButton("Sign In \u2192")
        self._login_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._login_btn.setMinimumHeight(40)
        self._login_btn.clicked.connect(self._attempt_login)
        btn_row.addWidget(demo_btn)
        btn_row.addWidget(self._login_btn, 1)
        root.addWidget(btn_wrap)

        # Typewriter timer for "Fill Demo Credentials"
        self._type_timer = QTimer(self)
        self._type_timer.setInterval(28)
        self._type_timer.timeout.connect(self._type_step)

        # Colour change animation when the role changes
        self._accent_anim = QVariantAnimation(self)
        self._accent_anim.setDuration(350)
        self._accent_anim.setStartValue(0.0)
        self._accent_anim.setEndValue(1.0)
        self._accent_anim.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._accent_anim.valueChanged.connect(self._on_accent_tick)

        self._animated = [self._banner, role_wrap, self._desc_lbl, form_card, btn_wrap]
        self._select_role("Admin", animate=False)

    # ------------------------------------------------------------ animation
    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._banner.start()
        self._backdrop_start()
        self._play_entrance()

    def hideEvent(self, event) -> None:
        self._banner.stop()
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
            fade.setDuration(450)
            fade.setStartValue(0.0)
            fade.setEndValue(1.0)
            fade.setEasingCurve(QEasingCurve.Type.OutCubic)
            group = QSequentialAnimationGroup(self)
            group.addPause(index * 90)
            group.addAnimation(fade)
            group.finished.connect(lambda w=widget: w.setGraphicsEffect(None))
            self._groups.append(group)
            group.start()

    def _on_accent_tick(self, value) -> None:
        self._apply_accent(blend(self._accent_from, self._accent_to, float(value)))

    def _apply_accent(self, color: QColor) -> None:
        self._accent = QColor(color)
        accent = self._accent.name()
        hover = blend(self._accent, QColor("#ffffff"), 0.15).name()
        pressed = blend(self._accent, QColor("#000000"), 0.2).name()
        self._banner.set_accent(self._accent)
        self._role_combo.set_accent(self._accent)
        self._desc_lbl.setStyleSheet(
            "QLabel#RoleDesc { background-color: #1e293b; border: 1px solid #334155;"
            f" border-left: 4px solid {accent}; border-radius: 8px; padding: 10px 12px;"
            " color: #cbd5e1; font-size: 9pt; }"
        )
        self._login_btn.setStyleSheet(
            f"QPushButton {{ background-color: {accent}; color: #ffffff; border: none;"
            " border-radius: 8px; padding: 8px 14px; font-weight: 700; }"
            f"QPushButton:hover {{ background-color: {hover}; }}"
            f"QPushButton:pressed {{ background-color: {pressed}; }}"
        )

    def _shake(self) -> None:
        if self._shake_anim is not None and self._shake_anim.state() == QPropertyAnimation.State.Running:
            return
        start = self.pos()
        anim = QPropertyAnimation(self, b"pos", self)
        anim.setDuration(400)
        offsets = (-10, 10, -8, 8, -4, 4)
        anim.setKeyValueAt(0.0, start)
        for step, dx in enumerate(offsets, start=1):
            anim.setKeyValueAt(step / (len(offsets) + 1), start + QPoint(dx, 0))
        anim.setKeyValueAt(1.0, start)
        self._shake_anim = anim
        anim.start()

    # -------------------------------------------------------------- behaviour
    def _on_role_changed(self, index: int) -> None:
        role = self._role_combo.itemData(index)
        if role:
            self._select_role(role)

    def _select_role(self, role: str, animate: bool = True) -> None:
        self._selected_role = role
        self._type_timer.stop()
        self._type_queue = []
        self._clear_error()

        user_hint, _, desc = self.ROLE_HINTS[role]
        self._desc_lbl.setText(desc)
        self._user_lbl.setText(
            {"Admin": "Admin Username:", "Teacher": "Teacher Email:"}.get(
                role, "Student Number or Email:"
            )
        )
        self._username.setPlaceholderText(f"e.g. {user_hint}")
        self._username.clear()
        self._password.clear()

        target = QColor(self.ROLE_ACCENTS[role])
        if animate:
            if self._desc_fade is not None:
                self._desc_fade.stop()
            self._desc_fade = fade_in(self._desc_lbl, 260)
            self._accent_anim.stop()
            self._accent_from = QColor(self._accent)
            self._accent_to = target
            self._accent_anim.start()
        else:
            self._apply_accent(target)
            self._accent_from = QColor(target)
            self._accent_to = QColor(target)
        self._username.setFocus()

    def _fill_demo(self) -> None:
        user_hint, pw_hint, _ = self.ROLE_HINTS[self._selected_role]
        self._username.clear()
        self._password.clear()
        self._type_queue = [(self._username, user_hint), (self._password, pw_hint)]
        self._type_timer.start()

    def _type_step(self) -> None:
        if not self._type_queue:
            self._type_timer.stop()
            return
        widget, text = self._type_queue[0]
        current = widget.text()
        if len(current) < len(text):
            widget.setText(text[: len(current) + 1])
        else:
            self._type_queue.pop(0)
            if not self._type_queue:
                self._type_timer.stop()

    def _show_error(self, message: str) -> None:
        self._error.setStyleSheet(
            "QLabel { background-color: rgba(239, 68, 68, 0.14); border: 1px solid #b91c1c;"
            " border-radius: 8px; padding: 8px 12px; color: #fecaca; font-size: 9pt; }"
        )
        self._error.setText(message)
        sounds.play("error")
        fade_in(self._error, 220)
        self._shake()

    def _clear_error(self, *_args) -> None:
        if self._error.text():
            self._error.setText("")
            self._error.setStyleSheet("")

    def _attempt_login(self) -> None:
        self._type_timer.stop()
        try:
            self.session = self._auth.authenticate(
                self._username.text(),
                self._password.text(),
                expected_role=self._selected_role,
            )
        except (ValueError, DatabaseError) as exc:
            self._show_error(str(exc))
            return
        sounds.play("success")
        self.accept()