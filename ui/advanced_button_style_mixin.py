from __future__ import annotations

import json
import os
from functools import partial
from pathlib import Path

import numpy as np
import pyqtgraph as pg
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
from mpl_toolkits.mplot3d import proj3d

try:
    import pyvista as pv
    from pyvistaqt import QtInteractor
except Exception:
    pv = None
    QtInteractor = None
from PyQt6.QtCore import QPoint, QSettings, QSize, Qt, QTimer
from PyQt6.QtGui import QBrush, QColor, QFont, QKeyEvent, QValidator
from PyQt6.QtWidgets import (
    QAbstractItemView, QButtonGroup, QCheckBox, QColorDialog, QDialog, QDialogButtonBox,
    QDoubleSpinBox, QFileDialog, QFormLayout, QFrame, QGraphicsDropShadowEffect, QGridLayout,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu,
    QMessageBox, QPushButton, QScrollArea, QSizePolicy, QSlider, QSpinBox, QSplitter,
    QStyle, QStyleOptionViewItem, QStyledItemDelegate, QStackedWidget, QTableWidget,
    QTableWidgetItem, QTextEdit, QVBoxLayout, QWidget,
)

from advanced_math_service import AdvancedVariable, advanced_equation_symbol, clean_advanced_variable, evaluate_advanced_implicit, evaluate_advanced_plot, evaluate_advanced_surface, expression_variable_names
from app_utils import attach_scientific_text_normalizer
from widgets import CompactButtonStepper, CompactDoubleButtonStepper, NoWheelDoubleSpinBox, NoWheelSpinBox, plotter_stepper_style_sheet
from ui.advanced_constants import *
from ui.advanced_dialog_widgets import AdvancedEquationDelegate, ButtonSettingsDialog, EquationColorDialog, EquationDomainDialog, EquationExamplesDialog


class AdvancedButtonStyleMixin:
    @staticmethod
    def _button_settings_path() -> Path:
        return Path(__file__).resolve().parents[1] / "massburg_button_settings.json"

    def _load_button_styles(self) -> dict:
        path = self._button_settings_path()
        if not path.exists():
            return {}
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return {}
        return payload if isinstance(payload, dict) else {}

    def _save_button_styles(self):
        try:
            self._button_settings_path().write_text(json.dumps(self._button_styles, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as exc:
            self.status.setText(f"Button settings save failed: {exc}")

    def _button_style_segment(self, widget: QWidget) -> str:
        stable_id = widget.property("buttonStyleId")
        if stable_id:
            return str(stable_id)
        name = str(widget.objectName() or widget.metaObject().className())
        parent = widget.parentWidget()
        if parent is None:
            return name
        same = [
            child
            for child in parent.findChildren(type(widget), options=Qt.FindChildOption.FindDirectChildrenOnly)
            if str(child.objectName() or child.metaObject().className()) == str(widget.objectName() or widget.metaObject().className())
        ]
        if len(same) > 1:
            name = f"{name}_{same.index(widget) + 1}"
        return name

    def _button_style_key(self, button: QPushButton) -> str:
        parts = []
        current = button
        while current is not None and current is not self:
            parts.append(self._button_style_segment(current))
            current = current.parentWidget()
        return "AdvancedEquationDialog::" + "/".join(reversed(parts))

    def _register_button_settings_targets(self):
        for button in self.findChildren(QPushButton):
            if button.window() is not self or button.objectName() in {"qt_colorpicker_button"}:
                continue
            button.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            try:
                button.customContextMenuRequested.disconnect()
            except TypeError:
                pass
            button.customContextMenuRequested.connect(lambda point, target=button: self._show_button_settings_menu(target, point))

    def _show_button_settings_menu(self, button: QPushButton, point):
        menu = QMenu(button)
        settings_action = menu.addAction("Settings")
        action = menu.exec(button.mapToGlobal(point))
        if action is settings_action:
            self._open_button_settings(button)

    def _open_button_settings(self, button: QPushButton):
        key = self._button_style_key(button)
        entry = dict(self._button_styles.get(key, {}))
        dialog = ButtonSettingsDialog(button, entry, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self._button_styles[key] = dialog.style_entry()
        self._save_button_styles()
        self._apply_button_settings()
        self.status.setText("Button settings saved.")

    def _button_style_sheet(self, button: QPushButton, entry: dict) -> str:
        object_name = button.objectName()
        selector = f"QPushButton#{object_name}" if object_name else "QPushButton"
        bg = str(entry.get("bg_color") or "#E5E7EB")
        text = str(entry.get("text_color") or "#111827")
        border = str(entry.get("border_color") or "#9CA3AF")
        border_width = max(0, min(8, int(entry.get("border_width", 1))))
        if bool(entry.get("effect_3d_enabled", False)):
            return f"""
                {selector} {{
                    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #FFFFFF, stop:0.55 {bg}, stop:1 #C7D2DE);
                    border-top: 1px solid #FFFFFF;
                    border-left: 1px solid #D9E6F2;
                    border-right: {border_width}px solid {border};
                    border-bottom: {max(1, border_width + 1)}px solid {border};
                    border-radius: 5px;
                    color: {text};
                    padding: 0;
                }}
                {selector}:pressed {{
                    background: {bg};
                    border-top: 2px solid #71889C;
                    border-bottom: 1px solid #FFFFFF;
                }}
            """
        return f"""
            {selector} {{
                background: {bg};
                border: {border_width}px solid {border};
                border-radius: 5px;
                color: {text};
                padding: 0;
            }}
            {selector}:hover {{
                border-color: #6B7280;
            }}
        """

    def _apply_button_settings(self):
        for button in self.findChildren(QPushButton):
            key = self._button_style_key(button)
            entry = self._button_styles.get(key)
            if not isinstance(entry, dict):
                continue
            if "text" in entry:
                button.setText(str(entry.get("text") or ""))
            width = max(20, min(220, int(entry.get("width") or button.width() or 70)))
            height = max(20, min(80, int(entry.get("height") or button.height() or 25)))
            button.setFixedSize(width, height)
            button.setStyleSheet(self._button_style_sheet(button, entry))
            if bool(entry.get("effect_3d_enabled", False)):
                shadow = QGraphicsDropShadowEffect(button)
                shadow.setBlurRadius(10)
                shadow.setOffset(0, 2)
                shadow.setColor(QColor(15, 23, 42, 70))
                button.setGraphicsEffect(shadow)
            else:
                button.setGraphicsEffect(None)

