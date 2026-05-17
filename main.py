from __future__ import annotations

import sys
from pathlib import Path

from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication

from ui.advanced_dialog import AdvancedEquationDialog


APP_NAME = "Maßburg"
WINDOWS_APP_ID = "Massburg.Plotter"


def _resource_path(*parts: str) -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)).joinpath(*parts)


def _set_windows_app_id() -> None:
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(WINDOWS_APP_ID)
    except Exception:
        pass


def _app_icon() -> QIcon:
    icon_path = _resource_path("assets", "massburg_icon.ico")
    return QIcon(str(icon_path)) if icon_path.exists() else QIcon()


def main() -> int:
    _set_windows_app_id()
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("Massburg")
    icon = _app_icon()
    if not icon.isNull():
        app.setWindowIcon(icon)
    window = AdvancedEquationDialog(None)
    window.setWindowTitle(APP_NAME)
    if not icon.isNull():
        window.setWindowIcon(icon)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
