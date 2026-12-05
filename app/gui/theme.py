"""Modern sleek SaaS-style QSS stylesheet for the School Portal PyQt6 GUI."""

MODERN_PORTAL_QSS = """
QMainWindow, QWidget {
    background-color: #0f172a;
    color: #e2e8f0;
    font-family: "Segoe UI", "Inter", Tahoma, Arial, sans-serif;
    font-size: 10pt;
}

/* Header Banner */
QFrame#PortalHeader {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1e293b, stop:1 #0f172a);
    border-bottom: 1px solid #334155;
    padding: 8px 14px;
}
QLabel#PortalTitle {
    color: #f8fafc;
    font-size: 15pt;
    font-weight: 700;
}
QLabel#PortalSubtitle {
    color: #94a3b8;
    font-size: 9pt;
}
QLabel#PortalBadge {
    background-color: #1d4ed8;
    color: #eff6ff;
    border-radius: 10px;
    padding: 4px 10px;
    font-weight: 600;
    font-size: 8.5pt;
}

/* Menu & Status Bar */
QMenuBar {
    background-color: #0b1120;
    color: #cbd5e1;
    border-bottom: 1px solid #1e293b;
    padding: 3px;
}
QMenuBar::item:selected {
    background-color: #1e293b;
    border-radius: 4px;
}
QMenu {
    background-color: #1e293b;
    color: #f1f5f9;
    border: 1px solid #334155;
}
QMenu::item:selected {
    background-color: #2563eb;
}
QStatusBar {
    background-color: #0b1120;
    color: #38bdf8;
    border-top: 1px solid #1e293b;
    font-weight: 500;
}

/* Tabs */
QTabWidget::pane {
    border: 1px solid #1e293b;
    background-color: #0f172a;
    border-radius: 8px;
    margin-top: -1px;
}
QTabBar::tab {
    background-color: #1e293b;
    color: #94a3b8;
    padding: 9px 18px;
    margin-right: 4px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    font-weight: 600;
}
QTabBar::tab:selected {
    background-color: #2563eb;
    color: #ffffff;
}
QTabBar::tab:hover:!selected {
    background-color: #334155;
    color: #f8fafc;
}

/* Cards / GroupBoxes */
QGroupBox {
    background-color: #1e293b;
    border: 1px solid #334155;
    border-radius: 10px;
    margin-top: 14px;
    padding: 16px 14px 14px 14px;
    font-weight: 700;
    color: #f8fafc;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 14px;
    padding: 2px 8px;
    background-color: #2563eb;
    color: #ffffff;
    border-radius: 6px;
}

/* Inputs */
QLineEdit, QPlainTextEdit, QDateEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background-color: #0f172a;
    color: #f8fafc;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 6px 10px;
    selection-background-color: #2563eb;
}
QLineEdit:focus, QPlainTextEdit:focus, QDateEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {
    border: 1px solid #3b82f6;
}
QComboBox::drop-down {
    border: none;
    width: 24px;
}
QComboBox QAbstractItemView {
    background-color: #1e293b;
    color: #f8fafc;
    selection-background-color: #2563eb;
    border: 1px solid #334155;
}

/* Buttons */
QPushButton {
    background-color: #2563eb;
    color: #ffffff;
    border: none;
    border-radius: 6px;
    padding: 8px 14px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #3b82f6;
}
QPushButton:pressed {
    background-color: #1d4ed8;
}
QPushButton:disabled {
    background-color: #1e293b;
    color: #64748b;
    border: 1px solid #334155;
}
QPushButton#DangerButton {
    background-color: #dc2626;
}
QPushButton#DangerButton:hover {
    background-color: #ef4444;
}
QPushButton#SecondaryButton {
    background-color: #334155;
    color: #e2e8f0;
}
QPushButton#SecondaryButton:hover {
    background-color: #475569;
}

/* Tables */
QTableWidget {
    background-color: #1e293b;
    alternate-background-color: #172033;
    color: #f1f5f9;
    gridline-color: #334155;
    border: 1px solid #334155;
    border-radius: 8px;
    selection-background-color: #2563eb;
    selection-color: #ffffff;
}
QHeaderView::section {
    background-color: #0b1120;
    color: #93c5fd;
    padding: 8px;
    border: none;
    border-bottom: 1px solid #334155;
    border-right: 1px solid #1e293b;
    font-weight: 700;
}
QTableWidget::item {
    padding: 6px;
}

/* Splitter */
QSplitter::handle {
    background-color: #334155;
    width: 2px;
}

/* Labels never paint a dark box over cards / banners */
QLabel {
    background: transparent;
}

/* Tooltips */
QToolTip {
    background-color: #1e293b;
    color: #f8fafc;
    border: 1px solid #3b82f6;
    border-radius: 4px;
    padding: 4px 8px;
}

/* Selected tab gets an accent underline; rows light up under the mouse */
QTabBar::tab:selected {
    border-bottom: 3px solid #93c5fd;
}
QTableWidget::item:hover {
    background-color: #26354d;
}

/* Slim dark scrollbars (the default light ones look out of place) */
QScrollBar:vertical {
    background: #0f172a; width: 12px; margin: 0;
}
QScrollBar::handle:vertical {
    background: #334155; border-radius: 6px; min-height: 30px; margin: 2px;
}
QScrollBar::handle:vertical:hover {
    background: #475569;
}
QScrollBar:horizontal {
    background: #0f172a; height: 12px; margin: 0;
}
QScrollBar::handle:horizontal {
    background: #334155; border-radius: 6px; min-width: 30px; margin: 2px;
}
QScrollBar::handle:horizontal:hover {
    background: #475569;
}
QScrollBar::add-line, QScrollBar::sub-line {
    width: 0; height: 0;
}
QScrollBar::add-page, QScrollBar::sub-page {
    background: transparent;
}
"""