from __future__ import annotations

import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent


def _restart_inside_project_env() -> None:
    if getattr(sys, "frozen", False):
        return
    env_python = PROJECT_ROOT / "env" / "Scripts" / "python.exe"
    if not env_python.exists():
        return
    if Path(sys.executable).resolve() == env_python.resolve():
        return
    if os.environ.get("MASSBURG_ENV_RESTARTED") == "1":
        return
    os.environ["MASSBURG_ENV_RESTARTED"] = "1"
    os.execv(str(env_python), [str(env_python), str(Path(__file__).resolve()), *sys.argv[1:]])


try:
    from PyQt6.QtGui import QIcon
    from PyQt6.QtWidgets import QApplication
except ModuleNotFoundError as exc:
    if exc.name != "PyQt6":
        raise
    _restart_inside_project_env()
    raise

from ui.advanced_dialog import AdvancedEquationDialog


APP_NAME = "Maßburg"
WINDOWS_APP_ID = "Massburg.Plotter"


def _resource_path(*parts: str) -> Path:
    return Path(getattr(sys, "_MEIPASS", PROJECT_ROOT)).joinpath(*parts)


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
