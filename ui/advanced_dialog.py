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
    QAbstractItemView,
    QButtonGroup,
    QCheckBox,
    QColorDialog,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGraphicsDropShadowEffect,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QSplitter,
    QStyle,
    QStyleOptionViewItem,
    QStyledItemDelegate,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from advanced_math_service import (
    AdvancedVariable,
    advanced_equation_symbol,
    clean_advanced_variable,
    evaluate_advanced_implicit,
    evaluate_advanced_plot,
    evaluate_advanced_surface,
    expression_variable_names,
)
from app_utils import attach_scientific_text_normalizer
from widgets import CompactButtonStepper, CompactDoubleButtonStepper, NoWheelDoubleSpinBox, NoWheelSpinBox, plotter_stepper_style_sheet


SLIDER_STEPS = 1000
ADVANCED_STEPPER_HEIGHT = 26
ADVANCED_EQUATION_COLORS = ("#2563EB", "#DC2626", "#16A34A", "#9333EA", "#EA580C", "#0891B2")
ADVANCED_COLOR_ALPHA = 128
ADVANCED_STATE_VERSION = 1
SURFACE_SAMPLE_COUNT = 70
IMPLICIT_RESOLUTION_PRESETS = {"Low": 32, "Med": 48, "High": 64}
EQUATION_TYPE_DEFINITIONS = (
    ("Explicit", "y=f(x), z=f(x,y)"),
    ("Implicit", "F(x,y,z)=iso"),
    ("Parametric Curve", "x=f(t), y=g(t), z=h(t)"),
    ("Parametric Surface", "x=f(u,v), y=g(u,v), z=h(u,v)"),
    ("Polar/Cylindrical", "r=f(theta), r=f(theta,z)"),
    ("Spherical", "r=f(theta,phi)"),
    ("Inequality/Region", "F(x,y,z)<0"),
    ("System/Intersection", "F=0, G=0"),
    ("Differential/ODE", "dy/dx=f(x,y)"),
)
EQUATION_TYPE_BUTTON_LABELS = {
    "Explicit": "Explicit",
    "Implicit": "Implicit",
    "Parametric Curve": "Param Curve",
    "Parametric Surface": "Param Surf",
    "Polar/Cylindrical": "Polar/Cyl",
    "Spherical": "Spherical",
    "Inequality/Region": "Ineq/Region",
    "System/Intersection": "System/Inter",
    "Differential/ODE": "Diff/ODE",
}
ADVANCED_EXAMPLE_DEFAULTS = {
    "Explicit": {
        "equations": [{"label": "F(x,y)", "expression": "sin(x)*cos(y)", "range_min": -1.0, "range_max": 1.0}],
        "variables": [
            {"name": "x", "minimum": -10.0, "maximum": 10.0, "current": 0.0},
            {"name": "y", "minimum": -10.0, "maximum": 10.0, "current": 0.0},
        ],
        "plot_mode": "3D",
    },
    "Implicit": {
        "equations": [{"label": "F(x,y,z)", "expression": "sin(x)*cos(y)+sin(y)*cos(z)+sin(z)*cos(x)", "range_min": -10.0, "range_max": 10.0}],
        "variables": [
            {"name": "x", "minimum": -6.28, "maximum": 6.28, "current": 0.0},
            {"name": "y", "minimum": -6.28, "maximum": 6.28, "current": 0.0},
            {"name": "z", "minimum": -6.28, "maximum": 6.28, "current": 0.0},
        ],
        "plot_mode": "Implicit",
        "implicit": {"iso": 0.0, "thickness": 0.0, "resolution": IMPLICIT_RESOLUTION_PRESETS["Med"]},
    },
    "Parametric Curve": {
        "equations": [
            {"label": "x(t)", "expression": "cos(t)", "range_min": -1.0, "range_max": 1.0},
            {"label": "y(t)", "expression": "sin(t)", "range_min": -1.0, "range_max": 1.0},
            {"label": "z(t)", "expression": "t/6.28", "range_min": -1.0, "range_max": 1.0},
        ],
        "variables": [{"name": "t", "minimum": -6.28, "maximum": 6.28, "current": 0.0}],
        "plot_mode": "2D",
    },
    "Parametric Surface": {
        "equations": [{"label": "z(u,v)", "expression": "sin(u)*cos(v)", "range_min": -1.0, "range_max": 1.0}],
        "variables": [
            {"name": "u", "minimum": -6.28, "maximum": 6.28, "current": 0.0},
            {"name": "v", "minimum": -6.28, "maximum": 6.28, "current": 0.0},
        ],
        "plot_mode": "3D",
    },
    "Polar/Cylindrical": {
        "equations": [{"label": "r(theta)", "expression": "1+0.35*cos(6*theta)", "range_min": 0.0, "range_max": 1.5}],
        "variables": [{"name": "theta", "minimum": 0.0, "maximum": 6.28, "current": 0.0}],
        "plot_mode": "2D",
    },
    "Spherical": {
        "equations": [{"label": "r(theta,phi)", "expression": "1+0.25*sin(3*theta)*cos(2*phi)", "range_min": 0.0, "range_max": 1.5}],
        "variables": [
            {"name": "theta", "minimum": 0.0, "maximum": 6.28, "current": 1.57},
            {"name": "phi", "minimum": 0.0, "maximum": 3.14, "current": 1.57},
        ],
        "plot_mode": "3D",
    },
    "Inequality/Region": {
        "equations": [{"label": "Region(x,y)", "expression": "where(x*x+y*y<25, 1, 0)", "range_min": 0.5, "range_max": 1.5}],
        "variables": [
            {"name": "x", "minimum": -8.0, "maximum": 8.0, "current": 0.0},
            {"name": "y", "minimum": -8.0, "maximum": 8.0, "current": 0.0},
        ],
        "plot_mode": "3D",
    },
    "System/Intersection": {
        "equations": [
            {"label": "F(x)", "expression": "sin(x)", "range_min": -1.0, "range_max": 1.0},
            {"label": "G(x)", "expression": "0.25*x", "range_min": -1.0, "range_max": 1.0},
        ],
        "variables": [{"name": "x", "minimum": -6.28, "maximum": 6.28, "current": 0.0}],
        "plot_mode": "2D",
    },
    "Differential/ODE": {
        "equations": [{"label": "y(x)", "expression": "exp(-0.2*x)*sin(x)", "range_min": -1.0, "range_max": 1.0}],
        "variables": [{"name": "x", "minimum": 0.0, "maximum": 12.0, "current": 2.0}],
        "plot_mode": "2D",
    },
}
EQ_COL_MIN_INCLUSIVE = 0
EQ_COL_MIN = 1
EQ_COL_MAX = 2
EQ_COL_MAX_INCLUSIVE = 3
EQ_COL_DOMAIN = 4
EQ_COL_NAME = 5
EQ_COL_EXPRESSION = 6
EQ_ROLE_COLOR = int(Qt.ItemDataRole.UserRole)
EQ_ROLE_VISIBLE = int(Qt.ItemDataRole.UserRole) + 1
EQ_ROLE_DOMAIN = int(Qt.ItemDataRole.UserRole) + 2
EQ_ROLE_PRECISION = int(Qt.ItemDataRole.UserRole) + 3
EQ_ROLE_STL_ROLE = int(Qt.ItemDataRole.UserRole) + 4
EQ_COLORED_COLUMNS = {
    EQ_COL_NAME,
    EQ_COL_EXPRESSION,
}
VAR_COL_NAME = 0
VAR_COL_MIN_INCLUSIVE = 1
VAR_COL_MIN = 2
VAR_COL_MAX = 3
VAR_COL_MAX_INCLUSIVE = 4
VAR_COL_VALUE = 5
VAR_COL_SLIDER = 6
VAR_ROLE_PRECISION = int(Qt.ItemDataRole.UserRole)


class AdvancedEquationDelegate(QStyledItemDelegate):
    def paint(self, painter, option, index):
        option = QStyleOptionViewItem(option)
        option.state &= ~QStyle.StateFlag.State_Selected
        option.state &= ~QStyle.StateFlag.State_HasFocus
        background = index.data(Qt.ItemDataRole.BackgroundRole)
        if isinstance(background, QBrush):
            painter.fillRect(option.rect, background)
            option.backgroundBrush = background
        super().paint(painter, option, index)

    def createEditor(self, parent, option, index):
        editor = super().createEditor(parent, option, index)
        if isinstance(editor, QLineEdit):
            attach_scientific_text_normalizer(editor)
        return editor


class AdvancedValueSpinBox(NoWheelDoubleSpinBox):
    def textFromValue(self, value: float) -> str:
        return f"{float(value):.12g}"

    def valueFromText(self, text: str) -> float:
        cleaned = str(text or "").strip().replace(",", ".")
        if cleaned in {"", "+", "-", ".", "+.", "-."}:
            return float(self.value())
        try:
            value = float(cleaned)
        except ValueError:
            return float(self.value())
        return min(max(value, float(self.minimum())), float(self.maximum()))

    def validate(self, text: str, pos: int):
        cleaned = str(text or "").strip().replace(",", ".")
        if cleaned in {"", "+", "-", ".", "+.", "-."}:
            return (QValidator.State.Intermediate, text, pos)
        try:
            value = float(cleaned)
        except ValueError:
            return (QValidator.State.Invalid, text, pos)
        if float(self.minimum()) <= value <= float(self.maximum()):
            return (QValidator.State.Acceptable, text, pos)
        return (QValidator.State.Intermediate, text, pos)


class EquationColorDialog(QDialog):
    def __init__(self, current: QColor, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Equation color")
        self.setObjectName("EquationColorDialog")
        self._apply_to_all = False
        self._syncing_alpha = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        self.color_dialog = QColorDialog(current, self)
        self.color_dialog.setOptions(
            QColorDialog.ColorDialogOption.DontUseNativeDialog
            | QColorDialog.ColorDialogOption.NoButtons
            | QColorDialog.ColorDialogOption.ShowAlphaChannel
        )
        self.color_dialog.currentColorChanged.connect(self._sync_alpha_from_color)
        layout.addWidget(self.color_dialog)

        alpha_row = QHBoxLayout()
        alpha_row.setContentsMargins(0, 0, 0, 0)
        alpha_row.setSpacing(5)
        alpha_label = QLabel("Opacity")
        alpha_label.setObjectName("AdvancedLabel")
        self.alpha_spin = QSpinBox()
        self.alpha_spin.setObjectName("WarmSpinBox")
        self.alpha_spin.setRange(0, 100)
        self.alpha_spin.setSuffix("%")
        self.alpha_spin.setValue(round(current.alpha() / 255 * 100))
        self.alpha_spin.setFixedSize(62, 25)
        self.alpha_spin.setStyleSheet(plotter_stepper_style_sheet("QSpinBox#WarmSpinBox"))
        self.alpha_spin.lineEdit().setStyleSheet("QLineEdit { padding: 0; margin: 0; border: none; background: transparent; }")
        self.alpha_spin.valueChanged.connect(self._sync_alpha_to_color)
        self.apply_all_check = QCheckBox("Apply to all")
        self.apply_all_check.setObjectName("AdvancedLabel")
        alpha_row.addWidget(alpha_label)
        alpha_row.addWidget(self.alpha_spin)
        alpha_row.addStretch(1)
        alpha_row.addWidget(self.apply_all_check)
        layout.addLayout(alpha_row)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.apply_all_button = buttons.addButton("Apply to all", QDialogButtonBox.ButtonRole.ActionRole)
        self.apply_all_button.clicked.connect(self._accept_apply_to_all)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _sync_alpha_to_color(self, value: int):
        if self._syncing_alpha:
            return
        self._syncing_alpha = True
        color = self.color_dialog.currentColor()
        color.setAlpha(round(max(0, min(100, int(value))) / 100 * 255))
        self.color_dialog.setCurrentColor(color)
        self._syncing_alpha = False

    def _sync_alpha_from_color(self, color: QColor):
        if self._syncing_alpha:
            return
        self._syncing_alpha = True
        self.alpha_spin.setValue(round(color.alpha() / 255 * 100))
        self._syncing_alpha = False

    def _accept_apply_to_all(self):
        self._apply_to_all = True
        self.accept()

    def selected_color(self) -> QColor:
        color = self.color_dialog.currentColor()
        color.setAlpha(round(self.alpha_spin.value() / 100 * 255))
        return color

    def apply_to_all(self) -> bool:
        return bool(self._apply_to_all or self.apply_all_check.isChecked())


class ButtonSettingsDialog(QDialog):
    def __init__(self, button: QPushButton, entry: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Button Settings")
        self.setObjectName("ButtonSettingsDialog")
        self._bg_color = str(entry.get("bg_color") or "#E5E7EB")
        self._text_color = str(entry.get("text_color") or "#111827")
        self._border_color = str(entry.get("border_color") or "#9CA3AF")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(5)
        self.text_edit = QLineEdit(str(entry.get("text") if entry.get("text") is not None else button.text()))
        self.width_spin = QSpinBox()
        self.width_spin.setRange(20, 220)
        self.width_spin.setValue(int(entry.get("width") or button.width() or 70))
        self.height_spin = QSpinBox()
        self.height_spin.setRange(20, 80)
        self.height_spin.setValue(int(entry.get("height") or button.height() or 25))
        self.border_width_spin = QSpinBox()
        self.border_width_spin.setRange(0, 8)
        self.border_width_spin.setValue(int(entry.get("border_width", 1)))
        self.effect_3d = QCheckBox("3D effect")
        self.effect_3d.setChecked(bool(entry.get("effect_3d_enabled", False)))
        self.bg_button = QPushButton("Background")
        self.bg_button.clicked.connect(self._choose_bg_color)
        self.text_button = QPushButton("Text")
        self.text_button.clicked.connect(self._choose_text_color)
        self.border_button = QPushButton("Border")
        self.border_button.clicked.connect(self._choose_border_color)
        form.addRow("Name", self.text_edit)
        form.addRow("Width", self.width_spin)
        form.addRow("Height", self.height_spin)
        form.addRow("Color", self.bg_button)
        form.addRow("Text color", self.text_button)
        form.addRow("Border color", self.border_button)
        form.addRow("Border width", self.border_width_spin)
        form.addRow("", self.effect_3d)
        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._refresh_color_buttons()

    def _refresh_color_buttons(self):
        for button, color in ((self.bg_button, self._bg_color), (self.text_button, self._text_color), (self.border_button, self._border_color)):
            qcolor = QColor(color)
            if not qcolor.isValid():
                qcolor = QColor("#E5E7EB")
            text = "#111827" if 0.299 * qcolor.red() + 0.587 * qcolor.green() + 0.114 * qcolor.blue() > 150 else "#FFFFFF"
            button.setStyleSheet(f"QPushButton {{ background: {qcolor.name()}; color: {text}; }}")

    def _choose_bg_color(self):
        color = QColorDialog.getColor(QColor(self._bg_color), self, "Button color")
        if color.isValid():
            self._bg_color = color.name()
            self._refresh_color_buttons()

    def _choose_text_color(self):
        color = QColorDialog.getColor(QColor(self._text_color), self, "Button text color")
        if color.isValid():
            self._text_color = color.name()
            self._refresh_color_buttons()

    def _choose_border_color(self):
        color = QColorDialog.getColor(QColor(self._border_color), self, "Button border color")
        if color.isValid():
            self._border_color = color.name()
            self._refresh_color_buttons()

    def style_entry(self) -> dict:
        return {
            "text": self.text_edit.text(),
            "width": int(self.width_spin.value()),
            "height": int(self.height_spin.value()),
            "bg_color": self._bg_color,
            "text_color": self._text_color,
            "border_color": self._border_color,
            "border_width": int(self.border_width_spin.value()),
            "effect_3d_enabled": bool(self.effect_3d.isChecked()),
        }


class STLSettingsDialog(QDialog):
    def __init__(self, thickness: float, watertight: bool, resolution: int, fill_between: bool, parent=None):
        super().__init__(parent)
        self.setWindowTitle("STL Settings")
        self.setObjectName("STLSettingsDialog")
        self.setFixedWidth(260)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        form_panel = QFrame()
        form_panel.setObjectName("STLSettingsPanel")
        form_layout = QGridLayout(form_panel)
        form_layout.setContentsMargins(8, 8, 8, 8)
        form_layout.setHorizontalSpacing(8)
        form_layout.setVerticalSpacing(7)

        self.thickness_spin = CompactDoubleButtonStepper(0.0, 1.0e6, max(0.0, float(thickness)))
        self.thickness_spin.setObjectName("STLCompactStepper")
        self.thickness_spin.setRange(0.0, 1.0e6)
        self.thickness_spin.setDecimals(4)
        self.thickness_spin.setSingleStep(0.1)
        self.thickness_spin.setFixedSize(82, 25)
        self.watertight_check = QCheckBox("Close/cap mesh when possible")
        self.watertight_check.setObjectName("STLWatertightCheck")
        self.watertight_check.setChecked(bool(watertight))
        self.fill_between_check = QCheckBox("Fill between / thickness volume")
        self.fill_between_check.setObjectName("STLFillBetweenCheck")
        self.fill_between_check.setChecked(bool(fill_between))
        self.fill_between_check.setToolTip("For 3D surfaces: use Lower/Upper row roles when set; otherwise use Thickness to create a closed volume.")
        self.resolution_spin = CompactButtonStepper(20, 180, max(20, min(180, int(resolution))))
        self.resolution_spin.setObjectName("STLCompactStepper")
        self.resolution_spin.setRange(20, 180)
        self.resolution_spin.setFixedSize(70, 25)

        for row, text in enumerate(("Thickness", "Resolution")):
            label = QLabel(text)
            label.setObjectName("STLSettingsLabel")
            label.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight)
            form_layout.addWidget(label, row, 0)
        form_layout.addWidget(self.thickness_spin, 0, 1)
        form_layout.addWidget(self.resolution_spin, 1, 1)
        form_layout.addWidget(self.watertight_check, 2, 0, 1, 2)
        form_layout.addWidget(self.fill_between_check, 3, 0, 1, 2)
        form_layout.setColumnStretch(0, 1)
        form_layout.setColumnStretch(1, 0)
        layout.addWidget(form_panel)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.setObjectName("STLSettingsButtons")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.setStyleSheet(
            """
            QDialog#STLSettingsDialog {
                background: #F4F6F3;
            }
            QFrame#STLSettingsPanel {
                background: #FAFAF7;
                border: 1px solid #B8C2BF;
                border-radius: 7px;
            }
            QLabel#STLSettingsLabel {
                color: #24312E;
                font-size: 9pt;
            }
            QCheckBox#STLWatertightCheck,
            QCheckBox#STLFillBetweenCheck {
                color: #24312E;
                font-size: 9pt;
                spacing: 6px;
                padding-top: 2px;
            }
            QCheckBox#STLWatertightCheck::indicator,
            QCheckBox#STLFillBetweenCheck::indicator {
                width: 14px;
                height: 14px;
                border: 1px solid #829792;
                border-radius: 3px;
                background: #EEF3F1;
            }
            QCheckBox#STLWatertightCheck::indicator:checked,
            QCheckBox#STLFillBetweenCheck::indicator:checked {
                background: #7EA184;
                border-color: #667E6B;
            }
            QDialogButtonBox#STLSettingsButtons QPushButton {
                min-width: 70px;
                min-height: 25px;
                border: 1px solid #9FAEAA;
                border-radius: 5px;
                background: #EEF3F1;
                color: #1F2A2E;
                padding: 0 10px;
            }
            QDialogButtonBox#STLSettingsButtons QPushButton:hover {
                background: #E2EAE7;
                border-color: #6E8491;
            }
            """
        )

    def values(self) -> tuple[float, bool, int, bool]:
        return (
            float(self.thickness_spin.value()),
            bool(self.watertight_check.isChecked()),
            int(self.resolution_spin.value()),
            bool(self.fill_between_check.isChecked()),
        )


class EquationExamplesDialog(QDialog):
    def __init__(self, examples: list[tuple[str, str, str]], parent=None):
        super().__init__(parent)
        self.setWindowTitle("Equation Examples")
        self.setObjectName("EquationExamplesDialog")
        self.resize(620, 520)
        self._examples = examples

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        self.search_edit = QLineEdit()
        self.search_edit.setObjectName("EquationExampleSearch")
        self.search_edit.setPlaceholderText("Search examples")
        self.search_edit.textChanged.connect(self._refresh_examples)
        layout.addWidget(self.search_edit)

        self.example_list = QListWidget()
        self.example_list.setObjectName("EquationExampleList")
        self.example_list.currentItemChanged.connect(lambda _current, _previous: self._sync_preview())
        self.example_list.itemDoubleClicked.connect(lambda _item: self.accept())
        layout.addWidget(self.example_list, 1)

        self.preview = QTextEdit()
        self.preview.setObjectName("EquationExamplePreview")
        self.preview.setReadOnly(True)
        self.preview.setFixedHeight(72)
        layout.addWidget(self.preview)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.use_button = buttons.addButton("Use Example", QDialogButtonBox.ButtonRole.AcceptRole)
        self.use_button.clicked.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._refresh_examples()

    def _refresh_examples(self):
        query = self.search_edit.text().strip().casefold()
        self.example_list.clear()
        for category, label, expression in self._examples:
            haystack = f"{category} {label} {expression}".casefold()
            if query and query not in haystack:
                continue
            item = QListWidgetItem(f"{category} | {label}    {expression}")
            item.setData(Qt.ItemDataRole.UserRole, (label, expression))
            self.example_list.addItem(item)
        if self.example_list.count() > 0:
            self.example_list.setCurrentRow(0)
        self._sync_preview()

    def _sync_preview(self):
        label, expression = self.selected_example()
        self.preview.setPlainText(f"{label}\n{expression}" if expression else "")
        self.use_button.setEnabled(bool(expression))

    def selected_example(self) -> tuple[str, str]:
        item = self.example_list.currentItem()
        if item is None:
            return "", ""
        value = item.data(Qt.ItemDataRole.UserRole)
        if isinstance(value, tuple) and len(value) == 2:
            return str(value[0]), str(value[1])
        return "", ""


class EquationDomainDialog(QDialog):
    def __init__(
        self,
        domain: dict | None,
        precision: int = 0,
        parent=None,
        default_domain: dict | None = None,
        same_axes: set[str] | None = None,
    ):
        super().__init__(parent)
        self.setWindowTitle("Equation Min-Max")
        self.setObjectName("EquationDomainDialog")
        self.setWindowFlag(Qt.WindowType.Tool, True)
        self._precision = max(0, min(12, int(precision)))
        self._default_domain = default_domain or {}
        self._fields: dict[tuple[str, str], QLineEdit] = {}
        self._same_buttons: dict[str, QPushButton] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)
        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(5)
        for axis in ("x", "y", "z"):
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(4)
            for side in ("min", "max"):
                edit = QLineEdit()
                edit.setObjectName("EquationDomainEdit")
                edit.setPlaceholderText(side)
                edit.setFixedWidth(72)
                value = (domain or {}).get(axis, {}).get(side)
                if value is not None:
                    edit.setText(self._format_value(float(value)))
                self._fields[(axis, side)] = edit
                row.addWidget(edit)
            same_button = QPushButton("Same")
            same_button.setObjectName("EquationDomainSameButton")
            same_button.setCheckable(True)
            same_button.setChecked(axis in (same_axes or set()))
            same_button.setFixedSize(52, 24)
            same_button.setToolTip(f"Apply {axis.upper()} min/max to all equations and future equations")
            self._same_buttons[axis] = same_button
            row.addWidget(same_button)
            default_button = QPushButton("Def")
            default_button.setObjectName("EquationDomainDefButton")
            default_button.setFixedSize(42, 24)
            default_button.setToolTip(f"Reset {axis.upper()} min/max to default values")
            default_button.clicked.connect(lambda _checked=False, selected_axis=axis: self._set_axis_defaults(selected_axis))
            row.addWidget(default_button)
            form.addRow(axis.upper(), row)
        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        clear_button = buttons.addButton("Clear", QDialogButtonBox.ButtonRole.ResetRole)
        clear_button.clicked.connect(self._clear_fields)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _format_value(self, value: float) -> str:
        if self._precision <= 0:
            return f"{float(value):.0f}"
        return f"{float(value):.{self._precision}f}".rstrip("0").rstrip(".")

    def _clear_fields(self):
        for edit in self._fields.values():
            edit.clear()

    def _set_axis_defaults(self, axis: str):
        self._set_axis_fields(axis, (self._default_domain or {}).get(axis) or {})

    def _set_axis_fields(self, axis: str, values: dict):
        for side in ("min", "max"):
            edit = self._fields.get((axis, side))
            if edit is None:
                continue
            value = values.get(side) if isinstance(values, dict) else None
            edit.setText("" if value is None else self._format_value(float(value)))

    def same_axes(self) -> set[str]:
        return {axis for axis, button in self._same_buttons.items() if button.isChecked()}

    def selected_domain(self) -> dict:
        domain: dict[str, dict[str, float]] = {}
        for axis in ("x", "y", "z"):
            axis_domain: dict[str, float] = {}
            for side in ("min", "max"):
                text = self._fields[(axis, side)].text().strip().replace(",", ".")
                if not text:
                    continue
                axis_domain[side] = float(text)
            if axis_domain:
                if "min" in axis_domain and "max" in axis_domain and axis_domain["min"] > axis_domain["max"]:
                    axis_domain["min"], axis_domain["max"] = axis_domain["max"], axis_domain["min"]
                domain[axis] = axis_domain
        return domain

    def accept(self):
        try:
            self.selected_domain()
        except ValueError:
            QMessageBox.warning(self, "Min-Max", "Use blank or numeric values.")
            return
        super().accept()


class AdvancedEquationDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.parent_window = parent
        self.setObjectName("AdvancedEquationDialog")
        self.setWindowTitle("Advanced")
        self.resize(1150, 650)
        self.setMinimumSize(900, 520)
        self._syncing_controls = False
        self._preserve_plot_view_on_redraw = False
        self._applying_state_payload = False
        self._active_equation_type = "Explicit"
        self._session_equation_states: dict[str, dict] = {}
        self._shared_domain_axes: set[str] = set()
        self._shared_equation_domains: dict[str, dict[str, float]] = {}
        self._syncing_equation_variable_panel = False
        self._graph_perspective_enabled = False
        self._button_styles = self._load_button_styles()
        self._matplot_view_elev = 26
        self._matplot_view_azim = -55
        self._stl_thickness = 0.2
        self._stl_watertight = True
        self._stl_resolution = 70
        self._stl_fill_between = False
        self._build_ui()
        self._disable_button_default_activation()
        self._set_dialog_style()
        self._register_button_settings_targets()
        self._apply_button_settings()
        self._apply_advanced_state_payload(self._advanced_example_payload("Explicit"))
        self._active_equation_type = "Explicit"
        self._restore_dialog_user_layout()
        self._schedule_redraw()

    def _disable_button_default_activation(self):
        for button in self.findChildren(QPushButton):
            button.setAutoDefault(False)
            button.setDefault(False)

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            focus = self.focusWidget()
            if focus is not None and not isinstance(focus, QPushButton):
                focus.clearFocus()
                event.accept()
                return
        super().keyPressEvent(event)

    def closeEvent(self, event):
        self._save_dialog_user_layout()
        super().closeEvent(event)

    @staticmethod
    def _dialog_layout_settings() -> QSettings:
        return QSettings("Massburg", "AdvancedEquationDialog")

    def _restore_dialog_user_layout(self):
        settings = self._dialog_layout_settings()
        settings.remove("variableTablesSplitter")
        geometry = settings.value("geometry")
        if geometry:
            self.restoreGeometry(geometry)
        size = settings.value("size")
        if isinstance(size, QSize) and size.isValid():
            self.resize(size)
        position = settings.value("position")
        if isinstance(position, QPoint):
            self.move(position)

    def _save_dialog_user_layout(self):
        settings = self._dialog_layout_settings()
        settings.setValue("geometry", self.saveGeometry())
        settings.setValue("size", self.size())
        settings.setValue("position", self.pos())

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(5)

        layout.addWidget(self._build_studio_header())

        self.equation_type_panel = self._build_equation_type_panel()
        layout.addWidget(self.equation_type_panel)

        self._create_graph_setting_buttons()
        layout.addWidget(self._build_top_settings_toolbar())

        content_splitter = QSplitter(Qt.Orientation.Horizontal)
        content_splitter.setObjectName("AdvancedContentSplitter")
        content_splitter.setChildrenCollapsible(False)
        content_splitter.setHandleWidth(7)

        top = QFrame()
        top.setObjectName("AdvancedPanel")
        top.setMinimumWidth(425)
        top.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        top_layout = QVBoxLayout(top)
        top_layout.setContentsMargins(5, 4, 5, 5)
        top_layout.setSpacing(4)
        top_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.right_column_splitter = QSplitter(Qt.Orientation.Vertical)
        self.right_column_splitter.setObjectName("AdvancedRightColumnSplitter")
        self.right_column_splitter.setChildrenCollapsible(False)
        self.right_column_splitter.setHandleWidth(7)
        top_layout.addWidget(self.right_column_splitter, 1)

        self.equation_table = QTableWidget(0, 7)
        self.equation_table.setObjectName("AdvancedEquationTable")
        self.equation_table.setHorizontalHeaderLabels(["[", "Min", "Max", "]", "Min-Max", "Name", "Equation"])
        self.equation_table.verticalHeader().hide()
        self.equation_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectItems)
        self.equation_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.equation_table.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed)
        self.equation_table.horizontalHeader().setMinimumSectionSize(12)
        self.equation_table.setShowGrid(True)
        for column in range(self.equation_table.columnCount()):
            self.equation_table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeMode.Interactive)
        self.equation_table.setColumnWidth(EQ_COL_MIN_INCLUSIVE, 14)
        self.equation_table.setColumnWidth(EQ_COL_MIN, 55)
        self.equation_table.setColumnWidth(EQ_COL_MAX, 55)
        self.equation_table.setColumnWidth(EQ_COL_MAX_INCLUSIVE, 14)
        self.equation_table.setColumnWidth(EQ_COL_DOMAIN, 62)
        self.equation_table.setColumnWidth(EQ_COL_NAME, 55)
        self.equation_table.setColumnWidth(EQ_COL_EXPRESSION, 260)
        self._lock_equation_stepper_columns(self.equation_table)
        self.equation_table.setMinimumHeight(96)
        self.equation_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.equation_table.setItemDelegate(AdvancedEquationDelegate(self.equation_table))
        self.equation_table.itemChanged.connect(self._on_equation_item_changed)
        self.equation_table.itemClicked.connect(self._on_equation_item_clicked)
        self.equation_table.currentCellChanged.connect(lambda _row, _column, _old_row, _old_column: self._sync_equation_variable_panel())
        self.equation_table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.equation_table.customContextMenuRequested.connect(self._show_equation_context_menu)
        self._build_graph_view_cluster()
        equation_table_panel = QFrame()
        equation_table_panel.setObjectName("AdvancedEquationTablePanel")
        equation_table_panel.setFrameShape(QFrame.Shape.StyledPanel)
        equation_table_layout = QVBoxLayout(equation_table_panel)
        equation_table_layout.setContentsMargins(5, 5, 5, 5)
        equation_table_layout.setSpacing(5)
        equation_table_layout.addWidget(self.equation_table, 1)
        self.implicit_generate_cluster = self._build_implicit_generate_cluster()

        self.equation_controls_widget = QWidget()
        self.equation_controls_widget.setObjectName("AdvancedEquationControlStrip")
        self.equation_controls_widget.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        equation_buttons = QHBoxLayout(self.equation_controls_widget)
        equation_buttons.setContentsMargins(0, 0, 0, 0)
        equation_buttons.setSpacing(5)
        self.btn_add_equation = QPushButton("+")
        self.btn_add_equation.setObjectName("ToolWarmButton")
        self.btn_add_equation.setProperty("buttonStyleId", "AddEquationButton")
        self.btn_add_equation.setFixedSize(25, 25)
        self.btn_add_equation.setToolTip("Add equation")
        self.btn_add_equation.clicked.connect(self._add_next_equation_row)
        self.btn_remove_equation = QPushButton("-")
        self.btn_remove_equation.setObjectName("ToolWarmButton")
        self.btn_remove_equation.setProperty("buttonStyleId", "RemoveEquationButton")
        self.btn_remove_equation.setFixedSize(25, 25)
        self.btn_remove_equation.setToolTip("Delete selected equation")
        self.btn_remove_equation.clicked.connect(self._remove_selected_equation)
        equation_buttons.addWidget(self._make_equation_button_cluster("AdvancedEquationEditCluster", self.btn_add_equation, self.btn_remove_equation))
        equation_buttons.addWidget(
            self._make_equation_button_cluster("AdvancedEquationAngleCluster", self.btn_angle_degree, self.btn_angle_radian, self.btn_angle_gradian)
        )
        equation_buttons.addStretch(1)
        equation_buttons.addWidget(self.implicit_generate_cluster)
        equation_buttons.addWidget(self._make_equation_button_cluster("AdvancedEquationSTLCluster", self.btn_stl_settings, self.btn_export_stl))
        equation_buttons.addWidget(self._make_equation_button_cluster("AdvancedEquationGenerateCluster", self.btn_generate_graph))
        self._refresh_equation_control_strip_width()
        self.equation_controls_scroll = QScrollArea()
        self.equation_controls_scroll.setObjectName("AdvancedEquationControlScroll")
        self.equation_controls_scroll.setWidgetResizable(False)
        self.equation_controls_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.equation_controls_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.equation_controls_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.equation_controls_scroll.setFixedHeight(42)
        self.equation_controls_scroll.setWidget(self.equation_controls_widget)
        equation_table_layout.addWidget(self.equation_controls_scroll)

        equation_area_panel = QWidget()
        equation_area_panel.setObjectName("AdvancedEquationAreaPanel")
        equation_area_layout = QHBoxLayout(equation_area_panel)
        equation_area_layout.setContentsMargins(0, 0, 0, 0)
        equation_area_layout.setSpacing(7)
        equation_area_layout.addWidget(equation_table_panel, 1)
        equation_area_layout.addWidget(self.graph_view_cluster, 0, Qt.AlignmentFlag.AlignTop)

        self._add_equation_row("F(x)", "sin(x)")

        variable_panel = QFrame()
        variable_panel.setObjectName("AdvancedVariablePanel")
        variable_panel.setFrameShape(QFrame.Shape.StyledPanel)
        variable_layout = QVBoxLayout(variable_panel)
        variable_layout.setContentsMargins(5, 5, 5, 5)
        variable_layout.setSpacing(5)

        self.global_variable_title = QLabel("General / fallback variables")
        self.global_variable_title.setObjectName("AdvancedVariableSectionTitle")
        variable_layout.addWidget(self.global_variable_title)
        self.variable_table = QTableWidget(0, 7)
        self.variable_table.setObjectName("AdvancedVariableTable")
        self.variable_table.setHorizontalHeaderLabels(["Var.", "[", "Min", "Max", "]", "Value", "Slider"])
        self.variable_table.verticalHeader().hide()
        self.variable_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.variable_table.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed)
        self.variable_table.setShowGrid(True)
        self.variable_table.horizontalHeader().setMinimumSectionSize(28)
        for column in range(self.variable_table.columnCount()):
            self.variable_table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeMode.Interactive)
        self.variable_table.setColumnWidth(VAR_COL_NAME, 65)
        self.variable_table.setColumnWidth(VAR_COL_MIN_INCLUSIVE, 14)
        self.variable_table.setColumnWidth(VAR_COL_MIN, 55)
        self.variable_table.setColumnWidth(VAR_COL_MAX, 55)
        self.variable_table.setColumnWidth(VAR_COL_MAX_INCLUSIVE, 14)
        self.variable_table.setColumnWidth(VAR_COL_VALUE, 55)
        self.variable_table.setColumnWidth(VAR_COL_SLIDER, 105)
        self._lock_variable_stepper_columns(self.variable_table)
        self.variable_table.setMinimumHeight(90)
        self.variable_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.variable_table.itemChanged.connect(self._on_variable_name_changed)
        self.variable_table.itemClicked.connect(self._on_variable_item_clicked)
        self.variable_table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.variable_table.customContextMenuRequested.connect(lambda pos: self._show_precision_row_menu(self.variable_table, pos))
        variable_layout.addWidget(self.variable_table, 1)

        controls = QHBoxLayout()
        controls.setSpacing(5)
        self.btn_detect = QPushButton("Detect")
        self.btn_detect.setObjectName("ToolWarmButton")
        self.btn_detect.setProperty("buttonStyleId", "DetectVariablesButton")
        self.btn_detect.setFixedSize(70, 25)
        self.btn_detect.clicked.connect(self._detect_variables)
        self.btn_add = QPushButton("Add")
        self.btn_add.setObjectName("ToolWarmButton")
        self.btn_add.setProperty("buttonStyleId", "AddVariableButton")
        self.btn_add.setFixedSize(55, 25)
        self.btn_add.clicked.connect(lambda: self._add_variable_row(self._next_variable_name(), -10.0, 10.0, 0.0))
        self.btn_remove = QPushButton("Delete")
        self.btn_remove.setObjectName("ToolWarmButton")
        self.btn_remove.setProperty("buttonStyleId", "RemoveVariableButton")
        self.btn_remove.setFixedSize(60, 25)
        self.btn_remove.clicked.connect(self._remove_last_variable)
        self.btn_examples_library = QPushButton("Examples")
        self.btn_examples_library.setObjectName("ToolWarmButton")
        self.btn_examples_library.setProperty("buttonStyleId", "ExamplesLibraryButton")
        self.btn_examples_library.setFixedSize(90, 25)
        self.btn_examples_library.clicked.connect(self._show_equation_examples)
        controls.addWidget(self.btn_detect)
        controls.addWidget(self.btn_add)
        controls.addWidget(self.btn_remove)
        controls.addStretch(1)
        controls.addWidget(self.btn_examples_library)
        variable_layout.addLayout(controls)

        variable_separator = QFrame()
        variable_separator.setObjectName("AdvancedVariableSeparator")
        variable_separator.setFrameShape(QFrame.Shape.HLine)
        variable_separator.setFrameShadow(QFrame.Shadow.Plain)
        variable_layout.addWidget(variable_separator)

        self.equation_variable_title = QLabel("Selected equation variables")
        self.equation_variable_title.setObjectName("AdvancedVariableSectionTitle")
        variable_layout.addWidget(self.equation_variable_title)
        self.equation_variable_table = QTableWidget(0, 7)
        self.equation_variable_table.setObjectName("AdvancedEquationVariableTable")
        self.equation_variable_table.setHorizontalHeaderLabels(["Var.", "[", "Min", "Max", "]", "Value", "Slider"])
        self.equation_variable_table.verticalHeader().hide()
        self.equation_variable_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.equation_variable_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.equation_variable_table.setShowGrid(True)
        self.equation_variable_table.horizontalHeader().setMinimumSectionSize(28)
        for column in range(self.equation_variable_table.columnCount()):
            self.equation_variable_table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeMode.Interactive)
        self.equation_variable_table.setColumnWidth(VAR_COL_NAME, 65)
        self.equation_variable_table.setColumnWidth(VAR_COL_MIN_INCLUSIVE, 14)
        self.equation_variable_table.setColumnWidth(VAR_COL_MIN, 55)
        self.equation_variable_table.setColumnWidth(VAR_COL_MAX, 55)
        self.equation_variable_table.setColumnWidth(VAR_COL_MAX_INCLUSIVE, 14)
        self.equation_variable_table.setColumnWidth(VAR_COL_VALUE, 55)
        self.equation_variable_table.setColumnWidth(VAR_COL_SLIDER, 105)
        self._lock_variable_stepper_columns(self.equation_variable_table)
        self.equation_variable_table.setMinimumHeight(90)
        self.equation_variable_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.equation_variable_table.itemClicked.connect(self._on_equation_variable_item_clicked)
        self.equation_variable_table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.equation_variable_table.customContextMenuRequested.connect(lambda pos: self._show_precision_row_menu(self.equation_variable_table, pos))
        variable_layout.addWidget(self.equation_variable_table, 1)

        examples_panel = QFrame()
        examples_panel.setObjectName("AdvancedExamplesPanel")
        examples_panel.setFrameShape(QFrame.Shape.StyledPanel)
        examples_layout = QVBoxLayout(examples_panel)
        examples_layout.setContentsMargins(5, 5, 5, 5)
        examples_layout.setSpacing(5)

        self.help_box = QTextEdit()
        self.help_box.setObjectName("AdvancedHelpBox")
        self.help_box.setReadOnly(True)
        self.help_box.setMinimumHeight(70)
        self.help_box.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.help_box.setPlainText(
            "Basic: sqrt(x), abs(x), exp(x), log(x)\n"
            "Trig: sin(x), cos(x), tan(x)\n"
            "Angle buttons: D/R/G = Degree/Radian/Gradian for sin/cos/tan and inverse trig\n"
            "Power: x^2, x^3, x**0.5\n"
            "Derivative: derivative(sin(x), x) or diff(x^2, x)\n"
            "Integral: integral(sin(x), x) or trapz(sin(x), x)\n"
            "Blend: w=(x-a)/(b-a); F=(1-w)*F1 + w*F2\n"
            "3D: F(x)=sin(x)+cos(y), add y, choose 3D\n"
            "Rows: name rows w(x), F1(x), F2(x), F(x) and use them below"
        )
        graph_help_block = QVBoxLayout()
        graph_help_block.setContentsMargins(0, 0, 0, 0)
        graph_help_block.setSpacing(0)
        graph_help_block.addWidget(self.help_box, 1)
        examples_layout.addLayout(graph_help_block, 1)
        self.right_column_splitter.addWidget(variable_panel)
        self.right_column_splitter.addWidget(examples_panel)
        self.right_column_splitter.setStretchFactor(0, 1)
        self.right_column_splitter.setStretchFactor(1, 0)
        self.right_column_splitter.setSizes([360, 210])

        plot_panel = QFrame()
        plot_panel.setObjectName("AdvancedPlotPanel")
        plot_panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        plot_layout = QVBoxLayout(plot_panel)
        plot_layout.setContentsMargins(0, 0, 0, 0)
        plot_layout.setSpacing(5)
        plot_area = QWidget()
        plot_area.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        plot_area_layout = QGridLayout(plot_area)
        plot_area_layout.setContentsMargins(0, 0, 0, 0)
        plot_area_layout.setSpacing(0)
        self.plot_stack = QStackedWidget()
        self.plot_stack.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.plot_stack.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self.plot_widget = pg.PlotWidget()
        self.plot_widget.setObjectName("AdvancedQtPlot")
        self.plot_widget.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.plot_widget.setBackground("#FFFFFF")
        self.plot_widget.showGrid(x=True, y=True, alpha=0.22)
        self.plot_widget.setLabel("left", "y")
        self.plot_widget.setTitle("")
        self.plot_widget.getAxis("left").setPen(pg.mkPen("#334155", width=1))
        self.plot_widget.getAxis("bottom").setPen(pg.mkPen("#334155", width=1))
        self.plot_widget.getAxis("left").setTextPen(pg.mkPen("#0F172A"))
        self.plot_widget.getAxis("bottom").setTextPen(pg.mkPen("#0F172A"))
        self.plot_widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.plot_curve_items = []
        self.point_items = []
        self.point_labels = []
        self.plot_stack.addWidget(self.plot_widget)

        self.matplot_figure = Figure(figsize=(6, 3), dpi=110)
        self.matplot_canvas = FigureCanvas(self.matplot_figure)
        self.matplot_canvas.setObjectName("AdvancedMatPlot3D")
        self.matplot_canvas.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.matplot_canvas.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.plot_stack.addWidget(self.matplot_canvas)

        self.pyvista_plotter = None
        self.pyvista_widget = self._build_pyvista_widget()
        self.pyvista_widget.setObjectName("AdvancedPyVista3D")
        self.pyvista_widget.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.pyvista_widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.plot_stack.addWidget(self.pyvista_widget)
        plot_area_layout.addWidget(self.plot_stack, 0, 0)

        self.plot_equation_splitter = QSplitter(Qt.Orientation.Vertical)
        self.plot_equation_splitter.setObjectName("AdvancedPlotEquationSplitter")
        self.plot_equation_splitter.setChildrenCollapsible(False)
        self.plot_equation_splitter.setHandleWidth(7)
        self.plot_equation_splitter.addWidget(plot_area)
        self.plot_equation_splitter.addWidget(equation_area_panel)
        self.plot_equation_splitter.setStretchFactor(0, 1)
        self.plot_equation_splitter.setStretchFactor(1, 0)
        self.plot_equation_splitter.setSizes([520, 180])
        plot_layout.addWidget(self.plot_equation_splitter, 1)

        self.status = QLabel("")
        self.status.setObjectName("AdvancedStatus")
        self.status.setFixedHeight(20)
        plot_layout.addWidget(self.status)

        left_scroll = QScrollArea()
        left_scroll.setObjectName("AdvancedLeftScroll")
        left_scroll.setWidgetResizable(True)
        left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        left_scroll.setWidget(top)
        left_scroll.setMinimumWidth(435)
        left_scroll.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
        content_splitter.addWidget(plot_panel)
        content_splitter.addWidget(left_scroll)
        content_splitter.setStretchFactor(0, 1)
        content_splitter.setStretchFactor(1, 0)
        content_splitter.setSizes([860, 455])
        layout.addWidget(content_splitter, 1)

        self._redraw_timer = QTimer(self)
        self._redraw_timer.setSingleShot(True)
        self._redraw_timer.setInterval(0)
        self._redraw_timer.timeout.connect(self._redraw_plot)

    def _build_studio_header(self) -> QFrame:
        header = QFrame()
        header.setObjectName("AdvancedStudioHeader")
        header.setFixedHeight(64)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(14, 7, 14, 7)
        header_layout.setSpacing(4)

        title_block = QVBoxLayout()
        title_block.setContentsMargins(0, 0, 0, 0)
        title_block.setSpacing(0)
        title = QLabel("Maßburg")
        title.setObjectName("AdvancedStudioTitle")
        subtitle = QLabel("Equation driven structure and graph design studio")
        subtitle.setObjectName("AdvancedStudioSubtitle")
        title_block.addWidget(title)
        title_block.addWidget(subtitle)
        header_layout.addLayout(title_block, 1)

        self.btn_new_advanced = self._make_header_file_button("New", "NewButton", self._new_advanced_state)
        self.btn_open_advanced = self._make_header_file_button("Open", "OpenButton", self._open_advanced_state)
        self.btn_save_advanced = self._make_header_file_button("Save", "SaveButton", self._save_advanced_state)
        self.btn_save_advanced_as = self._make_header_file_button("Save As", "SaveAsButton", self._save_advanced_state_as)
        for button in (
            self.btn_new_advanced,
            self.btn_open_advanced,
            self.btn_save_advanced,
            self.btn_save_advanced_as,
        ):
            header_layout.addWidget(button)

        for text, style_id, width, height in (
            ("Science", "HeaderScienceButton", 80, 35),
            ("About", "HeaderAboutButton", 80, 35),
            ("EN", "HeaderEnglishButton", 35, 35),
            ("TR", "HeaderTurkishButton", 35, 35),
        ):
            button = QPushButton(text)
            button.setObjectName("HeaderWarmButton")
            button.setProperty("buttonStyleId", style_id)
            button.setFixedSize(width, height)
            header_layout.addWidget(button)
        return header

    def _make_header_file_button(self, text: str, style_id: str, callback) -> QPushButton:
        button = QPushButton(text)
        button.setObjectName("HeaderWarmButton")
        button.setProperty("buttonStyleId", style_id)
        button.setFixedSize(80, 35)
        button.setToolTip(f"{text} Advanced setup")
        button.clicked.connect(callback)
        return button

    @staticmethod
    def _lock_equation_stepper_columns(table: QTableWidget):
        header = table.horizontalHeader()
        for column in (EQ_COL_MIN_INCLUSIVE, EQ_COL_MIN, EQ_COL_MAX, EQ_COL_MAX_INCLUSIVE):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)

    @staticmethod
    def _lock_variable_stepper_columns(table: QTableWidget):
        header = table.horizontalHeader()
        for column in (VAR_COL_MIN_INCLUSIVE, VAR_COL_MIN, VAR_COL_MAX, VAR_COL_MAX_INCLUSIVE, VAR_COL_VALUE):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)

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

    def _build_equation_type_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("AdvancedEquationTypePanel")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(6, 5, 6, 5)
        panel_layout.setSpacing(5)

        button_strip = QWidget()
        button_strip.setObjectName("EquationTypeButtonStrip")

        button_row = QHBoxLayout(button_strip)
        button_row.setContentsMargins(0, 0, 0, 0)
        button_row.setSpacing(7)
        self.equation_type_group = QButtonGroup(self)
        self.equation_type_group.setExclusive(True)
        self.equation_type_buttons = {}
        for index, (name, _schema) in enumerate(EQUATION_TYPE_DEFINITIONS):
            button = QPushButton(EQUATION_TYPE_BUTTON_LABELS.get(name, name))
            button.setObjectName("EquationTypeButton")
            style_name = "".join(ch for ch in name if ch.isalnum())
            button.setProperty("equationTypeName", name)
            button.setProperty("buttonStyleId", f"EquationType_{index + 1}_{style_name}")
            button.setCheckable(True)
            button.setFixedSize(100, 34)
            button.setToolTip(name)
            self.equation_type_group.addButton(button)
            self.equation_type_buttons[name] = button
            button_row.addWidget(button)
        button_row.addStretch(1)
        self.equation_type_buttons["Explicit"].setChecked(True)
        self.equation_type_group.buttonClicked.connect(lambda button: self._set_equation_type(str(button.property("equationTypeName") or button.text()), load_example=True))

        button_scroll = QScrollArea()
        button_scroll.setObjectName("EquationTypeButtonScroll")
        button_scroll.setWidgetResizable(True)
        button_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        button_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        button_scroll.setFrameShape(QFrame.Shape.NoFrame)
        button_scroll.setFixedHeight(42)
        button_scroll.setWidget(button_strip)
        panel_layout.addWidget(button_scroll)
        return panel

    def _create_graph_setting_buttons(self):
        self.engine_group = QButtonGroup(self)
        self.engine_group.setExclusive(True)
        self.btn_matplot_engine = QPushButton("MatPlot")
        self.btn_matplot_engine.setObjectName("ToolWarmButton")
        self.btn_matplot_engine.setProperty("buttonStyleId", "MatPlotEngineButton")
        self.btn_matplot_engine.setFixedSize(65, 25)
        self.btn_matplot_engine.setCheckable(True)
        self.btn_matplot_engine.setChecked(not self._pyvista_runtime_available())
        self.btn_matplot_engine.setToolTip("Use the MatPlot 3D engine")
        self.btn_matplot_engine.clicked.connect(lambda _checked=False: self._schedule_redraw())
        self.btn_pyvista_engine = QPushButton("PyVista")
        self.btn_pyvista_engine.setObjectName("ToolWarmButton")
        self.btn_pyvista_engine.setProperty("buttonStyleId", "PyVistaEngineButton")
        self.btn_pyvista_engine.setFixedSize(65, 25)
        self.btn_pyvista_engine.setCheckable(True)
        self.btn_pyvista_engine.setChecked(self._pyvista_runtime_available())
        self.btn_pyvista_engine.setToolTip("Use the academic PyVistaQt 3D engine")
        self.btn_pyvista_engine.clicked.connect(self._on_pyvista_engine_clicked)
        self.engine_group.addButton(self.btn_matplot_engine)
        self.engine_group.addButton(self.btn_pyvista_engine)

        self.btn_show_point = QPushButton("Point")
        self.btn_show_point.setObjectName("ToolWarmButton")
        self.btn_show_point.setProperty("buttonStyleId", "PointToggleButton")
        self.btn_show_point.setFixedSize(50, 25)
        self.btn_show_point.setCheckable(True)
        self.btn_show_point.setChecked(True)
        self.btn_show_point.setToolTip("Show or hide the current graph point")
        self.btn_show_point.clicked.connect(lambda _checked=False: self._schedule_redraw())

        self.btn_stl_settings = QPushButton("STL Set")
        self.btn_stl_settings.setObjectName("ToolWarmButton")
        self.btn_stl_settings.setProperty("buttonStyleId", "STLSettingsButton")
        self.btn_stl_settings.setFixedSize(62, 25)
        self.btn_stl_settings.setToolTip("Set STL thickness, watertight closing, and export resolution")
        self.btn_stl_settings.clicked.connect(self._show_stl_settings)
        self.btn_export_stl = QPushButton("STL")
        self.btn_export_stl.setObjectName("ToolWarmButton")
        self.btn_export_stl.setProperty("buttonStyleId", "STLExportButton")
        self.btn_export_stl.setFixedSize(42, 25)
        self.btn_export_stl.setToolTip("Export current equation type as STL")
        self.btn_export_stl.clicked.connect(self._export_stl)

        self.angle_group = QButtonGroup(self)
        self.angle_group.setExclusive(True)
        self.btn_angle_degree = self._make_graph_toolbar_button("D", 25, "Use degrees for trig functions", checkable=True)
        self.btn_angle_radian = self._make_graph_toolbar_button("R", 25, "Use radians for trig functions", checkable=True)
        self.btn_angle_gradian = self._make_graph_toolbar_button("G", 25, "Use gradians for trig functions", checkable=True)
        self.btn_angle_radian.setChecked(True)
        self.angle_group.addButton(self.btn_angle_degree)
        self.angle_group.addButton(self.btn_angle_radian)
        self.angle_group.addButton(self.btn_angle_gradian)
        self.angle_group.buttonClicked.connect(lambda _button: self._schedule_redraw())

        self.mode_group = QButtonGroup(self)
        self.mode_group.setExclusive(True)
        self.btn_mode_2d = self._make_graph_toolbar_button("2D", 30, "2D graph", checkable=True)
        self.btn_mode_3d = self._make_graph_toolbar_button("3D", 30, "3D graph", checkable=True)
        self.btn_mode_2d.setChecked(True)
        self.mode_group.addButton(self.btn_mode_2d)
        self.mode_group.addButton(self.btn_mode_3d)
        self.mode_group.buttonClicked.connect(lambda _button: self._set_plot_mode())

        self.btn_generate_graph = QPushButton("Generate")
        self.btn_generate_graph.setObjectName("ToolWarmButton")
        self.btn_generate_graph.setProperty("buttonStyleId", "GenerateGraphButton")
        self.btn_generate_graph.setFixedSize(78, 25)
        self.btn_generate_graph.setToolTip("Generate graph")
        self.btn_generate_graph.clicked.connect(lambda _checked=False: self._schedule_redraw())

    def _build_top_settings_toolbar(self) -> QFrame:
        toolbar = QFrame()
        toolbar.setObjectName("AdvancedTopSettingsToolbar")
        row = QHBoxLayout(toolbar)
        row.setContentsMargins(8, 5, 8, 5)
        row.setSpacing(6)
        row.addWidget(self.btn_mode_2d)
        row.addWidget(self.btn_mode_3d)
        row.addWidget(self.btn_matplot_engine)
        row.addWidget(self.btn_pyvista_engine)
        row.addSpacing(10)
        row.addWidget(self.btn_show_point)
        row.addStretch(1)
        return toolbar

    def _make_equation_button_cluster(self, object_name: str, *buttons: QPushButton) -> QFrame:
        cluster = QFrame()
        cluster.setObjectName(object_name)
        cluster.setFrameShape(QFrame.Shape.StyledPanel)
        cluster_layout = QHBoxLayout(cluster)
        cluster_layout.setContentsMargins(6, 4, 6, 4)
        cluster_layout.setSpacing(4)
        for button in buttons:
            cluster_layout.addWidget(button)
        return cluster

    def _angle_unit(self) -> str:
        if getattr(self, "btn_angle_degree", None) is not None and self.btn_angle_degree.isChecked():
            return "degree"
        if getattr(self, "btn_angle_gradian", None) is not None and self.btn_angle_gradian.isChecked():
            return "gradian"
        return "radian"

    def _build_implicit_generate_cluster(self) -> QFrame:
        cluster = QFrame()
        cluster.setObjectName("AdvancedImplicitGenerateCluster")
        cluster.setFrameShape(QFrame.Shape.StyledPanel)
        layout = QHBoxLayout(cluster)
        layout.setContentsMargins(6, 4, 6, 4)
        layout.setSpacing(4)
        precision_label = self._make_stepper_label("Prec")
        precision_label.setToolTip("Global decimal precision for numeric steppers. 0 shows integers, 1 shows one decimal.")
        self.global_precision_stepper = CompactButtonStepper(0, 12, 0)
        self.global_precision_stepper.setObjectName("AdvancedGlobalPrecision")
        self.global_precision_stepper.setFixedSize(45, 25)
        self.global_precision_stepper.setToolTip("Global decimal precision for numeric steppers")
        self.global_precision_stepper.valueChanged.connect(self._on_global_precision_changed)
        iso_label = self._make_stepper_label("Iso")
        iso_label.setToolTip("Iso is the target value in F(x,y,z)=Iso. At Iso=0, the zero level surface is drawn.")
        self._implicit_iso_precision = 1
        self.implicit_iso_spin = CompactDoubleButtonStepper(-1.0e6, 1.0e6, 0.0)
        self.implicit_iso_spin.setObjectName("AdvancedImplicitSpin")
        self.implicit_iso_spin.setDecimals(self._implicit_iso_precision)
        self.implicit_iso_spin.setSingleStep(0.1)
        self.implicit_iso_spin.setFixedSize(58, 25)
        self.implicit_iso_spin.setToolTip("Iso is the target value in F(x,y,z)=Iso. Right-click to change Iso precision.")
        self.implicit_iso_spin.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.implicit_iso_spin.customContextMenuRequested.connect(
            lambda pos: self._show_implicit_precision_menu(self.implicit_iso_spin, "iso", pos)
        )
        self.implicit_iso_spin.valueChanged.connect(lambda _value: self._schedule_redraw())

        thickness_label = self._make_stepper_label("Thick")
        thickness_label.setToolTip("Thickness draws two nearby iso surfaces around Iso: Iso - Thick/2 and Iso + Thick/2. It approximates a shell band, not transparency.")
        self._implicit_thickness_precision = 1
        self.implicit_thickness_spin = CompactDoubleButtonStepper(0.0, 1.0e6, 0.0)
        self.implicit_thickness_spin.setObjectName("AdvancedImplicitSpin")
        self.implicit_thickness_spin.setDecimals(self._implicit_thickness_precision)
        self.implicit_thickness_spin.setSingleStep(0.1)
        self.implicit_thickness_spin.setFixedSize(58, 25)
        self.implicit_thickness_spin.setToolTip("Thickness draws two nearby iso surfaces around Iso. Right-click to change Thick precision.")
        self.implicit_thickness_spin.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.implicit_thickness_spin.customContextMenuRequested.connect(
            lambda pos: self._show_implicit_precision_menu(self.implicit_thickness_spin, "thickness", pos)
        )
        self.implicit_thickness_spin.valueChanged.connect(lambda _value: self._schedule_redraw())

        self.implicit_resolution_group = QButtonGroup(self)
        self.implicit_resolution_group.setExclusive(True)
        self.implicit_resolution_buttons = {}
        for label, samples in IMPLICIT_RESOLUTION_PRESETS.items():
            button = self._make_graph_toolbar_button(label, 38, f"{samples} x {samples} x {samples} implicit grid", checkable=True)
            button.setProperty("implicitResolution", samples)
            self.implicit_resolution_group.addButton(button)
            self.implicit_resolution_buttons[label] = button
            layout.addWidget(button)
        self.implicit_resolution_buttons["Med"].setChecked(True)
        self.implicit_resolution_group.buttonClicked.connect(lambda _button: self._schedule_redraw())
        layout.insertWidget(0, precision_label)
        layout.insertWidget(1, self.global_precision_stepper)
        layout.insertWidget(2, iso_label)
        layout.insertWidget(3, self.implicit_iso_spin)
        layout.insertWidget(4, thickness_label)
        layout.insertWidget(5, self.implicit_thickness_spin)
        self._implicit_only_generate_widgets = [
            iso_label,
            self.implicit_iso_spin,
            thickness_label,
            self.implicit_thickness_spin,
            *self.implicit_resolution_buttons.values(),
        ]
        for widget in self._implicit_only_generate_widgets:
            widget.setVisible(False)
        return cluster

    def _make_stepper_label(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("AdvancedStepperLabel")
        label.setFixedHeight(25)
        label.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight)
        return label

    def _build_graph_view_cluster(self):
        self.graph_view_cluster = QWidget()
        self.graph_view_cluster.setObjectName("AdvancedGraphViewCluster")
        self.graph_view_cluster.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.graph_view_cluster.setFixedSize(70, 154)
        cluster_layout = QGridLayout(self.graph_view_cluster)
        cluster_layout.setContentsMargins(4, 4, 4, 4)
        cluster_layout.setHorizontalSpacing(5)
        cluster_layout.setVerticalSpacing(5)
        for row, pair in enumerate((
            (("F", "front", "Front view"), ("B", "back", "Back view")),
            (("T", "top", "Top view"), ("B", "bottom", "Bottom view")),
            (("R", "right", "Right side view"), ("L", "left", "Left side view")),
        )):
            for column, (label, view_key, tooltip) in enumerate(pair):
                button = self._make_graph_toolbar_button(label, 28, tooltip)
                button.clicked.connect(lambda _checked=False, key=view_key: self._set_graph_camera_view(key))
                cluster_layout.addWidget(button, row, column, Qt.AlignmentFlag.AlignCenter)
        self.btn_iso_view = self._make_graph_toolbar_button("ISO", 61, "Isometric view")
        self.btn_iso_view.clicked.connect(lambda _checked=False: self._set_graph_camera_view("iso"))
        cluster_layout.addWidget(self.btn_iso_view, 3, 0, 1, 2, Qt.AlignmentFlag.AlignCenter)
        self.btn_perspective_view = self._make_graph_toolbar_button("Pers", 61, "Toggle perspective projection", checkable=True)
        self.btn_perspective_view.setChecked(False)
        self.btn_perspective_view.toggled.connect(self._set_graph_perspective_enabled)
        cluster_layout.addWidget(self.btn_perspective_view, 4, 0, 1, 2, Qt.AlignmentFlag.AlignCenter)

    def _make_graph_toolbar_button(self, text: str, width: int, tooltip: str, *, checkable: bool = False) -> QPushButton:
        button = QPushButton(text)
        button.setObjectName("GeometryPreviewObjectButton")
        style_id = "".join(ch for ch in str(text or tooltip or "GraphButton") if ch.isalnum())
        button.setProperty("buttonStyleId", f"GraphButton_{style_id or 'Control'}")
        button.setFixedSize(width, 25)
        button.setCheckable(checkable)
        button.setAutoDefault(False)
        button.setDefault(False)
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        button.setToolTip(tooltip)
        return button

    def _plot_mode(self) -> str:
        if self._equation_type() == "Implicit":
            return "Implicit"
        return "3D" if self.btn_mode_3d.isChecked() else "2D"

    def _equation_type(self) -> str:
        for name, button in getattr(self, "equation_type_buttons", {}).items():
            if button.isChecked():
                return name
        return "Explicit"

    def _set_equation_type(self, name: str, *, schedule: bool = True, load_example: bool = False):
        if name not in getattr(self, "equation_type_buttons", {}):
            name = "Explicit"
        if load_example:
            previous_name = str(getattr(self, "_active_equation_type", "Explicit") or "Explicit")
            if previous_name != name and not bool(getattr(self, "_applying_state_payload", False)):
                self._remember_session_equation_state(previous_name)
            self._select_equation_type_button(name)
            payload = self._session_equation_states.get(name)
            if payload is None:
                payload = self._advanced_example_payload(name)
                self.status.setText(f"{name} example loaded.")
            else:
                self.status.setText(f"{name} session restored.")
            self._apply_advanced_state_payload(payload)
            self._active_equation_type = name
            return
        self._select_equation_type_button(name)
        self._active_equation_type = name
        self._sync_graph_toolbar_state()
        if schedule:
            self._schedule_redraw()

    def _select_equation_type_button(self, name: str):
        if name not in getattr(self, "equation_type_buttons", {}):
            name = "Explicit"
        self.equation_type_buttons[name].setChecked(True)

    def _remember_session_equation_state(self, name: str | None = None):
        if bool(getattr(self, "_applying_state_payload", False)):
            return
        state_name = str(name or getattr(self, "_active_equation_type", "Explicit") or "Explicit")
        if state_name not in getattr(self, "equation_type_buttons", {}):
            return
        payload = self._advanced_state_payload()
        payload["equation_type"] = state_name
        payload["plot_mode"] = "Implicit" if state_name == "Implicit" else ("3D" if self.btn_mode_3d.isChecked() else "2D")
        self._session_equation_states[state_name] = payload

    def _on_pyvista_engine_clicked(self, checked: bool):
        self._schedule_redraw()

    def _set_plot_mode(self):
        if self._equation_type() == "Implicit":
            self._set_equation_type("Explicit", schedule=False)
        self._sync_graph_toolbar_state()
        self._schedule_redraw()

    def _sync_graph_toolbar_state(self):
        mode = self._plot_mode()
        enabled = mode in {"3D", "Implicit"}
        implicit = mode == "Implicit"
        if hasattr(self, "implicit_generate_cluster"):
            self.implicit_generate_cluster.setVisible(implicit)
        if hasattr(self, "equation_variable_table"):
            self.equation_variable_title.setVisible(True)
            self.equation_variable_table.setVisible(True)
            self._sync_equation_variable_panel()
        self._sync_equation_range_columns(implicit)
        if hasattr(self, "btn_matplot_engine"):
            self.btn_matplot_engine.setEnabled(enabled and not implicit)
        if hasattr(self, "btn_pyvista_engine"):
            self.btn_pyvista_engine.setEnabled(enabled and self._pyvista_runtime_available())
            if implicit and self._pyvista_runtime_available():
                self.btn_pyvista_engine.setChecked(True)
            if not self._pyvista_runtime_available():
                self.btn_pyvista_engine.setToolTip("PyVistaQt needs a desktop graphics context. Install pyvistaqt and run with the normal Qt platform.")
                self.btn_matplot_engine.setChecked(True)

    def _sync_equation_range_columns(self, implicit: bool):
        if not hasattr(self, "equation_table"):
            return
        for column in (EQ_COL_MIN_INCLUSIVE, EQ_COL_MIN, EQ_COL_MAX, EQ_COL_MAX_INCLUSIVE):
            self.equation_table.setColumnHidden(column, bool(implicit))
        self.equation_table.setColumnHidden(EQ_COL_DOMAIN, not bool(implicit))
        for widget in getattr(self, "_implicit_only_generate_widgets", []):
            widget.setVisible(implicit)
        self._refresh_equation_control_strip_width()

    def _refresh_equation_control_strip_width(self):
        strip = getattr(self, "equation_controls_widget", None)
        if strip is None:
            return
        strip.adjustSize()
        strip.setMinimumWidth(max(1, strip.sizeHint().width()))

    @staticmethod
    def _pyvista_runtime_available() -> bool:
        if pv is None or QtInteractor is None:
            return False
        return str(os.environ.get("QT_QPA_PLATFORM") or "").strip().lower() != "offscreen"

    def _build_pyvista_widget(self) -> QWidget:
        if not self._pyvista_runtime_available():
            fallback = QFrame()
            fallback.setObjectName("AdvancedPyVistaFallback")
            fallback_layout = QVBoxLayout(fallback)
            fallback_layout.setContentsMargins(0, 0, 0, 0)
            label = QLabel("PyVistaQt needs a desktop graphics context. Use the normal app window to test this 3D engine.")
            label.setObjectName("AdvancedStatus")
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            fallback_layout.addWidget(label, 1)
            return fallback
        self.pyvista_plotter = QtInteractor(self)
        self.pyvista_plotter.set_background("white")
        return self.pyvista_plotter

    @staticmethod
    def _graph_camera_angles(view_key: str) -> tuple[float, float]:
        return {
            "front": (0, -90),
            "back": (0, 90),
            "top": (90, -90),
            "bottom": (-90, -90),
            "right": (0, 0),
            "left": (0, 180),
            "iso": (26, -55),
        }.get(str(view_key or "").strip().casefold(), (26, -55))

    def _set_graph_camera_view(self, view_key: str):
        elevation, azimuth = self._graph_camera_angles(view_key)
        self._matplot_view_elev = elevation
        self._matplot_view_azim = azimuth
        if self._equation_type() != "Implicit":
            self.btn_mode_3d.setChecked(True)
        self._apply_current_graph_camera_view()

    def _set_graph_perspective_enabled(self, enabled: bool):
        self._graph_perspective_enabled = bool(enabled)
        self._apply_current_graph_camera_view()

    def _apply_current_graph_camera_view(self):
        current = self.plot_stack.currentWidget()
        if current is self.matplot_canvas and self.matplot_figure.axes:
            axes = self.matplot_figure.axes[0]
            if hasattr(axes, "view_init"):
                axes.view_init(elev=self._matplot_view_elev, azim=self._matplot_view_azim)
                self._apply_matplot_projection(axes)
                self.matplot_canvas.draw_idle()
                return
        if current is self.pyvista_widget and self.pyvista_plotter is not None:
            self._apply_pyvista_camera()
            self.pyvista_plotter.render()
            return
        if self._plot_mode() in {"3D", "Implicit"}:
            self._redraw_plot()

    def _apply_matplot_projection(self, axes):
        if not hasattr(axes, "set_proj_type"):
            return
        projection = "persp" if self._graph_perspective_enabled else "ortho"
        try:
            axes.set_proj_type(projection)
        except Exception:
            pass

    def _set_dialog_style(self):
        self.setStyleSheet(
            """
            QDialog#AdvancedEquationDialog {
                background: #EEF1F2;
                font-family: "Segoe UI";
                font-size: 10pt;
            }
            QFrame#AdvancedStudioHeader {
                background: #314247;
                border: 1px solid #73817E;
                border-radius: 5px;
            }
            QLabel#AdvancedStudioTitle {
                color: #FFFFFF;
                font-size: 17pt;
                font-weight: 700;
            }
            QLabel#AdvancedStudioSubtitle {
                color: #D7DFDE;
                font-size: 9pt;
            }
            QPushButton#HeaderWarmButton {
                background: #596F73;
                border: 1px solid rgba(255, 255, 255, 80);
                border-radius: 5px;
                color: #FFFFFF;
                padding: 0;
            }
            QPushButton#HeaderWarmButton:hover {
                background: #657D82;
            }
            QPushButton#HeaderWarmButton[buttonStyleId="NewButton"] {
                background: #5F7F75;
                border-color: rgba(255, 255, 255, 78);
            }
            QPushButton#HeaderWarmButton[buttonStyleId="NewButton"]:hover {
                background: #6B8A81;
            }
            QPushButton#HeaderWarmButton[buttonStyleId="OpenButton"] {
                background: #5B718C;
                border-color: rgba(255, 255, 255, 78);
            }
            QPushButton#HeaderWarmButton[buttonStyleId="OpenButton"]:hover {
                background: #677E99;
            }
            QPushButton#HeaderWarmButton[buttonStyleId="SaveButton"] {
                background: #6F8059;
                border-color: rgba(255, 255, 255, 78);
            }
            QPushButton#HeaderWarmButton[buttonStyleId="SaveButton"]:hover {
                background: #7B8D64;
            }
            QPushButton#HeaderWarmButton[buttonStyleId="SaveAsButton"] {
                background: #786A8A;
                border-color: rgba(255, 255, 255, 78);
            }
            QPushButton#HeaderWarmButton[buttonStyleId="SaveAsButton"]:hover {
                background: #857697;
            }
            QPushButton#HeaderWarmButton[buttonStyleId="HeaderScienceButton"] {
                background: #E9EFEA;
                border-color: #A8B7AD;
                color: #263A32;
            }
            QPushButton#HeaderWarmButton[buttonStyleId="HeaderScienceButton"]:hover {
                background: #DDE8E1;
                border-color: #8FA395;
            }
            QPushButton#HeaderWarmButton[buttonStyleId="HeaderAboutButton"] {
                background: #EFEAE2;
                border-color: #B8AD9A;
                color: #3C342A;
            }
            QPushButton#HeaderWarmButton[buttonStyleId="HeaderAboutButton"]:hover {
                background: #E5DED2;
                border-color: #A99C86;
            }
            QPushButton#HeaderWarmButton[buttonStyleId="HeaderEnglishButton"] {
                background: #9C4E4E;
                border-color: #C89494;
                color: #FFFFFF;
            }
            QPushButton#HeaderWarmButton[buttonStyleId="HeaderEnglishButton"]:hover {
                background: #AD5D5D;
            }
            QPushButton#HeaderWarmButton[buttonStyleId="HeaderTurkishButton"] {
                background: #4E648F;
                border-color: #9AA9C5;
                color: #FFFFFF;
            }
            QPushButton#HeaderWarmButton[buttonStyleId="HeaderTurkishButton"]:hover {
                background: #5B729F;
            }
            QFrame#AdvancedEquationTypePanel {
                background: #FAFAF7;
                border: 1px solid #B8C2BF;
                border-radius: 7px;
            }
            QFrame#AdvancedTopSettingsToolbar {
                background: #FAFAF7;
                border: 1px solid #B8C2BF;
                border-radius: 7px;
            }
            QFrame#AdvancedEquationTablePanel,
            QFrame#AdvancedVariablePanel,
            QFrame#AdvancedExamplesPanel {
                background: rgba(250, 250, 247, 218);
                border: 1px solid #B8C2BF;
                border-radius: 6px;
            }
            QFrame#AdvancedEquationEditCluster,
            QFrame#AdvancedEquationAngleCluster,
            QFrame#AdvancedImplicitGenerateCluster,
            QFrame#AdvancedEquationSTLCluster,
            QFrame#AdvancedEquationGenerateCluster {
                background: rgba(250, 250, 247, 198);
                border: 1px solid #B8C2BF;
                border-radius: 6px;
            }
            QScrollArea#AdvancedLeftScroll {
                background: transparent;
                border: none;
            }
            QScrollArea#AdvancedLeftScroll > QWidget > QWidget {
                background: transparent;
            }
            QSplitter#AdvancedContentSplitter::handle {
                background: #A7B5B0;
                border-radius: 3px;
            }
            QSplitter#AdvancedContentSplitter::handle:hover {
                background: #6D7C78;
            }
            QSplitter#AdvancedRightColumnSplitter::handle,
            QSplitter#AdvancedPlotEquationSplitter::handle {
                background: #B8C2BF;
                border-radius: 3px;
            }
            QSplitter#AdvancedRightColumnSplitter::handle:hover,
            QSplitter#AdvancedPlotEquationSplitter::handle:hover {
                background: #7A8884;
            }
            QScrollArea#EquationTypeButtonScroll {
                background: transparent;
                border: none;
            }
            QScrollArea#AdvancedEquationControlScroll {
                background: transparent;
                border: none;
            }
            QScrollArea#AdvancedEquationControlScroll > QWidget > QWidget,
            QWidget#EquationTypeButtonStrip {
                background: transparent;
                border: none;
            }
            QFrame#AdvancedPanel {
                background: #FAFAF7;
                border: 1px solid #B8C2BF;
                border-radius: 7px;
            }
            QPushButton#EquationTypeButton {
                min-height: 34px;
                max-height: 34px;
                border: 1px solid #9FAEAA;
                border-radius: 5px;
                padding: 0;
                background: #EEF3F1;
                color: #1F2A2E;
                font-size: 9.5pt;
            }
            QPushButton#EquationTypeButton:hover {
                background: #E2EAE7;
                border-color: #829792;
            }
            QPushButton#EquationTypeButton[buttonStyleId="EquationType_1_Explicit"] {
                background: #6E8491;
                border-color: #526A77;
                color: #FFFFFF;
            }
            QPushButton#EquationTypeButton[buttonStyleId="EquationType_2_Implicit"] {
                background: #79728F;
                border-color: #5F5874;
                color: #FFFFFF;
            }
            QPushButton#EquationTypeButton[buttonStyleId="EquationType_3_ParametricCurve"] {
                background: #718D73;
                border-color: #58705B;
                color: #FFFFFF;
            }
            QPushButton#EquationTypeButton[buttonStyleId="EquationType_4_ParametricSurface"] {
                background: #668D89;
                border-color: #4D706C;
                color: #FFFFFF;
            }
            QPushButton#EquationTypeButton[buttonStyleId="EquationType_5_PolarCylindrical"] {
                background: #A47E58;
                border-color: #80603F;
                color: #FFFFFF;
            }
            QPushButton#EquationTypeButton[buttonStyleId="EquationType_6_Spherical"] {
                background: #8C6F89;
                border-color: #6E526B;
                color: #FFFFFF;
            }
            QPushButton#EquationTypeButton[buttonStyleId="EquationType_7_InequalityRegion"] {
                background: #9A6967;
                border-color: #78504E;
                color: #FFFFFF;
            }
            QPushButton#EquationTypeButton[buttonStyleId="EquationType_8_SystemIntersection"] {
                background: #82769E;
                border-color: #655A7C;
                color: #FFFFFF;
            }
            QPushButton#EquationTypeButton[buttonStyleId="EquationType_9_DifferentialODE"] {
                background: #678EA0;
                border-color: #4D7181;
                color: #FFFFFF;
            }
            QPushButton#EquationTypeButton:checked {
                background: #465854;
                border-color: #2E3E3A;
                color: #FFFFFF;
            }
            QPushButton#EquationTypeButton:pressed {
                background: #32413E;
            }
            QLabel#AdvancedLabel,
            QLabel#AdvancedStatus {
                color: #3D4A4E;
                font-size: 10pt;
            }
            QLabel#AdvancedStepperLabel {
                color: #3D4A4E;
                font-size: 10pt;
                padding: 0;
                margin: 0;
            }
            QPushButton#GeometryPreviewObjectButton {
                background: #EEF3F1;
                border: 1px solid #9FAEAA;
                border-radius: 5px;
                color: #1F2A2E;
                padding: 0;
                font-size: 9pt;
            }
            QPushButton#GeometryPreviewObjectButton:hover {
                background: #E2EAE7;
                border-color: #829792;
            }
            QPushButton#GeometryPreviewObjectButton:pressed {
                background: #D3DDD9;
            }
            QPushButton#GeometryPreviewObjectButton:checked {
                background: #D7E3D1;
                border-color: #6F8F72;
                color: #244329;
            }
            QPushButton#EquationDomainButton {
                background: #F1F4F2;
                border: 1px solid #9FAEAA;
                border-radius: 4px;
                color: #2E3A3D;
                padding: 0;
                font-size: 8pt;
            }
            QPushButton#EquationDomainButton:hover {
                background: #E2EAE7;
                border-color: #829792;
            }
            QPushButton#EquationDomainButton:pressed {
                background: #D3DDD9;
                border-color: #687B76;
            }
            QPushButton#EquationDomainSameButton,
            QPushButton#EquationDomainDefButton {
                background: #EEF3F1;
                border: 1px solid #9FAEAA;
                border-radius: 4px;
                color: #2E3A3D;
                padding: 0;
                font-size: 8pt;
            }
            QPushButton#EquationDomainSameButton:hover,
            QPushButton#EquationDomainDefButton:hover {
                background: #E2EAE7;
                border-color: #829792;
            }
            QPushButton#EquationDomainSameButton:checked {
                background: #D7E3D1;
                border-color: #6F8F72;
                color: #244329;
            }
            QLabel#AdvancedVariableSectionTitle {
                color: #2E3A3D;
                font-size: 9pt;
                font-weight: 700;
                padding: 1px 2px;
            }
            QFrame#AdvancedVariableSeparator {
                color: #B8C2BF;
                background: #B8C2BF;
                border: none;
                min-height: 1px;
                max-height: 1px;
            }
            QWidget#AdvancedGraphViewCluster {
                background: rgba(250, 250, 247, 198);
                border: 1px solid #B8C2BF;
                border-radius: 6px;
            }
            QWidget#AdvancedGraphViewCluster QPushButton#GeometryPreviewObjectButton {
                background: rgba(238, 243, 241, 120);
            }
            QWidget#AdvancedGraphViewCluster QPushButton#GeometryPreviewObjectButton:hover {
                background: rgba(226, 234, 231, 175);
            }
            QWidget#AdvancedGraphViewCluster QPushButton#GeometryPreviewObjectButton:pressed {
                background: rgba(211, 221, 217, 185);
            }
            QWidget#AdvancedGraphViewCluster QPushButton#GeometryPreviewObjectButton:checked {
                background: rgba(215, 227, 209, 175);
                border-color: #6F8F72;
                color: #244329;
            }
            QTableWidget#AdvancedVariableTable,
            QTableWidget#AdvancedEquationVariableTable {
                border: 1px solid #5F6F6B;
                border-radius: 5px;
                background: #FBFBF8;
                gridline-color: #A7B5B0;
                color: #1F2A2E;
                font-size: 10pt;
                padding: 0;
            }
            QTableWidget#AdvancedVariableTable::item,
            QTableWidget#AdvancedEquationVariableTable::item {
                padding: 0;
                margin: 0;
            }
            QTableWidget#AdvancedEquationTable {
                border: 1px solid #5F6F6B;
                border-radius: 5px;
                background: #FBFBF8;
                gridline-color: #A7B5B0;
                color: #1F2A2E;
                font-size: 10pt;
                padding: 0;
            }
            QTableWidget#AdvancedEquationTable::item {
                padding: 0;
                margin: 0;
            }
            QTableWidget#AdvancedEquationTable::item:selected {
                background: #E7ECEA;
                color: #1F2A2E;
            }
            QTableWidget#AdvancedEquationTable QHeaderView::section {
                background: #DFE7E4;
                border: 0;
                border-right: 1px solid #A7B5B0;
                border-bottom: 1px solid #A7B5B0;
                padding: 0;
                color: #3D4A4E;
                font-size: 10pt;
                font-weight: 600;
            }
            QTableWidget#AdvancedVariableTable QHeaderView::section,
            QTableWidget#AdvancedEquationVariableTable QHeaderView::section {
                background: #DFE7E4;
                border: 0;
                border-right: 1px solid #A7B5B0;
                border-bottom: 1px solid #A7B5B0;
                padding: 0;
                color: #3D4A4E;
                font-size: 10pt;
                font-weight: 600;
            }
            QTextEdit#AdvancedHelpBox {
                border: 1px solid #C9D2CF;
                border-radius: 5px;
                background: #FBFBF8;
                color: #3D4A4E;
                font-size: 10pt;
                padding: 4px 6px;
            }
            QSlider::groove:horizontal {
                height: 5px;
                border-radius: 2px;
                background: #C9D2CF;
            }
            QSlider::handle:horizontal {
                width: 12px;
                height: 12px;
                margin: -4px 0;
                border-radius: 5px;
                background: #6E8491;
            }
            QPushButton#ToolWarmButton {
                min-height: 25px;
                max-height: 25px;
                border: 1px solid #9FAEAA;
                border-radius: 5px;
                padding: 0;
                background: #EEF3F1;
                color: #1F2A2E;
                font-size: 9pt;
            }
            QPushButton#ToolWarmButton:hover {
                background: #E2EAE7;
                border-color: #829792;
            }
            QPushButton#ToolWarmButton:pressed {
                background: #D3DDD9;
            }
            """
        )

    def _add_variable_row(
        self,
        name: str,
        minimum: float,
        maximum: float,
        current: float,
        min_inclusive: bool = True,
        max_inclusive: bool = True,
        precision: int | None = None,
    ):
        row = self.variable_table.rowCount()
        self.variable_table.insertRow(row)
        item = QTableWidgetItem(name)
        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        self.variable_table.setItem(row, VAR_COL_NAME, item)
        self._set_table_row_precision(self.variable_table, row, precision)
        self.variable_table.setItem(row, VAR_COL_MIN_INCLUSIVE, self._make_equation_bound_item(min_inclusive, lower=True))
        self.variable_table.setCellWidget(row, VAR_COL_MIN, self._make_spin(minimum, partial(self._on_range_changed, row)))
        self.variable_table.setCellWidget(row, VAR_COL_MAX, self._make_spin(maximum, partial(self._on_range_changed, row)))
        self.variable_table.setItem(row, VAR_COL_MAX_INCLUSIVE, self._make_equation_bound_item(max_inclusive, lower=False))
        self.variable_table.setCellWidget(row, VAR_COL_VALUE, self._make_spin(current, partial(self._on_current_changed, row)))
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(0, SLIDER_STEPS)
        slider.setTracking(False)
        slider.sliderMoved.connect(partial(self._on_slider_moved, row))
        slider.valueChanged.connect(partial(self._on_slider_changed, row))
        self.variable_table.setCellWidget(row, VAR_COL_SLIDER, slider)
        self.variable_table.setRowHeight(row, ADVANCED_STEPPER_HEIGHT)
        self._sync_slider_from_current(row)
        self._apply_precision_to_variable_row(row)
        self._schedule_redraw()

    def _add_equation_row(self, label: str, expression: str):
        row = self.equation_table.rowCount()
        self.equation_table.insertRow(row)
        minimum_spin = self._make_equation_range_spin(-10.0, partial(self._on_equation_range_changed, row))
        maximum_spin = self._make_equation_range_spin(10.0, partial(self._on_equation_range_changed, row))
        minimum_inclusive_item = self._make_equation_bound_item(True, lower=True)
        maximum_inclusive_item = self._make_equation_bound_item(True, lower=False)
        color = self._color_to_rgba_text(self._default_equation_color(row))
        domain_button = QPushButton("Set")
        domain_button.setObjectName("EquationDomainButton")
        domain_button.setProperty("buttonStyleId", "EquationDomainButton")
        domain_button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        domain_button.setToolTip("Set x/y/z Min-Max domain for this implicit equation")
        domain_button.clicked.connect(lambda _checked=False, selected_row=row: self._show_equation_domain_dialog(selected_row))
        name_item = QTableWidgetItem(str(label or f"F(x{row})"))
        name_item.setData(EQ_ROLE_COLOR, color)
        name_item.setData(EQ_ROLE_VISIBLE, True)
        name_item.setData(EQ_ROLE_DOMAIN, self._shared_domain_for_new_equation())
        name_item.setData(EQ_ROLE_PRECISION, None)
        name_item.setData(EQ_ROLE_STL_ROLE, "auto")
        name_item.setToolTip("Right-click this row for color and active/passive settings")
        name_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        expression_item = QTableWidgetItem(str(expression or "0"))
        expression_item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.equation_table.setItem(row, EQ_COL_MIN_INCLUSIVE, minimum_inclusive_item)
        self.equation_table.setCellWidget(row, EQ_COL_MIN, minimum_spin)
        self.equation_table.setCellWidget(row, EQ_COL_MAX, maximum_spin)
        self.equation_table.setItem(row, EQ_COL_MAX_INCLUSIVE, maximum_inclusive_item)
        self.equation_table.setCellWidget(row, EQ_COL_DOMAIN, domain_button)
        self.equation_table.setItem(row, EQ_COL_NAME, name_item)
        self.equation_table.setItem(row, EQ_COL_EXPRESSION, expression_item)
        self._set_equation_domain(row, self._equation_domain(row))
        self._apply_precision_to_equation_row(row)
        self._apply_equation_row_color(row, color)
        self.equation_table.setRowHeight(row, 25)
        self.equation_table.setCurrentCell(row, EQ_COL_EXPRESSION)
        return row

    def _add_next_equation_row(self):
        self._add_equation_row("F(x)", "0")
        self._schedule_redraw()

    def _remove_selected_equation(self):
        if self.equation_table.rowCount() <= 1:
            return
        row = self.equation_table.currentRow()
        if row < 0:
            row = self.equation_table.rowCount() - 1
        self.equation_table.removeRow(row)
        self._schedule_redraw()

    def _on_equation_item_changed(self, item: QTableWidgetItem):
        if item.column() == EQ_COL_NAME and not item.text().strip():
            item.setText(f"F(x{item.row()})")
            return
        if item.column() in (EQ_COL_NAME, EQ_COL_EXPRESSION):
            self._sync_equation_variable_panel()
        self._schedule_redraw()

    def _on_equation_item_clicked(self, item: QTableWidgetItem):
        if item.column() in (EQ_COL_MIN_INCLUSIVE, EQ_COL_MAX_INCLUSIVE):
            self._toggle_equation_bound_item(item)
            self._schedule_redraw()
            return
        return

    def _show_equation_context_menu(self, pos):
        item = self.equation_table.itemAt(pos)
        index = self.equation_table.indexAt(pos)
        if item is None and not index.isValid():
            return
        row = item.row() if item is not None else index.row()
        column = item.column() if item is not None else index.column()
        self.equation_table.setCurrentCell(row, column)
        menu = QMenu(self.equation_table)
        visible_action = menu.addAction("Set passive" if self._equation_visible(row) else "Set active")
        visible_action.triggered.connect(lambda _checked=False, selected_row=row: self._set_equation_row_visible(selected_row, not self._equation_visible(selected_row)))
        menu.addSeparator()
        color_action = menu.addAction("Color...")
        color_action.triggered.connect(lambda _checked=False, selected_row=row: self._choose_equation_row_color(selected_row))
        precision_menu = menu.addMenu("Precision")
        current_precision = self._table_row_precision(self.equation_table, row)
        global_action = precision_menu.addAction(f"Use global precision ({self._global_precision()})")
        global_action.setCheckable(True)
        global_action.setChecked(current_precision is None)
        global_action.triggered.connect(lambda _checked=False, selected_row=row: self._set_table_row_precision(self.equation_table, selected_row, None))
        precision_menu.addSeparator()
        for decimals in range(0, 7):
            action = precision_menu.addAction(f"Precision {decimals}")
            action.setCheckable(True)
            action.setChecked(current_precision == decimals)
            action.triggered.connect(lambda _checked=False, value=decimals, selected_row=row: self._set_table_row_precision(self.equation_table, selected_row, value))
        stl_role_menu = menu.addMenu("STL Role")
        current_stl_role = self._equation_stl_role(row)
        for role, text in (("auto", "Auto"), ("lower", "Lower"), ("upper", "Upper")):
            action = stl_role_menu.addAction(text)
            action.setCheckable(True)
            action.setChecked(current_stl_role == role)
            action.triggered.connect(lambda _checked=False, selected_role=role, selected_row=row: self._set_equation_stl_role(selected_row, selected_role))
        menu.exec(self.equation_table.viewport().mapToGlobal(pos))

    def _choose_equation_row_color(self, row: int):
        dialog = EquationColorDialog(self._equation_qcolor(row), self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        color = self._color_to_rgba_text(dialog.selected_color())
        if dialog.apply_to_all():
            for row in range(self.equation_table.rowCount()):
                name_item = self.equation_table.item(row, EQ_COL_NAME)
                if name_item is not None:
                    name_item.setData(EQ_ROLE_COLOR, color)
                self._apply_equation_row_color(row, color)
        else:
            name_item = self.equation_table.item(row, EQ_COL_NAME)
            if name_item is not None:
                name_item.setData(EQ_ROLE_COLOR, color)
            self._apply_equation_row_color(row, color)
        self._schedule_redraw()

    def _show_equation_domain_dialog(self, row: int):
        default_domain = self._default_equation_domain()
        dialog = EquationDomainDialog(
            self._domain_with_shared_defaults(self._equation_domain(row) or default_domain),
            self._global_precision(),
            self,
            default_domain=default_domain,
            same_axes=set(self._shared_domain_axes),
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        domain = dialog.selected_domain()
        self._set_equation_domain(row, domain)
        self._set_shared_domain_axes(dialog.same_axes(), domain)
        self._sync_equation_variable_panel()
        self._schedule_redraw()

    def _set_equation_domain(self, row: int, domain: dict | None):
        clean_domain = self._clean_equation_domain(domain)
        name_item = self.equation_table.item(row, EQ_COL_NAME)
        if name_item is not None:
            name_item.setData(EQ_ROLE_DOMAIN, clean_domain)
        button = self.equation_table.cellWidget(row, EQ_COL_DOMAIN)
        if isinstance(button, QPushButton):
            button.setText("Set")
            button.setToolTip(self._equation_domain_tooltip(clean_domain))

    def _default_equation_domain(self) -> dict:
        defaults: dict[str, dict[str, float]] = {}
        for row in range(self.variable_table.rowCount()):
            axis = self._variable_name_at(row).strip()
            if not axis.isidentifier() or axis in defaults:
                continue
            minimum, maximum, _current = self._row_values(row)
            if minimum > maximum:
                minimum, maximum = maximum, minimum
            defaults[axis] = {
                "min": float(minimum),
                "max": float(maximum),
                "current": float(_current),
                "min_inclusive": self._variable_bound_inclusive(row, VAR_COL_MIN_INCLUSIVE),
                "max_inclusive": self._variable_bound_inclusive(row, VAR_COL_MAX_INCLUSIVE),
            }
        for axis in ("x", "y", "z"):
            defaults.setdefault(axis, {"min": -10.0, "max": 10.0, "current": 0.0, "min_inclusive": True, "max_inclusive": True})
        return defaults

    def _domain_with_shared_defaults(self, domain: dict | None) -> dict:
        clean_domain = self._clean_equation_domain(domain)
        for axis in self._shared_domain_axes:
            shared_axis = self._shared_equation_domains.get(axis)
            if isinstance(shared_axis, dict):
                clean_domain[axis] = dict(shared_axis)
        return clean_domain

    def _shared_domain_for_new_equation(self) -> dict:
        domain: dict[str, dict[str, float]] = {}
        for axis in self._shared_domain_axes:
            shared_axis = self._shared_equation_domains.get(axis)
            if isinstance(shared_axis, dict):
                domain[axis] = dict(shared_axis)
        return domain

    def _set_shared_domain_axes(self, axes: set[str], source_domain: dict):
        clean_source = self._clean_equation_domain(source_domain)
        default_domain = self._default_equation_domain()
        self._shared_domain_axes = {axis for axis in axes if axis in {"x", "y", "z"}}
        for axis in tuple(self._shared_equation_domains):
            if axis not in self._shared_domain_axes:
                self._shared_equation_domains.pop(axis, None)
        for axis in self._shared_domain_axes:
            axis_domain = clean_source.get(axis) or default_domain.get(axis) or {}
            if axis_domain:
                self._shared_equation_domains[axis] = dict(axis_domain)
        self._apply_shared_domains_to_equations()

    def _apply_shared_domains_to_equations(self):
        if not getattr(self, "_shared_domain_axes", set()):
            return
        for row in range(self.equation_table.rowCount()):
            domain = self._equation_domain(row)
            for axis in self._shared_domain_axes:
                shared_axis = self._shared_equation_domains.get(axis)
                if isinstance(shared_axis, dict):
                    domain[axis] = dict(shared_axis)
            self._set_equation_domain(row, domain)

    @staticmethod
    def _clean_equation_domain(domain: dict | None) -> dict:
        clean: dict[str, dict[str, float]] = {}
        if not isinstance(domain, dict):
            return clean
        for axis in domain:
            axis = str(axis or "").strip()
            if not axis.isidentifier() or axis.startswith("_"):
                continue
            raw_axis = domain.get(axis)
            if not isinstance(raw_axis, dict):
                continue
            axis_domain: dict[str, float] = {}
            for side in ("min", "max", "current"):
                try:
                    value = raw_axis.get(side)
                    if value is not None and str(value).strip() != "":
                        axis_domain[side] = float(value)
                except (TypeError, ValueError):
                    continue
            for side in ("min_inclusive", "max_inclusive"):
                if side in raw_axis:
                    axis_domain[side] = bool(raw_axis.get(side))
            if "precision" in raw_axis:
                try:
                    axis_domain["precision"] = max(0, min(12, int(raw_axis.get("precision"))))
                except (TypeError, ValueError):
                    pass
            if "min" in axis_domain and "max" in axis_domain and axis_domain["min"] > axis_domain["max"]:
                axis_domain["min"], axis_domain["max"] = axis_domain["max"], axis_domain["min"]
            if axis_domain:
                clean[axis] = axis_domain
        return clean

    @staticmethod
    def _equation_domain_tooltip(domain: dict) -> str:
        def _format_limit(value) -> str:
            if isinstance(value, (float, int)):
                return f"{float(value):.12g}"
            return str(value)

        if not domain:
            return "Domain is unrestricted. Click to set variable Min-Max limits."
        parts = []
        for axis in sorted(domain):
            axis_domain = domain.get(axis) or {}
            if axis_domain:
                minimum = axis_domain.get("min", "-inf")
                maximum = axis_domain.get("max", "+inf")
                parts.append(f"{axis}: {_format_limit(minimum)}..{_format_limit(maximum)}")
        return "Domain: " + ", ".join(parts)

    def _equation_domain(self, row: int) -> dict:
        item = self.equation_table.item(row, EQ_COL_NAME)
        return self._clean_equation_domain(item.data(EQ_ROLE_DOMAIN) if item is not None else {})

    def _apply_equation_row_color(self, row: int, color: str):
        accent = self._color_from_text(color, row)
        accent_opaque = QColor(accent)
        accent_opaque.setAlpha(255)
        row_background = QColor(accent)
        row_background.setAlpha(max(0, min(255, accent.alpha())))
        plain_background = QColor("#FFFFFF" if row % 2 == 0 else "#F8FAFC")
        row_fill = self._blend_table_color(row_background, plain_background)
        for column in range(self.equation_table.columnCount()):
            item = self.equation_table.item(row, column)
            if item is None:
                continue
            background = row_fill if column in EQ_COLORED_COLUMNS else plain_background
            item.setBackground(QBrush(background))
            item.setForeground(QBrush(QColor("#111827")))
        for column in (EQ_COL_MIN_INCLUSIVE, EQ_COL_MAX_INCLUSIVE):
            item = self.equation_table.item(row, column)
            if item is not None:
                item.setForeground(QBrush(accent_opaque))
                font = item.font()
                font.setBold(True)
                item.setFont(font)
        if not self._equation_visible(row):
            for column in EQ_COLORED_COLUMNS:
                item = self.equation_table.item(row, column)
                if item is not None:
                    item.setForeground(QBrush(QColor("#94A3B8")))
        if hasattr(self, "equation_variable_table") and row == self._current_equation_row():
            self._apply_selected_equation_variable_table_color(row)

    def _apply_selected_equation_variable_table_color(self, row: int):
        if not hasattr(self, "equation_variable_table"):
            return
        if row < 0:
            row = 0
        accent = self._equation_qcolor(row)
        accent.setAlpha(max(70, min(150, accent.alpha())))
        body = self._blend_table_color(accent, QColor("#FBFBF8"))
        header = self._blend_table_color(accent, QColor("#DFE7E4"))
        grid = self._blend_table_color(accent, QColor("#A7B5B0"))
        body_name = body.name()
        header_name = header.name()
        grid_name = grid.name()
        self.equation_variable_table.setStyleSheet(
            f"""
            QTableWidget#AdvancedEquationVariableTable {{
                border: 1px solid #5F6F6B;
                border-radius: 5px;
                background: {body_name};
                gridline-color: {grid_name};
                color: #1F2A2E;
                font-size: 10pt;
                padding: 0;
            }}
            QTableWidget#AdvancedEquationVariableTable::item {{
                background: {body_name};
                padding: 0;
                margin: 0;
            }}
            QTableWidget#AdvancedEquationVariableTable QHeaderView::section {{
                background: {header_name};
                border: 0;
                border-right: 1px solid {grid_name};
                border-bottom: 1px solid {grid_name};
                padding: 0;
                color: #25312F;
                font-size: 10pt;
                font-weight: 600;
            }}
            """
        )
        self.equation_variable_title.setStyleSheet(f"color: {self._equation_plot_qcolor(row).name()};")
        for variable_row in range(self.equation_variable_table.rowCount()):
            for column in range(self.equation_variable_table.columnCount()):
                item = self.equation_variable_table.item(variable_row, column)
                if item is not None:
                    item.setBackground(QBrush(body))
                    item.setForeground(QBrush(QColor("#111827")))

    @staticmethod
    def _make_equation_bound_item(inclusive: bool, *, lower: bool) -> QTableWidgetItem:
        item = QTableWidgetItem()
        item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        item.setToolTip("Click to include or exclude this range limit")
        AdvancedEquationDialog._set_equation_bound_item_state(item, inclusive, lower=lower)
        return item

    @staticmethod
    def _set_equation_bound_item_state(item: QTableWidgetItem, inclusive: bool, *, lower: bool):
        item.setData(Qt.ItemDataRole.UserRole, bool(inclusive))
        if lower:
            item.setText("[" if inclusive else "(")
        else:
            item.setText("]" if inclusive else ")")

    def _toggle_equation_bound_item(self, item: QTableWidgetItem):
        lower = item.column() == EQ_COL_MIN_INCLUSIVE
        self._set_equation_bound_item_state(item, not bool(item.data(Qt.ItemDataRole.UserRole)), lower=lower)

    def _toggle_variable_bound_item(self, item: QTableWidgetItem):
        lower = item.column() == VAR_COL_MIN_INCLUSIVE
        self._set_equation_bound_item_state(item, not bool(item.data(Qt.ItemDataRole.UserRole)), lower=lower)

    def _set_equation_row_visible(self, row: int, visible: bool):
        name_item = self.equation_table.item(row, EQ_COL_NAME)
        if name_item is not None:
            name_item.setData(EQ_ROLE_VISIBLE, bool(visible))
            font = name_item.font()
            font.setStrikeOut(not bool(visible))
            name_item.setFont(font)
            self._apply_equation_row_color(row, self._equation_color(row))
        self._schedule_redraw()

    def _equation_stl_role(self, row: int) -> str:
        item = self.equation_table.item(row, EQ_COL_NAME)
        value = str(item.data(EQ_ROLE_STL_ROLE) if item is not None else "auto").strip().lower()
        return value if value in {"auto", "lower", "upper"} else "auto"

    def _set_equation_stl_role(self, row: int, role: str):
        item = self.equation_table.item(row, EQ_COL_NAME)
        if item is None:
            return
        clean_role = str(role or "auto").strip().lower()
        if clean_role not in {"auto", "lower", "upper"}:
            clean_role = "auto"
        item.setData(EQ_ROLE_STL_ROLE, clean_role)
        label = "Auto" if clean_role == "auto" else clean_role.title()
        item.setToolTip(f"STL Role: {label}. Right-click this row for color, active/passive, precision, and STL role settings.")
        self.status.setText(f"STL role set to {label}.")

    def _equation_entries(self) -> list[tuple[str, str]]:
        entries = []
        for row in range(self.equation_table.rowCount()):
            label_item = self.equation_table.item(row, EQ_COL_NAME)
            expression_item = self.equation_table.item(row, EQ_COL_EXPRESSION)
            label = str(label_item.text() if label_item is not None else f"F(x{row})").strip() or f"F(x{row})"
            expression = str(expression_item.text() if expression_item is not None else "").strip()
            if expression:
                entries.append((label, expression))
        if not entries:
            raise ValueError("Add at least one equation.")
        return entries

    def _visible_equation_rows(self) -> list[tuple[int, str, str]]:
        entries = []
        for row in range(self.equation_table.rowCount()):
            if not self._equation_visible(row):
                continue
            label_item = self.equation_table.item(row, EQ_COL_NAME)
            expression_item = self.equation_table.item(row, EQ_COL_EXPRESSION)
            label = str(label_item.text() if label_item is not None else f"F(x{row})").strip() or f"F(x{row})"
            expression = str(expression_item.text() if expression_item is not None else "").strip()
            if expression:
                entries.append((row, label, expression))
        return entries

    def _equation_visible(self, row: int) -> bool:
        item = self.equation_table.item(row, EQ_COL_NAME)
        if item is None:
            return True
        value = item.data(EQ_ROLE_VISIBLE)
        return True if value is None else bool(value)

    @staticmethod
    def _color_to_rgba_text(color: QColor) -> str:
        return f"#{color.red():02X}{color.green():02X}{color.blue():02X}{color.alpha():02X}"

    @staticmethod
    def _default_equation_color(row: int) -> QColor:
        color = QColor(ADVANCED_EQUATION_COLORS[row % len(ADVANCED_EQUATION_COLORS)])
        color.setAlpha(ADVANCED_COLOR_ALPHA)
        return color

    def _color_from_text(self, value: str, row: int) -> QColor:
        text = str(value or "").strip()
        if len(text) == 9 and text.startswith("#"):
            try:
                color = QColor(int(text[1:3], 16), int(text[3:5], 16), int(text[5:7], 16), int(text[7:9], 16))
                if color.isValid():
                    return color
            except ValueError:
                pass
        color = QColor(text)
        if color.isValid():
            color.setAlpha(ADVANCED_COLOR_ALPHA if color.alpha() >= 255 else color.alpha())
            return color
        return self._default_equation_color(row)

    def _equation_qcolor(self, row: int) -> QColor:
        item = self.equation_table.item(row, EQ_COL_NAME)
        return self._color_from_text(str(item.data(EQ_ROLE_COLOR) if item is not None else ""), row)

    def _equation_color(self, row: int) -> str:
        return self._color_to_rgba_text(self._equation_qcolor(row))

    def _equation_rgb_color(self, row: int) -> str:
        return self._equation_plot_qcolor(row).name()

    def _equation_plot_qcolor(self, row: int) -> QColor:
        color = QColor(self._equation_qcolor(row))
        color.setAlpha(255)
        return color

    def _equation_matplotlib_rgba(self, row: int) -> tuple[float, float, float, float]:
        color = self._equation_plot_qcolor(row)
        return (color.redF(), color.greenF(), color.blueF(), color.alphaF())

    @staticmethod
    def _blend_table_color(color: QColor, base: QColor) -> QColor:
        alpha = max(0.0, min(1.0, color.alphaF()))
        blended = QColor(
            round(color.red() * alpha + base.red() * (1.0 - alpha)),
            round(color.green() * alpha + base.green() * (1.0 - alpha)),
            round(color.blue() * alpha + base.blue() * (1.0 - alpha)),
        )
        blended.setAlpha(255)
        return blended

    def _equation_range_spin_at(self, row: int, column: int) -> CompactDoubleButtonStepper | None:
        widget = self.equation_table.cellWidget(row, column)
        return widget if isinstance(widget, CompactDoubleButtonStepper) else None

    def _equation_range(self, row: int) -> tuple[float, float]:
        minimum_spin = self._equation_range_spin_at(row, EQ_COL_MIN)
        maximum_spin = self._equation_range_spin_at(row, EQ_COL_MAX)
        minimum = float(minimum_spin.value()) if minimum_spin is not None else -10.0
        maximum = float(maximum_spin.value()) if maximum_spin is not None else 10.0
        return (minimum, maximum) if minimum <= maximum else (maximum, minimum)

    def _equation_bound_inclusive(self, row: int, column: int) -> bool:
        item = self.equation_table.item(row, column)
        return item is None or bool(item.data(Qt.ItemDataRole.UserRole))

    def _equation_range_text(self, row: int) -> str:
        minimum, maximum = self._equation_range(row)
        lower = "[" if self._equation_bound_inclusive(row, EQ_COL_MIN_INCLUSIVE) else "("
        upper = "]" if self._equation_bound_inclusive(row, EQ_COL_MAX_INCLUSIVE) else ")"
        return f"F={lower}{minimum:.4g},{maximum:.4g}{upper}"

    def _equation_range_mask(self, row: int, values) -> np.ndarray:
        minimum, maximum = self._equation_range(row)
        value_array = np.asarray(values, dtype=float)
        lower_mask = value_array >= minimum if self._equation_bound_inclusive(row, EQ_COL_MIN_INCLUSIVE) else value_array > minimum
        upper_mask = value_array <= maximum if self._equation_bound_inclusive(row, EQ_COL_MAX_INCLUSIVE) else value_array < maximum
        return np.isfinite(value_array) & lower_mask & upper_mask

    def _on_global_precision_changed(self, value: int):
        self._apply_precision_to_all_numeric_rows()
        self._schedule_redraw()

    def _show_precision_row_menu(self, table: QTableWidget, position):
        row = table.rowAt(position.y())
        if row < 0:
            return
        menu = QMenu(self)
        current = self._table_row_precision(table, row)
        global_action = menu.addAction(f"Use global precision ({self._global_precision()})")
        global_action.setCheckable(True)
        global_action.setChecked(current is None)
        global_action.triggered.connect(lambda _checked=False, target=table, selected=row: self._set_table_row_precision(target, selected, None))
        menu.addSeparator()
        for decimals in range(0, 7):
            action = menu.addAction(f"Precision {decimals}")
            action.setCheckable(True)
            action.setChecked(current == decimals)
            action.triggered.connect(lambda _checked=False, value=decimals, target=table, selected=row: self._set_table_row_precision(target, selected, value))
        menu.exec(table.viewport().mapToGlobal(position))

    def _show_implicit_precision_menu(self, spin: CompactDoubleButtonStepper, field: str, position):
        menu = QMenu(self)
        current = self._implicit_field_precision(field)
        for decimals in range(0, 7):
            action = menu.addAction(f"Precision {decimals}")
            action.setCheckable(True)
            action.setChecked(decimals == current)
            action.triggered.connect(lambda _checked=False, value=decimals, name=field: self._set_implicit_field_precision(name, value))
        menu.exec(spin.mapToGlobal(position))

    def _implicit_field_precision(self, field: str) -> int:
        if field == "iso":
            return max(0, min(12, int(getattr(self, "_implicit_iso_precision", 1))))
        if field == "thickness":
            return max(0, min(12, int(getattr(self, "_implicit_thickness_precision", 1))))
        return 1

    def _set_implicit_field_precision(self, field: str, decimals: int):
        decimals = max(0, min(12, int(decimals)))
        if field == "iso":
            self._implicit_iso_precision = decimals
            spin = getattr(self, "implicit_iso_spin", None)
        elif field == "thickness":
            self._implicit_thickness_precision = decimals
            spin = getattr(self, "implicit_thickness_spin", None)
        else:
            return
        if isinstance(spin, CompactDoubleButtonStepper):
            spin.setDecimals(decimals)
            spin.setSingleStep(10 ** (-decimals) if decimals else 1.0)
        self._schedule_redraw()

    def _set_table_row_precision(self, table: QTableWidget, row: int, precision: int | None):
        if row < 0:
            return
        clean_precision = None if precision is None else max(0, min(12, int(precision)))
        if table is self.equation_table:
            item = table.item(row, EQ_COL_NAME)
            if item is not None:
                item.setData(EQ_ROLE_PRECISION, clean_precision)
            self._apply_precision_to_equation_row(row)
        elif table is self.variable_table:
            item = table.item(row, VAR_COL_NAME)
            if item is not None:
                item.setData(VAR_ROLE_PRECISION, clean_precision)
            self._apply_precision_to_variable_row(row)
        elif table is self.equation_variable_table:
            item = table.item(row, VAR_COL_NAME)
            if item is not None:
                item.setData(VAR_ROLE_PRECISION, clean_precision)
            self._apply_precision_to_equation_variable_row(row)
            self._save_equation_variable_panel_to_domain()
        self._schedule_redraw()

    def _table_row_precision(self, table: QTableWidget, row: int) -> int | None:
        if row < 0:
            return None
        if table is self.equation_table:
            item = table.item(row, EQ_COL_NAME)
            value = item.data(EQ_ROLE_PRECISION) if item is not None else None
        else:
            item = table.item(row, VAR_COL_NAME)
            value = item.data(VAR_ROLE_PRECISION) if item is not None else None
        if value is None or value == "":
            return None
        try:
            return max(0, min(12, int(value)))
        except (TypeError, ValueError):
            return None

    def _effective_table_row_precision(self, table: QTableWidget, row: int) -> int:
        override = self._table_row_precision(table, row)
        return self._global_precision() if override is None else override

    @staticmethod
    def _apply_precision_to_spin(spin: CompactDoubleButtonStepper | None, decimals: int):
        if not isinstance(spin, CompactDoubleButtonStepper):
            return
        decimals = max(0, min(12, int(decimals)))
        spin.setDecimals(decimals)
        spin.setSingleStep(10 ** (-decimals) if decimals else 1.0)

    def _apply_precision_to_equation_row(self, row: int):
        decimals = self._effective_table_row_precision(self.equation_table, row)
        for column in (EQ_COL_MIN, EQ_COL_MAX):
            self._apply_precision_to_spin(self._equation_range_spin_at(row, column), decimals)

    def _apply_precision_to_variable_row(self, row: int):
        decimals = self._effective_table_row_precision(self.variable_table, row)
        for column in (VAR_COL_MIN, VAR_COL_MAX, VAR_COL_VALUE):
            self._apply_precision_to_spin(self._spin_at(row, column), decimals)

    def _apply_precision_to_equation_variable_row(self, row: int):
        decimals = self._effective_table_row_precision(self.equation_variable_table, row)
        for column in (VAR_COL_MIN, VAR_COL_MAX, VAR_COL_VALUE):
            self._apply_precision_to_spin(self._equation_variable_spin_at(row, column), decimals)

    def _apply_precision_to_all_numeric_rows(self):
        if hasattr(self, "equation_table"):
            for row in range(self.equation_table.rowCount()):
                self._apply_precision_to_equation_row(row)
        if hasattr(self, "variable_table"):
            for row in range(self.variable_table.rowCount()):
                self._apply_precision_to_variable_row(row)
        if hasattr(self, "equation_variable_table"):
            for row in range(self.equation_variable_table.rowCount()):
                self._apply_precision_to_equation_variable_row(row)

    def _on_equation_range_changed(self, row: int, _value: float):
        self._schedule_redraw()

    def _equation_aliases(self, entries: list[tuple[str, str]]) -> set[str]:
        return {symbol for symbol in (advanced_equation_symbol(label) for label, _expression in entries) if symbol}

    @staticmethod
    def _advanced_state_path() -> Path:
        return Path(__file__).resolve().parents[1] / "advanced_equation_settings.json"

    def _advanced_state_payload(self) -> dict:
        equations = []
        for row in range(self.equation_table.rowCount()):
            label_item = self.equation_table.item(row, EQ_COL_NAME)
            expression_item = self.equation_table.item(row, EQ_COL_EXPRESSION)
            range_minimum, range_maximum = self._equation_range(row)
            equations.append(
                {
                    "label": str(label_item.text() if label_item is not None else "F(x)").strip() or "F(x)",
                    "expression": str(expression_item.text() if expression_item is not None else "0").strip() or "0",
                    "range_min": range_minimum,
                    "range_max": range_maximum,
                    "range_min_inclusive": self._equation_bound_inclusive(row, EQ_COL_MIN_INCLUSIVE),
                    "range_max_inclusive": self._equation_bound_inclusive(row, EQ_COL_MAX_INCLUSIVE),
                    "color": self._equation_color(row),
                    "visible": self._equation_visible(row),
                    "precision": self._table_row_precision(self.equation_table, row),
                    "stl_role": self._equation_stl_role(row),
                    "domain": self._equation_domain(row),
                }
            )
        variables = []
        for row in range(self.variable_table.rowCount()):
            name_item = self.variable_table.item(row, VAR_COL_NAME)
            minimum, maximum, current = self._row_values(row)
            variables.append(
                {
                    "name": str(name_item.text() if name_item is not None else f"x{row}").strip() or f"x{row}",
                    "minimum": minimum,
                    "maximum": maximum,
                    "min_inclusive": self._variable_bound_inclusive(row, VAR_COL_MIN_INCLUSIVE),
                    "max_inclusive": self._variable_bound_inclusive(row, VAR_COL_MAX_INCLUSIVE),
                    "current": current,
                    "precision": self._table_row_precision(self.variable_table, row),
                }
            )
        return {
            "version": ADVANCED_STATE_VERSION,
            "equations": equations,
            "variables": variables,
            "angle_unit": self._angle_unit(),
            "equation_type": self._equation_type(),
            "plot_mode": self._plot_mode(),
            "plot_engine": "pyvista" if self.btn_pyvista_engine.isChecked() else "matplot",
            "show_point": self._show_graph_point(),
            "precision": self._global_precision(),
            "shared_domain": {
                "axes": sorted(self._shared_domain_axes),
                "domain": self._shared_domain_for_new_equation(),
            },
            "stl": {
                "thickness": float(self._stl_thickness),
                "watertight": bool(self._stl_watertight),
                "resolution": int(self._stl_resolution),
                "fill_between": bool(self._stl_fill_between),
            },
            "implicit": {
                "iso": float(self.implicit_iso_spin.value()),
                "thickness": float(self.implicit_thickness_spin.value()),
                "iso_precision": self._implicit_field_precision("iso"),
                "thickness_precision": self._implicit_field_precision("thickness"),
                "resolution": self._implicit_resolution(),
            },
            "camera": {
                "elev": float(self._matplot_view_elev),
                "azim": float(self._matplot_view_azim),
                "perspective": bool(self._graph_perspective_enabled),
            },
        }

    def _advanced_setup_payload(self) -> dict:
        active_name = self._equation_type()
        states: dict[str, dict] = {}
        for name in getattr(self, "equation_type_buttons", {}):
            if name == active_name:
                payload = self._advanced_state_payload()
                payload["equation_type"] = name
                payload["plot_mode"] = "Implicit" if name == "Implicit" else ("3D" if self.btn_mode_3d.isChecked() else "2D")
            else:
                payload = self._session_equation_states.get(name)
                if payload is None:
                    payload = self._advanced_example_payload(name)
            states[name] = dict(payload)
        setup = dict(states.get(active_name) or self._advanced_state_payload())
        setup["equation_type"] = active_name
        setup["equation_states"] = states
        return setup

    def _write_advanced_state_to_path(self, path: Path):
        try:
            path.write_text(json.dumps(self._advanced_setup_payload(), ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as exc:
            self.status.setText(f"Advanced save failed: {exc}")
            return False
        return True

    def _save_advanced_state(self):
        path = self._advanced_state_path()
        if not self._write_advanced_state_to_path(path):
            return
        self.status.setText(f"Advanced saved separately: {path.name}")

    def _save_advanced_state_as(self):
        default_path = self._advanced_state_path()
        selected, _filter = QFileDialog.getSaveFileName(
            self,
            "Save Advanced Setup As",
            str(default_path),
            "Advanced setup (*.json);;All files (*)",
        )
        if not selected:
            return
        path = Path(selected)
        if path.suffix == "":
            path = path.with_suffix(".json")
        if not self._write_advanced_state_to_path(path):
            return
        self.status.setText(f"Advanced saved as: {path.name}")

    def _open_advanced_state(self):
        selected, _filter = QFileDialog.getOpenFileName(
            self,
            "Open Advanced Setup",
            str(self._advanced_state_path()),
            "Advanced setup (*.json);;All files (*)",
        )
        if not selected:
            return
        path = Path(selected)
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            self.status.setText(f"Advanced open failed: {exc}")
            return
        if not isinstance(payload, dict):
            self.status.setText("Advanced open failed: invalid setup file.")
            return
        self._apply_advanced_setup_payload(payload)
        self._schedule_redraw()
        self.status.setText(f"Advanced opened: {path.name}")

    def _apply_advanced_setup_payload(self, payload: dict):
        states = payload.get("equation_states") if isinstance(payload.get("equation_states"), dict) else {}
        clean_states: dict[str, dict] = {}
        for name in getattr(self, "equation_type_buttons", {}):
            state = states.get(name)
            if isinstance(state, dict):
                clean_state = dict(state)
                clean_state["equation_type"] = name
                clean_states[name] = clean_state
        self._session_equation_states = clean_states
        active_name = str(payload.get("equation_type") or "Explicit")
        if active_name not in getattr(self, "equation_type_buttons", {}):
            active_name = "Explicit"
        active_payload = clean_states.get(active_name)
        if active_payload is None:
            active_payload = dict(payload)
            active_payload["equation_type"] = active_name
        self._apply_advanced_state_payload(active_payload)
        self._active_equation_type = active_name

    def _new_advanced_state(self):
        self._session_equation_states.clear()
        self._shared_domain_axes.clear()
        self._shared_equation_domains.clear()
        self._apply_advanced_state_payload(self._advanced_example_payload("Explicit"))
        self._active_equation_type = "Explicit"
        self._schedule_redraw()
        self.status.setText("New Advanced setup.")

    def _show_equation_examples(self):
        dialog = EquationExamplesDialog(self._equation_example_library(), self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        label, expression = dialog.selected_example()
        if not expression:
            return
        row = self.equation_table.currentRow()
        if row < 0:
            row = 0 if self.equation_table.rowCount() else self._add_equation_row(label, expression)
        name_item = self.equation_table.item(row, EQ_COL_NAME)
        expression_item = self.equation_table.item(row, EQ_COL_EXPRESSION)
        if name_item is not None:
            name_item.setText(label)
        if expression_item is not None:
            expression_item.setText(expression)
        self._detect_variables()
        self._schedule_redraw()
        self.status.setText(f"Example loaded: {label}")

    @staticmethod
    def _equation_example_library() -> list[tuple[str, str, str]]:
        examples: list[tuple[str, str, str]] = [
            ("TPMS", "Gyroid(x,y,z)", "sin(x)*cos(y)+sin(y)*cos(z)+sin(z)*cos(x)"),
            ("TPMS", "Schwarz P(x,y,z)", "cos(x)+cos(y)+cos(z)"),
            ("TPMS", "Diamond(x,y,z)", "sin(x)*sin(y)*sin(z)+sin(x)*cos(y)*cos(z)+cos(x)*sin(y)*cos(z)+cos(x)*cos(y)*sin(z)"),
            ("Surface", "Ripples(x,y)", "sin(sqrt(x*x+y*y))/(sqrt(x*x+y*y)+1)"),
            ("Surface", "Saddle(x,y)", "(x*x-y*y)/25"),
            ("Surface", "Gaussian(x,y)", "exp(-0.08*(x*x+y*y))"),
        ]
        unary_templates = (
            "sin({v})",
            "cos({v})",
            "tan({v})",
            "exp(-0.15*{v}*{v})",
            "log(abs({v})+1)",
            "sqrt(abs({v})+1)",
            "abs({v})",
            "{v}^2",
            "{v}^3-3*{v}",
        )
        binary_templates = (
            "sin({a})*cos({b})",
            "cos({a})+sin({b})",
            "exp(-0.05*({a}*{a}+{b}*{b}))",
            "sin(sqrt({a}*{a}+{b}*{b}))",
            "where({a}*{a}+{b}*{b}<25, 1, 0)",
            "({a}*{a}-{b}*{b})/25",
            "sin({a}+{b})+0.35*cos(2*{a}-{b})",
        )
        variables = ("x", "y", "z", "t", "u", "v", "theta", "phi")
        for variable in variables:
            for index, template in enumerate(unary_templates, start=1):
                expression = template.format(v=variable)
                examples.append(("1D", f"F{index}_{variable}", expression))
        for left in variables:
            for right in variables:
                if left == right:
                    continue
                for index, template in enumerate(binary_templates, start=1):
                    expression = template.format(a=left, b=right)
                    examples.append(("2D", f"F{index}_{left}_{right}", expression))
        families = ("sin", "cos")
        for harmonic in range(1, 41):
            for phase in range(0, 25):
                phase_value = phase / 10.0
                for family in families:
                    examples.append(("Generated", f"{family}_{harmonic}_{phase}", f"{family}({harmonic}*x+{phase_value:.1f})*cos(y/{harmonic + 1})"))
                    examples.append(("Generated", f"blend_{family}_{harmonic}_{phase}", f"0.5*{family}({harmonic}*x)+0.5*cos({harmonic}*y+{phase_value:.1f})"))
        return examples

    def _advanced_example_payload(self, equation_type: str) -> dict:
        name = str(equation_type or "Explicit")
        example = dict(ADVANCED_EXAMPLE_DEFAULTS.get(name) or ADVANCED_EXAMPLE_DEFAULTS["Explicit"])
        implicit = dict(example.get("implicit") or {})
        implicit.setdefault("iso", 0.0)
        implicit.setdefault("thickness", 0.0)
        implicit.setdefault("resolution", IMPLICIT_RESOLUTION_PRESETS["Med"])
        return {
            "version": ADVANCED_STATE_VERSION,
            "equations": [dict(equation) for equation in example.get("equations", [])],
            "variables": [dict(variable) for variable in example.get("variables", [])],
            "angle_unit": str(example.get("angle_unit") or "radian"),
            "equation_type": name,
            "plot_mode": str(example.get("plot_mode") or "2D"),
            "plot_engine": str(example.get("plot_engine") or "pyvista"),
            "show_point": bool(example.get("show_point", True)),
            "precision": int(example.get("precision", 0) or 0),
            "stl": dict(example.get("stl") or {"thickness": 0.2, "watertight": True, "resolution": 70}),
            "implicit": implicit,
            "camera": dict(example.get("camera") or {"elev": 26.0, "azim": -55.0}),
        }

    def _apply_advanced_state_payload(self, payload: dict):
        previous_applying = bool(getattr(self, "_applying_state_payload", False))
        self._applying_state_payload = True
        equations = payload.get("equations") if isinstance(payload.get("equations"), list) else []
        variables = payload.get("variables") if isinstance(payload.get("variables"), list) else []
        shared_domain = payload.get("shared_domain") if isinstance(payload.get("shared_domain"), dict) else {}
        try:
            shared_axes = shared_domain.get("axes") if isinstance(shared_domain.get("axes"), list) else []
            self._shared_domain_axes = {str(axis).lower() for axis in shared_axes if str(axis).lower() in {"x", "y", "z"}}
            self._shared_equation_domains = self._clean_equation_domain(shared_domain.get("domain") if isinstance(shared_domain.get("domain"), dict) else {})
            self.equation_table.setRowCount(0)
            for index, equation in enumerate(equations or [{"label": "F(x)", "expression": "sin(x)"}]):
                if not isinstance(equation, dict):
                    continue
                row = self._add_equation_row(str(equation.get("label") or "F(x)"), str(equation.get("expression") or "0"))
                range_minimum = self._equation_range_spin_at(row, EQ_COL_MIN)
                range_maximum = self._equation_range_spin_at(row, EQ_COL_MAX)
                try:
                    if range_minimum is not None:
                        range_minimum.setValue(float(equation.get("range_min", -10.0)))
                    if range_maximum is not None:
                        range_maximum.setValue(float(equation.get("range_max", 10.0)))
                except (TypeError, ValueError):
                    pass
                minimum_bound_item = self.equation_table.item(row, EQ_COL_MIN_INCLUSIVE)
                if minimum_bound_item is not None:
                    self._set_equation_bound_item_state(minimum_bound_item, bool(equation.get("range_min_inclusive", True)), lower=True)
                maximum_bound_item = self.equation_table.item(row, EQ_COL_MAX_INCLUSIVE)
                if maximum_bound_item is not None:
                    self._set_equation_bound_item_state(maximum_bound_item, bool(equation.get("range_max_inclusive", True)), lower=False)
                color = str(equation.get("color") or ADVANCED_EQUATION_COLORS[index % len(ADVANCED_EQUATION_COLORS)])
                name_item = self.equation_table.item(row, EQ_COL_NAME)
                if name_item is not None:
                    name_item.setData(EQ_ROLE_COLOR, color)
                    precision = equation.get("precision")
                    try:
                        name_item.setData(EQ_ROLE_PRECISION, None if precision is None else max(0, min(12, int(precision))))
                    except (TypeError, ValueError):
                        name_item.setData(EQ_ROLE_PRECISION, None)
                    stl_role = str(equation.get("stl_role") or "auto").strip().lower()
                    name_item.setData(EQ_ROLE_STL_ROLE, stl_role if stl_role in {"auto", "lower", "upper"} else "auto")
                self._apply_precision_to_equation_row(row)
                self._set_equation_domain(row, equation.get("domain") if isinstance(equation.get("domain"), dict) else {})
                self._set_equation_row_visible(row, bool(equation.get("visible", True)))
                self._apply_equation_row_color(row, color)
            if self.equation_table.rowCount() <= 0:
                self._add_equation_row("F(x)", "sin(x)")

            self.variable_table.setRowCount(0)
            for variable in variables or [{"name": "x", "minimum": -10.0, "maximum": 10.0, "current": 0.0}]:
                if not isinstance(variable, dict):
                    continue
                try:
                    row = self.variable_table.rowCount()
                    self._add_variable_row(
                        str(variable.get("name") or f"x{row}"),
                        float(variable.get("minimum", -10.0)),
                        float(variable.get("maximum", 10.0)),
                        float(variable.get("current", 0.0)),
                        bool(variable.get("min_inclusive", True)),
                        bool(variable.get("max_inclusive", True)),
                        None if variable.get("precision") is None else int(variable.get("precision")),
                    )
                except (TypeError, ValueError):
                    continue
            if self.variable_table.rowCount() <= 0:
                self._add_variable_row("x", -10.0, 10.0, 0.0)

            angle_unit = str(payload.get("angle_unit") or "radian")
            if angle_unit == "degree":
                self.btn_angle_degree.setChecked(True)
            elif angle_unit == "gradian":
                self.btn_angle_gradian.setChecked(True)
            else:
                self.btn_angle_radian.setChecked(True)
            plot_mode = str(payload.get("plot_mode") or "2D")
            if plot_mode == "3D":
                self.btn_mode_3d.setChecked(True)
            else:
                self.btn_mode_2d.setChecked(True)
            equation_type = str(payload.get("equation_type") or ("Implicit" if plot_mode == "Implicit" else "Explicit"))
            self._set_equation_type(equation_type, schedule=False)
            use_pyvista = str(payload.get("plot_engine") or "").strip().casefold() == "pyvista" or bool(payload.get("pyvista", False))
            self.btn_pyvista_engine.setChecked(use_pyvista and self._pyvista_runtime_available())
            self.btn_matplot_engine.setChecked(not self.btn_pyvista_engine.isChecked())
            self.btn_show_point.setChecked(bool(payload.get("show_point", True)))
            try:
                self.global_precision_stepper.setValue(max(0, min(12, int(payload.get("precision", 0) or 0))))
            except (TypeError, ValueError):
                self.global_precision_stepper.setValue(0)
            stl = payload.get("stl") if isinstance(payload.get("stl"), dict) else {}
            try:
                self._stl_thickness = max(0.0, float(stl.get("thickness", self._stl_thickness)))
                self._stl_watertight = bool(stl.get("watertight", self._stl_watertight))
                self._stl_resolution = max(20, min(180, int(stl.get("resolution", self._stl_resolution))))
                self._stl_fill_between = bool(stl.get("fill_between", self._stl_fill_between))
            except (TypeError, ValueError):
                pass
            implicit = payload.get("implicit") if isinstance(payload.get("implicit"), dict) else {}
            try:
                self._set_implicit_field_precision("iso", int(implicit.get("iso_precision", 1)))
                self._set_implicit_field_precision("thickness", int(implicit.get("thickness_precision", 1)))
                self.implicit_iso_spin.setValue(float(implicit.get("iso", 0.0)))
                self.implicit_thickness_spin.setValue(max(0.0, float(implicit.get("thickness", 0.0))))
            except (TypeError, ValueError):
                pass
            try:
                resolution = int(implicit.get("resolution", IMPLICIT_RESOLUTION_PRESETS["Med"]))
            except (TypeError, ValueError):
                resolution = IMPLICIT_RESOLUTION_PRESETS["Med"]
            closest_label = min(IMPLICIT_RESOLUTION_PRESETS, key=lambda label: abs(IMPLICIT_RESOLUTION_PRESETS[label] - resolution))
            self.implicit_resolution_buttons[closest_label].setChecked(True)
            camera = payload.get("camera") if isinstance(payload.get("camera"), dict) else {}
            try:
                self._matplot_view_elev = float(camera.get("elev", self._matplot_view_elev))
                self._matplot_view_azim = float(camera.get("azim", self._matplot_view_azim))
                self._graph_perspective_enabled = bool(camera.get("perspective", False))
                if hasattr(self, "btn_perspective_view"):
                    self.btn_perspective_view.setChecked(self._graph_perspective_enabled)
            except (TypeError, ValueError):
                pass
            self._sync_graph_toolbar_state()
        finally:
            self._applying_state_payload = previous_applying

    def _make_spin(self, value: float, callback) -> CompactDoubleButtonStepper:
        spin = CompactDoubleButtonStepper(-1.0e12, 1.0e12, float(value))
        spin.setObjectName("AdvancedSpin")
        self._apply_global_precision_to_spin(spin)
        spin.setFixedSize(55, 25)
        spin.setContentsMargins(0, 0, 0, 0)
        spin.valueChanged.connect(callback)
        return spin

    def _make_equation_range_spin(self, value: float, callback) -> CompactDoubleButtonStepper:
        spin = CompactDoubleButtonStepper(-1.0e12, 1.0e12, float(value))
        spin.setObjectName("AdvancedEquationRangeSpin")
        self._apply_global_precision_to_spin(spin)
        spin.setFixedSize(55, 25)
        spin.setContentsMargins(0, 0, 0, 0)
        spin.setToolTip("Function value drawing range")
        spin.valueChanged.connect(callback)
        return spin

    def _global_precision(self) -> int:
        stepper = getattr(self, "global_precision_stepper", None)
        return max(0, min(12, int(stepper.value()))) if isinstance(stepper, CompactButtonStepper) else 0

    def _apply_global_precision_to_spin(self, spin: CompactDoubleButtonStepper):
        decimals = self._global_precision()
        spin.setDecimals(decimals)
        spin.setSingleStep(10 ** (-decimals) if decimals else 1.0)

    def _numeric_steppers(self) -> list[CompactDoubleButtonStepper]:
        steppers: list[CompactDoubleButtonStepper] = []
        if hasattr(self, "variable_table"):
            variable_rows = self.variable_table.rowCount()
        else:
            variable_rows = 0
        for row in range(variable_rows):
            for column in (VAR_COL_MIN, VAR_COL_MAX, VAR_COL_VALUE):
                spin = self._spin_at(row, column)
                if spin is not None:
                    steppers.append(spin)
        if hasattr(self, "equation_variable_table"):
            for row in range(self.equation_variable_table.rowCount()):
                for column in (VAR_COL_MIN, VAR_COL_MAX, VAR_COL_VALUE):
                    spin = self._equation_variable_spin_at(row, column)
                    if spin is not None:
                        steppers.append(spin)
        if hasattr(self, "equation_table"):
            equation_rows = self.equation_table.rowCount()
        else:
            equation_rows = 0
        for row in range(equation_rows):
            for column in (EQ_COL_MIN, EQ_COL_MAX):
                spin = self._equation_range_spin_at(row, column)
                if spin is not None:
                    steppers.append(spin)
        return steppers

    @staticmethod
    def _advanced_stepper_style_sheet(selector: str) -> str:
        return plotter_stepper_style_sheet(selector)

    def _variable_name_at(self, row: int) -> str:
        item = self.variable_table.item(row, VAR_COL_NAME)
        return str(item.text() if item is not None else "").strip()

    def _spin_at(self, row: int, column: int) -> CompactDoubleButtonStepper | None:
        widget = self.variable_table.cellWidget(row, column)
        return widget if isinstance(widget, CompactDoubleButtonStepper) else None

    def _slider_at(self, row: int) -> QSlider | None:
        widget = self.variable_table.cellWidget(row, VAR_COL_SLIDER)
        return widget if isinstance(widget, QSlider) else None

    def _equation_variable_spin_at(self, row: int, column: int) -> CompactDoubleButtonStepper | None:
        widget = self.equation_variable_table.cellWidget(row, column)
        return widget if isinstance(widget, CompactDoubleButtonStepper) else None

    def _equation_variable_slider_at(self, row: int) -> QSlider | None:
        widget = self.equation_variable_table.cellWidget(row, VAR_COL_SLIDER)
        return widget if isinstance(widget, QSlider) else None

    def _variable_bound_inclusive(self, row: int, column: int) -> bool:
        item = self.variable_table.item(row, column)
        return item is None or bool(item.data(Qt.ItemDataRole.UserRole))

    def _equation_variable_bound_inclusive(self, row: int, column: int) -> bool:
        item = self.equation_variable_table.item(row, column)
        return item is None or bool(item.data(Qt.ItemDataRole.UserRole))

    def _row_values(self, row: int) -> tuple[float, float, float]:
        minimum = self._spin_at(row, VAR_COL_MIN).value()
        maximum = self._spin_at(row, VAR_COL_MAX).value()
        current = self._spin_at(row, VAR_COL_VALUE).value()
        return minimum, maximum, current

    def _set_current_value(self, row: int, value: float):
        spin = self._spin_at(row, VAR_COL_VALUE)
        if spin is not None:
            spin.setValue(float(value))

    def _on_range_changed(self, row: int, _value: float):
        if self._syncing_controls:
            return
        minimum, maximum, current = self._row_values(row)
        if maximum > minimum:
            self._set_current_value(row, min(max(current, minimum), maximum))
            self._sync_slider_from_current(row)
        self._schedule_redraw()

    def _on_current_changed(self, row: int, _value: float):
        if self._syncing_controls:
            return
        self._sync_slider_from_current(row)
        self._schedule_redraw()

    def _on_slider_changed(self, row: int, value: int):
        self._set_current_from_slider(row, value, schedule=True)

    def _on_slider_moved(self, row: int, value: int):
        self._set_current_from_slider(row, value, schedule=False)

    def _set_current_from_slider(self, row: int, value: int, *, schedule: bool):
        if self._syncing_controls:
            return
        minimum, maximum, _current = self._row_values(row)
        if maximum <= minimum:
            return
        current = minimum + (maximum - minimum) * (float(value) / SLIDER_STEPS)
        self._syncing_controls = True
        try:
            self._set_current_value(row, current)
        finally:
            self._syncing_controls = False
        if schedule:
            self._schedule_redraw(preserve_view=True)

    def _sync_slider_from_current(self, row: int):
        slider = self._slider_at(row)
        if slider is None:
            return
        minimum, maximum, current = self._row_values(row)
        value = 0 if maximum <= minimum else round((current - minimum) / (maximum - minimum) * SLIDER_STEPS)
        self._syncing_controls = True
        try:
            slider.setValue(int(max(0, min(SLIDER_STEPS, value))))
        finally:
            self._syncing_controls = False

    def _current_equation_row(self) -> int:
        row = self.equation_table.currentRow()
        if row < 0 and self.equation_table.rowCount() > 0:
            row = 0
        return row

    def _sync_equation_variable_panel(self):
        if not hasattr(self, "equation_variable_table") or bool(getattr(self, "_syncing_equation_variable_panel", False)):
            return
        self.equation_variable_title.setVisible(True)
        self.equation_variable_table.setVisible(True)
        row = self._current_equation_row()
        if row < 0:
            return
        label_item = self.equation_table.item(row, EQ_COL_NAME)
        label = str(label_item.text() if label_item is not None else f"F{row}").strip() or f"F{row}"
        self.equation_variable_title.setText(f"{label} variables")
        domain = self._domain_with_shared_defaults(self._equation_domain(row) or self._default_equation_domain())
        defaults = self._default_equation_domain()
        self._syncing_equation_variable_panel = True
        try:
            self.equation_variable_table.setRowCount(0)
            for axis in self._equation_variable_names_for_row(row):
                axis_domain = dict(defaults.get(axis) or {})
                axis_domain.update(domain.get(axis) or {})
                self._add_equation_variable_row(axis, axis_domain)
            self._apply_selected_equation_variable_table_color(row)
        finally:
            self._syncing_equation_variable_panel = False

    def _equation_variable_names_for_row(self, row: int) -> list[str]:
        label_item = self.equation_table.item(row, EQ_COL_NAME)
        expression_item = self.equation_table.item(row, EQ_COL_EXPRESSION)
        label = str(label_item.text() if label_item is not None else "")
        expression = str(expression_item.text() if expression_item is not None else "")
        names: list[str] = []
        if self._plot_mode() == "Implicit":
            names.extend(["x", "y", "z"])
        for name in self._label_variable_names(label):
            if name not in names:
                names.append(name)
        try:
            expression_names = expression_variable_names(expression)
        except Exception:
            expression_names = []
        try:
            aliases = self._equation_aliases(self._equation_entries())
        except Exception:
            aliases = set()
        for name in expression_names:
            if name not in aliases and name not in names:
                names.append(name)
        if not names:
            names = [variable.name for variable in self._variables()]
        return [name for name in names if str(name).isidentifier() and not str(name).startswith("_")]

    @staticmethod
    def _label_variable_names(label: str) -> list[str]:
        text = str(label or "")
        if "(" not in text or ")" not in text:
            return []
        inside = text.split("(", 1)[1].split(")", 1)[0]
        names: list[str] = []
        for part in inside.split(","):
            name = part.strip()
            if name.isidentifier() and not name.startswith("_") and name not in names:
                names.append(name)
        return names

    def _add_equation_variable_row(self, axis: str, axis_domain: dict):
        row = self.equation_variable_table.rowCount()
        self.equation_variable_table.insertRow(row)
        item = QTableWidgetItem(axis)
        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        self.equation_variable_table.setItem(row, VAR_COL_NAME, item)
        try:
            item.setData(VAR_ROLE_PRECISION, None if axis_domain.get("precision") is None else max(0, min(12, int(axis_domain.get("precision")))))
        except (TypeError, ValueError):
            item.setData(VAR_ROLE_PRECISION, None)
        self.equation_variable_table.setItem(row, VAR_COL_MIN_INCLUSIVE, self._make_equation_bound_item(bool(axis_domain.get("min_inclusive", True)), lower=True))
        self.equation_variable_table.setCellWidget(
            row,
            VAR_COL_MIN,
            self._make_spin(float(axis_domain.get("min", -10.0)), partial(self._on_equation_variable_range_changed, row)),
        )
        self.equation_variable_table.setCellWidget(
            row,
            VAR_COL_MAX,
            self._make_spin(float(axis_domain.get("max", 10.0)), partial(self._on_equation_variable_range_changed, row)),
        )
        self.equation_variable_table.setItem(row, VAR_COL_MAX_INCLUSIVE, self._make_equation_bound_item(bool(axis_domain.get("max_inclusive", True)), lower=False))
        self.equation_variable_table.setCellWidget(
            row,
            VAR_COL_VALUE,
            self._make_spin(float(axis_domain.get("current", 0.0)), partial(self._on_equation_variable_current_changed, row)),
        )
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(0, SLIDER_STEPS)
        slider.setTracking(False)
        slider.sliderMoved.connect(partial(self._on_equation_variable_slider_moved, row))
        slider.valueChanged.connect(partial(self._on_equation_variable_slider_changed, row))
        self.equation_variable_table.setCellWidget(row, VAR_COL_SLIDER, slider)
        self.equation_variable_table.setRowHeight(row, ADVANCED_STEPPER_HEIGHT)
        self._apply_precision_to_equation_variable_row(row)
        self._sync_equation_variable_slider_from_current(row)

    def _equation_variable_row_values(self, row: int) -> tuple[float, float, float]:
        minimum = self._equation_variable_spin_at(row, VAR_COL_MIN).value()
        maximum = self._equation_variable_spin_at(row, VAR_COL_MAX).value()
        current = self._equation_variable_spin_at(row, VAR_COL_VALUE).value()
        return minimum, maximum, current

    def _sync_equation_variable_slider_from_current(self, row: int):
        slider = self._equation_variable_slider_at(row)
        if slider is None:
            return
        minimum, maximum, current = self._equation_variable_row_values(row)
        value = 0 if maximum <= minimum else round((current - minimum) / (maximum - minimum) * SLIDER_STEPS)
        slider.setValue(int(max(0, min(SLIDER_STEPS, value))))

    def _set_equation_variable_current_value(self, row: int, value: float):
        spin = self._equation_variable_spin_at(row, VAR_COL_VALUE)
        if spin is not None:
            spin.setValue(float(value))

    def _on_equation_variable_range_changed(self, row: int, _value: float):
        if self._syncing_equation_variable_panel:
            return
        minimum, maximum, current = self._equation_variable_row_values(row)
        if maximum > minimum:
            self._syncing_equation_variable_panel = True
            try:
                self._set_equation_variable_current_value(row, min(max(current, minimum), maximum))
                self._sync_equation_variable_slider_from_current(row)
            finally:
                self._syncing_equation_variable_panel = False
        self._save_equation_variable_panel_to_domain()
        self._schedule_redraw()

    def _on_equation_variable_current_changed(self, row: int, _value: float):
        if self._syncing_equation_variable_panel:
            return
        self._syncing_equation_variable_panel = True
        try:
            self._sync_equation_variable_slider_from_current(row)
        finally:
            self._syncing_equation_variable_panel = False
        self._save_equation_variable_panel_to_domain()
        self._schedule_redraw()

    def _on_equation_variable_slider_changed(self, row: int, value: int):
        self._set_equation_variable_current_from_slider(row, value, schedule=True)

    def _on_equation_variable_slider_moved(self, row: int, value: int):
        self._set_equation_variable_current_from_slider(row, value, schedule=False)

    def _set_equation_variable_current_from_slider(self, row: int, value: int, *, schedule: bool):
        if self._syncing_equation_variable_panel:
            return
        minimum, maximum, _current = self._equation_variable_row_values(row)
        if maximum <= minimum:
            return
        current = minimum + (maximum - minimum) * (float(value) / SLIDER_STEPS)
        self._syncing_equation_variable_panel = True
        try:
            self._set_equation_variable_current_value(row, current)
        finally:
            self._syncing_equation_variable_panel = False
        self._save_equation_variable_panel_to_domain()
        if schedule:
            self._schedule_redraw(preserve_view=True)

    def _on_equation_variable_item_clicked(self, item: QTableWidgetItem):
        if item.column() not in (VAR_COL_MIN_INCLUSIVE, VAR_COL_MAX_INCLUSIVE):
            return
        self._toggle_variable_bound_item(item)
        self._save_equation_variable_panel_to_domain()
        self._schedule_redraw()

    def _save_equation_variable_panel_to_domain(self):
        row = self._current_equation_row()
        if row < 0 or not hasattr(self, "equation_variable_table"):
            return
        domain: dict[str, dict[str, float | bool]] = {}
        for variable_row in range(self.equation_variable_table.rowCount()):
            name_item = self.equation_variable_table.item(variable_row, VAR_COL_NAME)
            axis = str(name_item.text() if name_item is not None else "").strip()
            if not axis.isidentifier() or axis.startswith("_"):
                continue
            minimum, maximum, current = self._equation_variable_row_values(variable_row)
            if minimum > maximum:
                minimum, maximum = maximum, minimum
            domain[axis] = {
                "min": float(minimum),
                "max": float(maximum),
                "current": float(min(max(current, minimum), maximum)),
                "min_inclusive": self._equation_variable_bound_inclusive(variable_row, VAR_COL_MIN_INCLUSIVE),
                "max_inclusive": self._equation_variable_bound_inclusive(variable_row, VAR_COL_MAX_INCLUSIVE),
            }
            precision = self._table_row_precision(self.equation_variable_table, variable_row)
            if precision is not None:
                domain[axis]["precision"] = int(precision)
        self._set_equation_domain(row, domain)
        if getattr(self, "_shared_domain_axes", set()):
            self._set_shared_domain_axes(set(self._shared_domain_axes), domain)

    def _show_graph_point(self) -> bool:
        button = getattr(self, "btn_show_point", None)
        return bool(button is None or button.isChecked())

    def _on_variable_name_changed(self, item: QTableWidgetItem):
        if item.column() == VAR_COL_NAME:
            self._schedule_redraw()

    def _on_variable_item_clicked(self, item: QTableWidgetItem):
        if item.column() in (VAR_COL_MIN_INCLUSIVE, VAR_COL_MAX_INCLUSIVE):
            self._toggle_variable_bound_item(item)
            self._schedule_redraw()

    def _variables(self) -> list[AdvancedVariable]:
        variables = []
        seen = set()
        for row in range(self.variable_table.rowCount()):
            raw = {
                "name": self._variable_name_at(row),
                "minimum": self._spin_at(row, VAR_COL_MIN).value(),
                "maximum": self._spin_at(row, VAR_COL_MAX).value(),
                "current": self._spin_at(row, VAR_COL_VALUE).value(),
                "min_inclusive": self._variable_bound_inclusive(row, VAR_COL_MIN_INCLUSIVE),
                "max_inclusive": self._variable_bound_inclusive(row, VAR_COL_MAX_INCLUSIVE),
            }
            variable = clean_advanced_variable(raw)
            if variable.name in seen:
                raise ValueError(f"Duplicate variable: {variable.name}")
            seen.add(variable.name)
            variables.append(variable)
        return variables

    def _variables_for_equation_domain(self, variables: list[AdvancedVariable], domain: dict) -> list[AdvancedVariable]:
        clean_domain = self._clean_equation_domain(domain)
        if not clean_domain:
            return variables
        by_name = {variable.name: variable for variable in variables}
        resolved: dict[str, AdvancedVariable] = dict(by_name)
        for name, axis_domain in clean_domain.items():
            base = by_name.get(name) or AdvancedVariable(name=name, minimum=-10.0, maximum=10.0, current=0.0)
            minimum = float(axis_domain.get("min", base.minimum))
            maximum = float(axis_domain.get("max", base.maximum))
            if minimum > maximum:
                minimum, maximum = maximum, minimum
            if maximum <= minimum:
                maximum = minimum + 1.0
            current = min(max(float(axis_domain.get("current", base.current)), minimum), maximum)
            resolved[name] = AdvancedVariable(
                name=name,
                minimum=minimum,
                maximum=maximum,
                current=current,
                minimum_inclusive=bool(axis_domain.get("min_inclusive", base.minimum_inclusive)),
                maximum_inclusive=bool(axis_domain.get("max_inclusive", base.maximum_inclusive)),
            )
        return list(resolved.values())

    def _sweep_name(self, variables: list[AdvancedVariable]) -> str:
        return variables[0].name if variables else ""

    def _surface_y_name(self, variables: list[AdvancedVariable], x_name: str) -> str:
        for variable in variables:
            if variable.name != x_name:
                return variable.name
        return ""

    def _next_variable_name(self) -> str:
        used = {self._variable_name_at(row) for row in range(self.variable_table.rowCount())}
        for name in ("x", "y", "z", "a", "b", "c", "d", "k"):
            if name not in used:
                return name
        index = 1
        while f"v{index}" in used:
            index += 1
        return f"v{index}"

    def _detect_variables(self):
        try:
            names = []
            if self._plot_mode() == "Implicit":
                for _row, _label, expression in self._visible_equation_rows():
                    for name in expression_variable_names(expression):
                        if name not in names:
                            names.append(name)
            else:
                aliases = self._equation_aliases(self._equation_entries())
                for _label, expression in self._equation_entries():
                    for name in expression_variable_names(expression):
                        if name not in aliases and name not in names:
                            names.append(name)
        except Exception as exc:
            QMessageBox.warning(self, "Advanced", str(exc))
            return
        existing = {self._variable_name_at(row) for row in range(self.variable_table.rowCount())}
        for name in names:
            if name not in existing:
                self._add_variable_row(name, -10.0, 10.0, 0.0)
        self._schedule_redraw()

    def _remove_last_variable(self):
        row = self.variable_table.currentRow()
        if row < 0:
            row = self.variable_table.rowCount() - 1
        if row >= 0:
            self.variable_table.removeRow(row)
            self._schedule_redraw()

    def _schedule_redraw(self, *, preserve_view: bool = False):
        if hasattr(self, "_redraw_timer"):
            self._preserve_plot_view_on_redraw = bool(self._preserve_plot_view_on_redraw or preserve_view)
            self._redraw_timer.start()

    def _clear_2d_plot_items(self):
        for item in [*self.plot_curve_items, *self.point_items, *self.point_labels]:
            self.plot_widget.removeItem(item)
        self.plot_curve_items.clear()
        self.point_items.clear()
        self.point_labels.clear()

    def _redraw_plot(self):
        try:
            preserve_view = bool(self._preserve_plot_view_on_redraw)
            variables = self._variables()
            angle_unit = self._angle_unit()
            self._sync_graph_toolbar_state()
            if self._plot_mode() == "Implicit":
                self._redraw_pyvista_implicit(variables, preserve_view=preserve_view)
                self._preserve_plot_view_on_redraw = False
                return
            equations = self._equation_entries()
            if self._plot_mode() == "3D":
                x_name = self._sweep_name(variables)
                y_name = self._surface_y_name(variables, x_name)
                if not y_name:
                    raise ValueError("3D requires at least two variables.")
                if self.btn_pyvista_engine.isChecked():
                    self._redraw_pyvista_surface(equations, variables, x_name, y_name, preserve_view=preserve_view)
                    self._preserve_plot_view_on_redraw = False
                    return
                self._redraw_matplot_surface(equations, variables, x_name, y_name, preserve_view=preserve_view)
                self._preserve_plot_view_on_redraw = False
                return
            self.plot_stack.setCurrentWidget(self.plot_widget)
            previous_view_range = self.plot_widget.viewRange() if preserve_view else None
            if preserve_view:
                self.plot_widget.disableAutoRange()
            self.plot_widget.setUpdatesEnabled(False)
            self._clear_2d_plot_items()
            status_parts = []
            aliases = self._equation_aliases(equations)
            equation_context = {}
            first_visible_result = None
            show_point = self._show_graph_point()
            try:
                for index, (label, expression) in enumerate(equations):
                    equation_variables = self._variables_for_equation_domain(variables, self._equation_domain(index))
                    result = evaluate_advanced_plot(
                        expression,
                        equation_variables,
                        self._sweep_name(equation_variables),
                        context_overrides=equation_context,
                        callable_aliases=aliases,
                        angle_unit=angle_unit,
                    )
                    symbol = advanced_equation_symbol(label)
                    if symbol:
                        equation_context[symbol] = result.y_values
                    if not self._equation_visible(index):
                        continue
                    range_mask = self._equation_range_mask(index, result.y_values)
                    if not range_mask.any():
                        continue
                    if first_visible_result is None:
                        first_visible_result = result
                    color = self._equation_plot_qcolor(index)
                    y_values = np.where(range_mask, result.y_values, np.nan)
                    curve = self.plot_widget.plot(result.x_values, y_values, pen=pg.mkPen(color, width=2.4))
                    self.plot_curve_items.append(curve)
                    point_visible = show_point and bool(self._equation_range_mask(index, np.array([result.point_y]))[0])
                    if point_visible:
                        point = pg.ScatterPlotItem(size=10, brush=pg.mkBrush(color), pen=pg.mkPen("#FFFFFF", width=1))
                        point.setData([result.point_x], [result.point_y])
                        self.plot_widget.addItem(point)
                        point_label = pg.TextItem(f"{label}: {result.point_y:.4g}", color="#111827", anchor=(0, 1))
                        point_label.setZValue(10 + index)
                        point_label.setPos(result.point_x, result.point_y)
                        self.plot_widget.addItem(point_label)
                        self.point_items.append(point)
                        self.point_labels.append(point_label)
                    status_parts.append(f"{label}: {result.sweep_name}={result.point_x:.4g}, y={result.point_y:.4g}, {self._equation_range_text(index)}")
                bottom_label = first_visible_result.sweep_name if first_visible_result is not None else self._sweep_name(variables)
                self.plot_widget.setTitle(f"{self._equation_type()} example", color="#0F172A", size="10pt")
                self.plot_widget.setLabel("bottom", f"<i>{bottom_label}</i>", **{"font-size": "10pt", "color": "#0F172A"})
                self.plot_widget.setLabel("left", "<i>F</i>", **{"font-size": "10pt", "color": "#0F172A"})
                self.status.setText(" | ".join(status_parts) if status_parts else "No visible equations.")
                if preserve_view and previous_view_range is not None:
                    self.plot_widget.setRange(xRange=previous_view_range[0], yRange=previous_view_range[1], padding=0)
                else:
                    self.plot_widget.enableAutoRange()
            finally:
                self.plot_widget.setUpdatesEnabled(True)
                self._preserve_plot_view_on_redraw = False
        except Exception as exc:
            self._preserve_plot_view_on_redraw = False
            self.plot_widget.setUpdatesEnabled(True)
            self.matplot_canvas.setUpdatesEnabled(True)
            self._clear_2d_plot_items()
            self.matplot_figure.clear()
            self.matplot_canvas.draw_idle()
            self.status.setText(str(exc))

    def _redraw_pyvista_surface(self, equations: list[tuple[str, str]], variables: list[AdvancedVariable], x_name: str, y_name: str, *, preserve_view: bool = False):
        self.plot_stack.setCurrentWidget(self.pyvista_widget)
        if pv is None or self.pyvista_plotter is None:
            self.status.setText("PyVistaQt needs a desktop graphics context. Use the normal app window to test this 3D engine.")
            return
        plotter = self.pyvista_plotter
        previous_camera = plotter.camera_position if preserve_view else None
        plotter.clear()
        plotter.set_background("white")
        status_parts = []
        first_result = None
        aliases = self._equation_aliases(equations)
        equation_context = {}
        point_context = {}
        show_point = self._show_graph_point()
        skipped_parts = []
        for index, (label, expression) in enumerate(equations):
            try:
                equation_variables = self._variables_for_equation_domain(variables, self._equation_domain(index))
                result = evaluate_advanced_surface(
                    expression,
                    equation_variables,
                    x_name,
                    y_name,
                    samples=SURFACE_SAMPLE_COUNT,
                    context_overrides=equation_context,
                    point_context_overrides=point_context,
                    callable_aliases=aliases,
                    angle_unit=self._angle_unit(),
                )
            except Exception as exc:
                skipped_parts.append(f"{label}: {exc}")
                continue
            z_values = np.where(np.isfinite(result.z_grid), result.z_grid, np.nan)
            symbol = advanced_equation_symbol(label)
            if symbol:
                equation_context[symbol] = z_values
                point_context[symbol] = result.point_z
            if not self._equation_visible(index):
                continue
            range_mask = self._equation_range_mask(index, z_values)
            filtered_z_values = np.where(range_mask, z_values, np.nan)
            if not np.isfinite(filtered_z_values).any():
                continue
            if first_result is None:
                first_result = result
            color = self._equation_rgb_color(index)
            grid = pv.StructuredGrid(result.x_grid, result.y_grid, filtered_z_values)
            plotter.add_mesh(
                grid,
                color=color,
                opacity=1.0,
                smooth_shading=True,
                show_edges=True,
                edge_color="#CBD5E1",
                line_width=0.35,
            )
            if show_point and bool(self._equation_range_mask(index, np.array([result.point_z]))[0]):
                point = pv.PolyData(np.array([[result.point_x, result.point_y, result.point_z]], dtype=float))
                plotter.add_mesh(point, color=color, opacity=1.0, point_size=16, render_points_as_spheres=True)
                plotter.add_point_labels(
                    point,
                    [label],
                    font_size=11,
                    text_color="#111827",
                    shape_color="white",
                    shape_opacity=0.75,
                    point_color=color,
                    point_size=0,
                    always_visible=True,
                )
            status_parts.append(f"{label}: {result.x_name}={result.point_x:.4g}, {result.y_name}={result.point_y:.4g}, z={result.point_z:.4g}, {self._equation_range_text(index)}")
        if first_result is None:
            plotter.render()
            self.status.setText("No visible equations." + (f" Skipped: {' | '.join(skipped_parts)}" if skipped_parts else ""))
            return
        plotter.show_grid(
            xtitle=first_result.x_name,
            ytitle=first_result.y_name,
            ztitle="F(x)",
            color="#64748B",
            grid="back",
            location="outer",
            font_size=9,
        )
        plotter.add_axes(
            xlabel=first_result.x_name,
            ylabel=first_result.y_name,
            zlabel="F(x)",
            color="#475569",
            line_width=1,
        )
        self._add_pyvista_scene_axes(plotter)
        self._apply_pyvista_camera(previous_camera=previous_camera)
        plotter.render()
        self.status.setText(" | ".join([*status_parts, *( [f"Skipped: {' | '.join(skipped_parts)}"] if skipped_parts else [] )]))

    def _implicit_resolution(self) -> int:
        for button in getattr(self, "implicit_resolution_buttons", {}).values():
            if button.isChecked():
                return int(button.property("implicitResolution") or IMPLICIT_RESOLUTION_PRESETS["Med"])
        return IMPLICIT_RESOLUTION_PRESETS["Med"]

    def _show_stl_settings(self):
        dialog = STLSettingsDialog(self._stl_thickness, self._stl_watertight, self._stl_resolution, self._stl_fill_between, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self._stl_thickness, self._stl_watertight, self._stl_resolution, self._stl_fill_between = dialog.values()
        self.status.setText(
            f"STL settings: thickness={self._stl_thickness:.4g}, "
            f"watertight={'on' if self._stl_watertight else 'off'}, "
            f"resolution={self._stl_resolution}, fill between={'on' if self._stl_fill_between else 'off'}"
        )

    def _export_stl(self):
        if pv is None:
            self.status.setText("STL export needs PyVista.")
            QMessageBox.warning(self, "Export STL", "PyVista is required for STL export.")
            return
        selected, _filter = QFileDialog.getSaveFileName(
            self,
            "Export STL",
            str(Path(__file__).resolve().parents[1] / f"{self._equation_type().replace('/', '_').replace(' ', '_').lower()}.stl"),
            "STL mesh (*.stl);;All files (*)",
        )
        if not selected:
            return
        path = Path(selected)
        if path.suffix == "":
            path = path.with_suffix(".stl")
        try:
            mesh, warnings = self._build_stl_mesh()
            if mesh is None or getattr(mesh, "n_points", 0) <= 0:
                raise ValueError("No exportable STL mesh was generated.")
            open_edges = self._mesh_open_edge_count(mesh)
            if open_edges > 0:
                warnings.append(f"Mesh has {open_edges} open boundary edges. It may not be watertight for 3D printing.")
            if warnings:
                response = QMessageBox.warning(
                    self,
                    "Export STL",
                    "\n".join(warnings) + "\n\nExport anyway?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if response != QMessageBox.StandardButton.Yes:
                    self.status.setText("STL export canceled.")
                    return
            mesh.save(str(path))
        except Exception as exc:
            self.status.setText(f"STL export failed: {exc}")
            QMessageBox.warning(self, "Export STL", str(exc))
            return
        self.status.setText(f"STL exported: {path.name}")

    def _export_implicit_stl(self):
        self._export_stl()

    def _build_stl_mesh(self):
        variables = self._variables()
        if self._plot_mode() == "Implicit":
            return self._build_implicit_stl_mesh(variables, thickness=self._stl_thickness, resolution=self._stl_resolution)
        equations = self._equation_entries()
        if self._plot_mode() == "3D":
            x_name = self._sweep_name(variables)
            y_name = self._surface_y_name(variables, x_name)
            if not y_name:
                raise ValueError("3D STL export requires at least two variables.")
            return self._build_surface_stl_mesh(equations, variables, x_name, y_name)
        return self._build_curve_stl_mesh(equations, variables)

    def _build_implicit_stl_mesh(self, variables: list[AdvancedVariable], thickness: float | None = None, resolution: int | None = None):
        visible_equations = self._visible_equation_rows()
        if not visible_equations:
            raise ValueError("No visible implicit equations.")
        iso = float(self.implicit_iso_spin.value())
        thickness = max(0.0, float(self.implicit_thickness_spin.value() if thickness is None else thickness))
        samples = int(self._implicit_resolution() if resolution is None else resolution)
        if thickness <= 0:
            warnings = ["Thickness is 0. Exporting a single iso surface may not create a closed/watertight STL."]
        else:
            warnings = []
        meshes = []
        skipped = []
        aliases = self._equation_aliases([(label, expression) for _row, label, expression in visible_equations])
        equation_context = {}
        point_context = {}
        for row, label, expression in visible_equations:
            try:
                domain = self._equation_domain(row)
                implicit_variables = self._implicit_variables_for_domain(variables, domain)
                result = evaluate_advanced_implicit(
                    expression,
                    implicit_variables,
                    samples=samples,
                    context_overrides=equation_context,
                    point_context_overrides=point_context,
                    callable_aliases=aliases,
                    angle_unit=self._angle_unit(),
                )
                values = np.where(np.isfinite(result.values), result.values, np.nan)
                values = self._apply_implicit_domain(values, result, domain)
                symbol = advanced_equation_symbol(label)
                if symbol:
                    equation_context[symbol] = values
                    point_context[symbol] = result.point_value
                finite_values = values[np.isfinite(values)]
                if finite_values.size <= 0:
                    raise ValueError("No finite implicit values in the current domain.")
                grid = self._pyvista_implicit_grid(result, values)
                mesh = self._mesh_from_implicit_grid(grid, finite_values, iso, thickness)
                if mesh is None or getattr(mesh, "n_points", 0) <= 0:
                    raise ValueError("No mesh at the selected iso/thickness.")
                meshes.append(mesh)
            except Exception as exc:
                skipped.append(f"{label}: {exc}")
        if not meshes:
            raise ValueError("No implicit mesh could be generated. " + (" | ".join(skipped) if skipped else ""))
        if skipped:
            warnings.append("Skipped equations: " + " | ".join(skipped))
        combined = meshes[0]
        for mesh in meshes[1:]:
            combined = combined.merge(mesh)
        combined = combined.triangulate().clean()
        return combined, warnings

    def _build_surface_stl_mesh(self, equations: list[tuple[str, str]], variables: list[AdvancedVariable], x_name: str, y_name: str):
        aliases = self._equation_aliases(equations)
        equation_context = {}
        point_context = {}
        meshes = []
        surface_grids = []
        warnings = []
        skipped = []
        for index, (label, expression) in enumerate(equations):
            if not self._equation_visible(index):
                continue
            try:
                equation_variables = self._variables_for_equation_domain(variables, self._equation_domain(index))
                result = evaluate_advanced_surface(
                    expression,
                    equation_variables,
                    x_name,
                    y_name,
                    samples=self._stl_resolution,
                    context_overrides=equation_context,
                    point_context_overrides=point_context,
                    callable_aliases=aliases,
                    angle_unit=self._angle_unit(),
                )
                z_values = np.where(self._equation_range_mask(index, result.z_grid), result.z_grid, np.nan)
                symbol = advanced_equation_symbol(label)
                if symbol:
                    equation_context[symbol] = z_values
                    point_context[symbol] = result.point_z
                surface_grids.append(
                    {
                        "index": index,
                        "label": label,
                        "role": self._equation_stl_role(index),
                        "x_grid": result.x_grid,
                        "y_grid": result.y_grid,
                        "z_grid": z_values,
                    }
                )
                if self._stl_fill_between:
                    continue
                mesh = self._surface_grid_to_stl_mesh(result.x_grid, result.y_grid, z_values)
                if mesh is None or getattr(mesh, "n_points", 0) <= 0:
                    raise ValueError("No finite surface mesh.")
                meshes.append(mesh)
            except Exception as exc:
                skipped.append(f"{label}: {exc}")
        if self._stl_fill_between:
            meshes.extend(self._filled_surface_meshes(surface_grids, skipped, warnings))
        if not meshes:
            raise ValueError("No surface STL mesh could be generated. " + (" | ".join(skipped) if skipped else ""))
        if skipped:
            warnings.append("Skipped equations: " + " | ".join(skipped))
        return self._combine_stl_meshes(meshes), warnings

    def _filled_surface_meshes(self, surface_grids: list[dict], skipped: list[str], warnings: list[str]) -> list:
        meshes = []
        lower_surfaces = [surface for surface in surface_grids if surface.get("role") == "lower"]
        upper_surfaces = [surface for surface in surface_grids if surface.get("role") == "upper"]
        if lower_surfaces or upper_surfaces:
            pair_count = min(len(lower_surfaces), len(upper_surfaces))
            for pair_index in range(pair_count):
                lower_surface = lower_surfaces[pair_index]
                upper_surface = upper_surfaces[pair_index]
                mesh = self._surface_grids_to_filled_stl_mesh(
                    lower_surface["x_grid"],
                    lower_surface["y_grid"],
                    lower_surface["z_grid"],
                    upper_surface["z_grid"],
                )
                if mesh is None or getattr(mesh, "n_points", 0) <= 0:
                    skipped.append(f"{lower_surface['label']}/{upper_surface['label']}: no closed volume between these surfaces")
                    continue
                meshes.append(mesh)
            if len(lower_surfaces) != len(upper_surfaces):
                warnings.append("Fill Between has unmatched Lower/Upper STL roles.")
            return meshes

        thickness = max(0.0, float(self._stl_thickness))
        if thickness > 0:
            half = thickness / 2.0
            for surface in surface_grids:
                z_grid = surface["z_grid"]
                mesh = self._surface_grids_to_filled_stl_mesh(
                    surface["x_grid"],
                    surface["y_grid"],
                    z_grid - half,
                    z_grid + half,
                )
                if mesh is None or getattr(mesh, "n_points", 0) <= 0:
                    skipped.append(f"{surface['label']}: no closed thickness volume")
                    continue
                meshes.append(mesh)
            return meshes

        for pair_index in range(0, len(surface_grids) - 1, 2):
            first_surface = surface_grids[pair_index]
            second_surface = surface_grids[pair_index + 1]
            mesh = self._surface_grids_to_filled_stl_mesh(
                first_surface["x_grid"],
                first_surface["y_grid"],
                first_surface["z_grid"],
                second_surface["z_grid"],
            )
            if mesh is None or getattr(mesh, "n_points", 0) <= 0:
                skipped.append(f"{first_surface['label']}/{second_surface['label']}: no closed volume between these surfaces")
                continue
            meshes.append(mesh)
        if len(surface_grids) % 2:
            warnings.append(f"Fill Between ignored unpaired surface: {surface_grids[-1]['label']}")
        return meshes

    def _surface_grids_to_filled_stl_mesh(
        self,
        x_grid: np.ndarray,
        y_grid: np.ndarray,
        first_z: np.ndarray,
        second_z: np.ndarray,
    ):
        x_grid = np.asarray(x_grid, dtype=float)
        y_grid = np.asarray(y_grid, dtype=float)
        first_z = np.asarray(first_z, dtype=float)
        second_z = np.asarray(second_z, dtype=float)
        if x_grid.shape != y_grid.shape or x_grid.shape != first_z.shape or first_z.shape != second_z.shape:
            raise ValueError("Fill Between needs paired surfaces with matching x/y grids.")
        valid_points = np.isfinite(x_grid) & np.isfinite(y_grid) & np.isfinite(first_z) & np.isfinite(second_z)
        if valid_points.shape[0] < 2 or valid_points.shape[1] < 2:
            return None
        lower_z = np.minimum(first_z, second_z)
        upper_z = np.maximum(first_z, second_z)
        rows, columns = x_grid.shape
        upper_points = np.column_stack((x_grid.reshape(-1), y_grid.reshape(-1), upper_z.reshape(-1)))
        lower_points = np.column_stack((x_grid.reshape(-1), y_grid.reshape(-1), lower_z.reshape(-1)))
        points = np.vstack((upper_points, lower_points))
        lower_offset = rows * columns

        def upper_id(i: int, j: int) -> int:
            return i * columns + j

        def lower_id(i: int, j: int) -> int:
            return lower_offset + i * columns + j

        cell_valid = (
            valid_points[:-1, :-1]
            & valid_points[1:, :-1]
            & valid_points[1:, 1:]
            & valid_points[:-1, 1:]
        )
        faces: list[int] = []

        def add_quad(a: int, b: int, c: int, d: int):
            faces.extend([4, a, b, c, d])

        for i in range(rows - 1):
            for j in range(columns - 1):
                if not bool(cell_valid[i, j]):
                    continue
                u00 = upper_id(i, j)
                u10 = upper_id(i + 1, j)
                u11 = upper_id(i + 1, j + 1)
                u01 = upper_id(i, j + 1)
                l00 = lower_id(i, j)
                l10 = lower_id(i + 1, j)
                l11 = lower_id(i + 1, j + 1)
                l01 = lower_id(i, j + 1)
                add_quad(u00, u10, u11, u01)
                add_quad(l01, l11, l10, l00)
                if i == 0 or not bool(cell_valid[i - 1, j]):
                    add_quad(u00, u01, l01, l00)
                if i == rows - 2 or not bool(cell_valid[i + 1, j]):
                    add_quad(u10, l10, l11, u11)
                if j == 0 or not bool(cell_valid[i, j - 1]):
                    add_quad(u00, l00, l10, u10)
                if j == columns - 2 or not bool(cell_valid[i, j + 1]):
                    add_quad(u01, u11, l11, l01)
        if not faces:
            return None
        mesh = pv.PolyData(points, np.asarray(faces, dtype=np.int64)).triangulate().clean()
        try:
            mesh.clear_data()
        except Exception:
            pass
        return self._fill_mesh_holes(mesh) if self._stl_watertight else mesh

    def _surface_grid_to_stl_mesh(self, x_grid: np.ndarray, y_grid: np.ndarray, z_grid: np.ndarray):
        valid = np.isfinite(x_grid) & np.isfinite(y_grid) & np.isfinite(z_grid)
        if not valid.any():
            return None
        safe_z = np.where(valid, z_grid, np.nanmedian(z_grid[valid]))
        grid = pv.StructuredGrid(np.asarray(x_grid, dtype=float), np.asarray(y_grid, dtype=float), np.asarray(safe_z, dtype=float))
        mesh = self._extract_volume_surface(grid).triangulate().clean()
        try:
            mesh.clear_data()
        except Exception:
            pass
        thickness = max(0.0, float(self._stl_thickness))
        if thickness > 0:
            mesh = mesh.extrude((0.0, 0.0, -thickness), capping=bool(self._stl_watertight)).triangulate().clean()
        elif self._stl_watertight:
            mesh = self._fill_mesh_holes(mesh)
        return mesh

    def _build_curve_stl_mesh(self, equations: list[tuple[str, str]], variables: list[AdvancedVariable]):
        aliases = self._equation_aliases(equations)
        equation_context = {}
        meshes = []
        warnings = []
        skipped = []
        parametric_components: dict[str, np.ndarray] = {}
        parametric_sweep = None
        for index, (label, expression) in enumerate(equations):
            try:
                equation_variables = self._variables_for_equation_domain(variables, self._equation_domain(index))
                sweep_name = self._sweep_name(equation_variables)
                result = evaluate_advanced_plot(
                    expression,
                    equation_variables,
                    sweep_name,
                    samples=max(80, self._stl_resolution * 8),
                    context_overrides=equation_context,
                    callable_aliases=aliases,
                    angle_unit=self._angle_unit(),
                )
                symbol = advanced_equation_symbol(label)
                if symbol:
                    equation_context[symbol] = result.y_values
                if not self._equation_visible(index):
                    continue
                axis_name = self._parametric_axis_name(label) if self._equation_type() == "Parametric Curve" else None
                if axis_name:
                    parametric_components[axis_name] = result.y_values
                    parametric_sweep = result.x_values
                    continue
                values = np.where(self._equation_range_mask(index, result.y_values), result.y_values, np.nan)
                mesh = self._curve_points_to_stl_mesh(np.column_stack((result.x_values, values, np.zeros_like(result.x_values))))
                if mesh is not None and getattr(mesh, "n_points", 0) > 0:
                    meshes.append(mesh)
            except Exception as exc:
                skipped.append(f"{label}: {exc}")
        if {"x", "y"}.issubset(parametric_components):
            x_values = parametric_components["x"]
            y_values = parametric_components["y"]
            z_values = parametric_components.get("z", np.zeros_like(x_values))
            length = min(len(x_values), len(y_values), len(z_values), len(parametric_sweep) if parametric_sweep is not None else len(x_values))
            mesh = self._curve_points_to_stl_mesh(np.column_stack((x_values[:length], y_values[:length], z_values[:length])))
            if mesh is not None and getattr(mesh, "n_points", 0) > 0:
                meshes.append(mesh)
        if not meshes:
            raise ValueError("No curve STL mesh could be generated. " + (" | ".join(skipped) if skipped else ""))
        if skipped:
            warnings.append("Skipped equations: " + " | ".join(skipped))
        return self._combine_stl_meshes(meshes), warnings

    @staticmethod
    def _parametric_axis_name(label: str) -> str | None:
        text = str(label or "").strip().lower()
        if text.startswith("x("):
            return "x"
        if text.startswith("y("):
            return "y"
        if text.startswith("z("):
            return "z"
        return None

    def _curve_points_to_stl_mesh(self, points: np.ndarray):
        points = np.asarray(points, dtype=float)
        finite = np.isfinite(points).all(axis=1)
        points = points[finite]
        if len(points) < 2:
            return None
        radius = max(float(self._stl_thickness) / 2.0, 1.0e-6)
        line = pv.Spline(points, len(points))
        return line.tube(radius=radius, n_sides=24, capping=bool(self._stl_watertight)).triangulate().clean()

    @staticmethod
    def _combine_stl_meshes(meshes: list):
        combined = meshes[0]
        for mesh in meshes[1:]:
            combined = combined.merge(mesh)
        return combined.triangulate().clean()

    def _mesh_from_implicit_grid(self, grid, finite_values: np.ndarray, iso: float, thickness: float):
        if thickness > 0:
            lower = iso - thickness / 2.0
            upper = iso + thickness / 2.0
            if upper < float(np.nanmin(finite_values)) or lower > float(np.nanmax(finite_values)):
                return None
            volume = grid.threshold([lower, upper], scalars="F")
            mesh = self._extract_volume_surface(volume).triangulate().clean()
            return self._fill_mesh_holes(mesh)
        if iso < float(np.nanmin(finite_values)) or iso > float(np.nanmax(finite_values)):
            return None
        mesh = grid.contour(isosurfaces=[float(iso)], scalars="F").triangulate().clean()
        return self._fill_mesh_holes(mesh)

    @staticmethod
    def _extract_volume_surface(volume):
        try:
            return volume.extract_surface(algorithm="dataset_surface")
        except TypeError:
            return volume.extract_surface()

    @staticmethod
    def _fill_mesh_holes(mesh):
        if mesh is None or getattr(mesh, "n_points", 0) <= 0:
            return mesh
        try:
            return mesh.fill_holes(1.0e9).clean()
        except Exception:
            return mesh

    @staticmethod
    def _mesh_open_edge_count(mesh) -> int:
        if mesh is None or getattr(mesh, "n_points", 0) <= 0:
            return 0
        try:
            edges = mesh.extract_feature_edges(
                boundary_edges=True,
                feature_edges=False,
                manifold_edges=False,
                non_manifold_edges=False,
            )
            return int(getattr(edges, "n_cells", 0))
        except Exception:
            return 0

    def _redraw_pyvista_implicit(self, variables: list[AdvancedVariable], *, preserve_view: bool = False):
        self.plot_stack.setCurrentWidget(self.pyvista_widget)
        if pv is None or self.pyvista_plotter is None:
            self.status.setText("Implicit surfaces need PyVistaQt and a desktop graphics context.")
            return
        plotter = self.pyvista_plotter
        previous_camera = plotter.camera_position if preserve_view else None
        plotter.clear()
        plotter.set_background("white")
        visible_equations = self._visible_equation_rows()
        if not visible_equations:
            self.status.setText("No visible implicit equations.")
            plotter.render()
            return
        iso = float(self.implicit_iso_spin.value())
        thickness = max(0.0, float(self.implicit_thickness_spin.value()))
        iso_values = [iso] if thickness <= 0 else [iso - thickness / 2.0, iso + thickness / 2.0]
        meshes_added = 0
        first_result = None
        status_parts = []
        skipped_parts = []
        aliases = self._equation_aliases([(label, expression) for _row, label, expression in visible_equations])
        equation_context = {}
        point_context = {}
        for row, label, expression in visible_equations:
            try:
                domain = self._equation_domain(row)
                implicit_variables = self._implicit_variables_for_domain(variables, domain)
                result = evaluate_advanced_implicit(
                    expression,
                    implicit_variables,
                    samples=self._implicit_resolution(),
                    context_overrides=equation_context,
                    point_context_overrides=point_context,
                    callable_aliases=aliases,
                    angle_unit=self._angle_unit(),
                )
                if first_result is None:
                    first_result = result
                values = np.where(np.isfinite(result.values), result.values, np.nan)
                values = self._apply_implicit_domain(values, result, domain)
                symbol = advanced_equation_symbol(label)
                if symbol:
                    equation_context[symbol] = values
                    point_context[symbol] = result.point_value
                finite_values = values[np.isfinite(values)]
                if finite_values.size <= 0:
                    continue
                grid = self._pyvista_implicit_grid(result, values)
                for iso_value in iso_values:
                    if iso_value < float(np.nanmin(finite_values)) or iso_value > float(np.nanmax(finite_values)):
                        continue
                    mesh = grid.contour(isosurfaces=[float(iso_value)], scalars="F")
                    if getattr(mesh, "n_points", 0) <= 0:
                        continue
                    plotter.add_mesh(
                        mesh,
                        color=self._equation_rgb_color(row),
                        opacity=1.0,
                        smooth_shading=True,
                        show_edges=True,
                        edge_color="#1E293B",
                        line_width=0.7,
                        ambient=0.28,
                        diffuse=0.78,
                        specular=0.18,
                    )
                    meshes_added += 1
                status_parts.append(f"{label}: F={result.point_value:.4g}")
            except Exception as exc:
                skipped_parts.append(f"{label}: {exc}")
        if meshes_added <= 0:
            suffix = f" Skipped: {' | '.join(skipped_parts)}" if skipped_parts else ""
            self.status.setText(f"No implicit iso surface in the current x/y/z ranges.{suffix}")
            plotter.render()
            return
        result = first_result
        plotter.show_grid(
            xtitle=result.x_name,
            ytitle=result.y_name,
            ztitle=result.z_name,
            color="#64748B",
            grid="back",
            location="outer",
            font_size=9,
        )
        plotter.add_axes(
            xlabel=result.x_name,
            ylabel=result.y_name,
            zlabel=result.z_name,
            color="#475569",
            line_width=1,
        )
        self._add_pyvista_scene_axes(plotter)
        self._apply_pyvista_camera(previous_camera=previous_camera)
        plotter.render()
        self.status.setText(
            f"Implicit: iso={iso:.4g}, thickness={thickness:.4g}, grid={self._implicit_resolution()} | "
            + " | ".join([*status_parts, *( [f"Skipped: {' | '.join(skipped_parts)}"] if skipped_parts else [] )])
        )

    @staticmethod
    def _implicit_variables_for_domain(variables: list[AdvancedVariable], domain: dict) -> list[AdvancedVariable]:
        clean_domain = AdvancedEquationDialog._clean_equation_domain(domain)
        by_name = {variable.name: variable for variable in variables}
        resolved: dict[str, AdvancedVariable] = dict(by_name)
        for axis in ("x", "y", "z"):
            base = by_name.get(axis) or AdvancedVariable(name=axis, minimum=-10.0, maximum=10.0, current=0.0)
            axis_domain = clean_domain.get(axis) or {}
            minimum = float(axis_domain.get("min", base.minimum))
            maximum = float(axis_domain.get("max", base.maximum))
            if minimum > maximum:
                minimum, maximum = maximum, minimum
            if maximum <= minimum:
                maximum = minimum + 1.0
            current = min(max(float(axis_domain.get("current", base.current)), minimum), maximum)
            resolved[axis] = AdvancedVariable(
                name=axis,
                minimum=minimum,
                maximum=maximum,
                current=current,
                minimum_inclusive=bool(axis_domain.get("min_inclusive", base.minimum_inclusive)),
                maximum_inclusive=bool(axis_domain.get("max_inclusive", base.maximum_inclusive)),
            )
        return list(resolved.values())

    @staticmethod
    def _apply_implicit_domain(values: np.ndarray, result, domain: dict) -> np.ndarray:
        clean_domain = AdvancedEquationDialog._clean_equation_domain(domain)
        if not clean_domain:
            return values
        mask = np.ones(values.shape, dtype=bool)
        axes = {
            "x": np.asarray(result.x_values, dtype=float)[:, None, None],
            "y": np.asarray(result.y_values, dtype=float)[None, :, None],
            "z": np.asarray(result.z_values, dtype=float)[None, None, :],
        }
        for axis, axis_values in axes.items():
            axis_domain = clean_domain.get(axis) or {}
            if "min" in axis_domain:
                if bool(axis_domain.get("min_inclusive", True)):
                    mask &= axis_values >= float(axis_domain["min"])
                else:
                    mask &= axis_values > float(axis_domain["min"])
            if "max" in axis_domain:
                if bool(axis_domain.get("max_inclusive", True)):
                    mask &= axis_values <= float(axis_domain["max"])
                else:
                    mask &= axis_values < float(axis_domain["max"])
        return np.where(mask, values, np.nan)

    @staticmethod
    def _add_pyvista_scene_axes(plotter):
        try:
            plotter.add_bounding_box(color="#94A3B8", line_width=0.8)
        except Exception:
            return

    @staticmethod
    def _pyvista_implicit_grid(result, values: np.ndarray):
        dimensions = values.shape
        spacing = (
            float(result.x_values[1] - result.x_values[0]) if len(result.x_values) > 1 else 1.0,
            float(result.y_values[1] - result.y_values[0]) if len(result.y_values) > 1 else 1.0,
            float(result.z_values[1] - result.z_values[0]) if len(result.z_values) > 1 else 1.0,
        )
        origin = (float(result.x_values[0]), float(result.y_values[0]), float(result.z_values[0]))
        grid_class = getattr(pv, "ImageData", None) or getattr(pv, "UniformGrid")
        grid = grid_class(dimensions=dimensions, spacing=spacing, origin=origin)
        grid.point_data["F"] = np.asarray(values, dtype=float).ravel(order="F")
        return grid

    def _apply_pyvista_camera(self, *, previous_camera=None):
        if self.pyvista_plotter is None:
            return
        plotter = self.pyvista_plotter
        if previous_camera is not None:
            plotter.camera_position = previous_camera
            self._apply_pyvista_projection(plotter)
            try:
                plotter.reset_camera_clipping_range()
            except AttributeError:
                pass
            return
        plotter.reset_camera()
        bounds = plotter.bounds
        spans = np.array(
            [
                float(bounds[1] - bounds[0]),
                float(bounds[3] - bounds[2]),
                float(bounds[5] - bounds[4]),
            ],
            dtype=float,
        )
        center = np.array(
            [
                float((bounds[0] + bounds[1]) / 2.0),
                float((bounds[2] + bounds[3]) / 2.0),
                float((bounds[4] + bounds[5]) / 2.0),
            ],
            dtype=float,
        )
        distance = max(float(np.nanmax(np.where(np.isfinite(spans), spans, 0.0))), 1.0) * 2.5
        elevation = np.deg2rad(float(self._matplot_view_elev))
        azimuth = np.deg2rad(float(self._matplot_view_azim))
        direction = np.array(
            [
                np.cos(elevation) * np.cos(azimuth),
                np.cos(elevation) * np.sin(azimuth),
                np.sin(elevation),
            ],
            dtype=float,
        )
        norm = float(np.linalg.norm(direction))
        if norm <= 0:
            direction = np.array([1.0, -1.0, 0.5], dtype=float)
            norm = float(np.linalg.norm(direction))
        direction = direction / norm
        view_up = (0.0, 1.0, 0.0) if abs(float(direction[2])) > 0.92 else (0.0, 0.0, 1.0)
        position = center + direction * distance
        plotter.camera_position = (tuple(position), tuple(center), view_up)
        self._apply_pyvista_projection(plotter)
        try:
            plotter.reset_camera_clipping_range()
        except AttributeError:
            pass

    def _apply_pyvista_projection(self, plotter):
        camera = getattr(plotter, "camera", None)
        if camera is None:
            return
        try:
            if self._graph_perspective_enabled:
                camera.parallel_projection_off()
            else:
                camera.parallel_projection_on()
        except Exception:
            try:
                camera.parallel_projection = not bool(self._graph_perspective_enabled)
            except Exception:
                pass

    def _redraw_matplot_surface(self, equations: list[tuple[str, str]], variables: list[AdvancedVariable], x_name: str, y_name: str, *, preserve_view: bool = False):
        self.plot_stack.setCurrentWidget(self.matplot_canvas)
        previous_limits = None
        if preserve_view and self.matplot_figure.axes:
            previous_axes = self.matplot_figure.axes[0]
            if hasattr(previous_axes, "get_xlim3d"):
                previous_limits = (previous_axes.get_xlim3d(), previous_axes.get_ylim3d(), previous_axes.get_zlim3d())
        if preserve_view:
            self.matplot_canvas.setUpdatesEnabled(False)
        self.matplot_figure.clear()
        self.matplot_figure.patch.set_facecolor("#FFFFFF")
        axes = self.matplot_figure.add_subplot(111, projection="3d")
        sample_count = SURFACE_SAMPLE_COUNT
        edge_color = "#64748B" if sample_count <= 45 else "#FFFFFF"
        line_width = 0.22 if sample_count <= 45 else 0.12
        status_parts = []
        first_result = None
        aliases = self._equation_aliases(equations)
        equation_context = {}
        point_context = {}
        show_point = self._show_graph_point()
        skipped_parts = []
        for index, (label, expression) in enumerate(equations):
            try:
                equation_variables = self._variables_for_equation_domain(variables, self._equation_domain(index))
                result = evaluate_advanced_surface(
                    expression,
                    equation_variables,
                    x_name,
                    y_name,
                    samples=sample_count,
                    context_overrides=equation_context,
                    point_context_overrides=point_context,
                    callable_aliases=aliases,
                    angle_unit=self._angle_unit(),
                )
            except Exception as exc:
                skipped_parts.append(f"{label}: {exc}")
                continue
            z_values = np.where(np.isfinite(result.z_grid), result.z_grid, np.nan)
            symbol = advanced_equation_symbol(label)
            if symbol:
                equation_context[symbol] = z_values
                point_context[symbol] = result.point_z
            if not self._equation_visible(index):
                continue
            range_mask = self._equation_range_mask(index, z_values)
            filtered_z_values = np.where(range_mask, z_values, np.nan)
            if not np.isfinite(filtered_z_values).any():
                continue
            if first_result is None:
                first_result = result
            color = self._equation_matplotlib_rgba(index)
            surface_kwargs = {"color": color} if len(equations) > 1 else {"cmap": "viridis"}
            axes.plot_surface(
                result.x_grid,
                result.y_grid,
                filtered_z_values,
                edgecolor=edge_color,
                linewidth=line_width,
                antialiased=True,
                alpha=1.0,
                rstride=1,
                cstride=1,
                **surface_kwargs,
            )
            point_label = f"{label}: {result.x_name}={result.point_x:.4g}, {result.y_name}={result.point_y:.4g}, z={result.point_z:.4g}"
            if show_point and bool(self._equation_range_mask(index, np.array([result.point_z]))[0]):
                self._draw_visible_surface_point(axes, result, filtered_z_values, point_label, color=color, offset_index=index)
            status_parts.append(f"{point_label}, {self._equation_range_text(index)}")
        if first_result is None:
            self.matplot_canvas.draw_idle()
            if preserve_view:
                self.matplot_canvas.setUpdatesEnabled(True)
            self.status.setText("No visible equations." + (f" Skipped: {' | '.join(skipped_parts)}" if skipped_parts else ""))
            return
        title = f"{self._equation_type()} example: {first_result.x_name}, {first_result.y_name} -> F"
        axes.set_title(title, fontsize=10, fontweight="semibold", color="#0F172A", pad=10)
        axes.set_xlabel(f"${first_result.x_name}$", labelpad=8, fontsize=9, color="#0F172A")
        axes.set_ylabel(f"${first_result.y_name}$", labelpad=8, fontsize=9, color="#0F172A")
        axes.set_zlabel("$F(x,y)$", labelpad=8, fontsize=9, color="#0F172A")
        axes.set_box_aspect((1.35, 1.0, 0.62))
        axes.view_init(elev=self._matplot_view_elev, azim=self._matplot_view_azim)
        self._apply_matplot_projection(axes)
        if previous_limits is not None:
            axes.set_xlim3d(previous_limits[0])
            axes.set_ylim3d(previous_limits[1])
            axes.set_zlim3d(previous_limits[2])
        axes.grid(True)
        for axis in (axes.xaxis, axes.yaxis, axes.zaxis):
            axis.pane.set_facecolor((0.98, 0.99, 1.0, 1.0))
            axis.pane.set_edgecolor((0.79, 0.86, 0.93, 1.0))
            axis._axinfo["grid"]["color"] = (0.68, 0.74, 0.82, 0.72)
            axis._axinfo["grid"]["linewidth"] = 0.65
        axes.tick_params(axis="both", labelsize=8, colors="#334155", pad=2)
        axes.tick_params(axis="z", labelsize=8, colors="#334155", pad=2)
        self.matplot_figure.subplots_adjust(left=0.02, right=0.96, bottom=0.04, top=0.91)
        self.matplot_canvas.draw_idle()
        if preserve_view:
            self.matplot_canvas.setUpdatesEnabled(True)
        self.status.setText(" | ".join([*status_parts, *( [f"Skipped: {' | '.join(skipped_parts)}"] if skipped_parts else [] )]))

    def _draw_visible_surface_point(self, axes, result, z_values, point_label: str, *, color: str = "#DC2626", offset_index: int = 0):
        finite_z = z_values[np.isfinite(z_values)]
        if finite_z.size:
            z_min = min(float(np.nanmin(finite_z)), float(result.point_z))
            z_max = max(float(np.nanmax(finite_z)), float(result.point_z))
        else:
            z_min = float(result.point_z) - 0.5
            z_max = float(result.point_z) + 0.5
        z_span = max(abs(z_max - z_min), 1.0)
        guide_min = z_min - z_span * 0.015
        guide_max = z_max + z_span * 0.015
        axes.plot(
            [result.point_x, result.point_x],
            [result.point_y, result.point_y],
            [guide_min, guide_max],
            color="#7F1D1D",
            linewidth=1.2,
            alpha=0.75,
            zorder=80,
        )
        axes.scatter(
            [result.point_x],
            [result.point_y],
            [result.point_z],
            color=color,
            edgecolors="#FFFFFF",
            linewidths=1.4,
            s=58,
            depthshade=False,
            zorder=90,
        )

        projected_x, projected_y, _projected_z = proj3d.proj_transform(
            result.point_x,
            result.point_y,
            result.point_z,
            axes.get_proj(),
        )
        display_x, display_y = axes.transData.transform((projected_x, projected_y))
        axes_x, axes_y = axes.transAxes.inverted().transform((display_x, display_y))
        axes.plot(
            [axes_x],
            [axes_y],
            marker="o",
            markersize=11,
            markerfacecolor="#111827",
            markeredgewidth=0,
            linestyle="None",
            transform=axes.transAxes,
            zorder=1000,
            clip_on=False,
        )
        axes.plot(
            [axes_x],
            [axes_y],
            marker="o",
            markersize=8,
            markerfacecolor=color,
            markeredgecolor="#FFFFFF",
            markeredgewidth=1.4,
            linestyle="None",
            transform=axes.transAxes,
            zorder=1001,
            clip_on=False,
        )
        axes.annotate(
            point_label,
            xy=(axes_x, axes_y),
            xycoords="axes fraction",
            xytext=(8, 8 + 14 * int(offset_index)),
            textcoords="offset points",
            color="#111827",
            fontsize=8,
            zorder=1002,
            bbox={"boxstyle": "round,pad=0.18", "fc": "#FFFFFF", "ec": "#CBD5E1", "lw": 0.8, "alpha": 0.92},
        )
