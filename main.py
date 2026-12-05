"""School Portal entry point.

    python main.py --init-db   # create tables, functions, views, triggers, sample data & login accounts
    python main.py             # start the Role-Based Login & Portal GUI
"""
from __future__ import annotations

import argparse
import sys

from app.database import Database, DatabaseConfig, DatabaseError


def main() -> int:
    parser = argparse.ArgumentParser(description="School Portal (Python + PostgreSQL)")
    parser.add_argument("--init-db", action="store_true",
                        help="run database/NN_*.sql in order, then exit")
    parser.add_argument("--no-seed", action="store_true", help="with --init-db: skip the sample data")
    args, qt_args = parser.parse_known_args()

    db = Database(DatabaseConfig.from_env())

    if args.init_db:
        try:
            db.initialise(with_seed=not args.no_seed)
        except DatabaseError as exc:
            print(f"Database setup failed: {exc}", file=sys.stderr)
            return 1
        print("Database initialised (including Admin, Teacher & Student login accounts).")
        return 0

    from PyQt6.QtWidgets import QApplication, QDialog, QMessageBox
    from app.auth import AuthService
    from app.gui.login_dialog import LoginDialog
    from app.gui.main_window import MainWindow
    from app.gui.theme import MODERN_PORTAL_QSS

    app = QApplication([sys.argv[0], *qt_args])
    app.setStyle("Fusion")
    from pathlib import Path
    from PyQt6.QtGui import QIcon
    icon_file = Path(__file__).resolve().parent / "app" / "gui" / "assets" / "app_icon.png"
    if icon_file.is_file():
        app.setWindowIcon(QIcon(str(icon_file)))  # logo in the title bar and taskbar
    app.setStyleSheet(MODERN_PORTAL_QSS)
    font = app.font()
    font.setPointSize(10)
    app.setFont(font)

    try:
        db.ping()
    except DatabaseError as exc:
        QMessageBox.critical(
            None, "Cannot reach the database",
            f"{exc}\n\nCheck your .env settings, make sure PostgreSQL is running and "
            "that you ran:  python main.py --init-db")
        return 1

    # Lively startup splash (click or press Esc to skip)
    from app.gui.splash import SplashScreen
    SplashScreen().exec()

    auth_service = AuthService(db)

    # Loop allows seamless "Switch Role / Logout" back to the Login screen
    while True:
        login = LoginDialog(auth_service)
        if login.exec() != QDialog.DialogCode.Accepted or login.session is None:
            return 0

        logged_out = False
        window = MainWindow(db, login.session)

        def _on_logout():
            nonlocal logged_out
            logged_out = True

        window.logout_requested.connect(_on_logout)
        window.show()
        exit_code = app.exec()
        if not logged_out:
            return exit_code


if __name__ == "__main__":
    sys.exit(main())