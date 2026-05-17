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
from PyQt6.QtCore import QEvent, QSize, Qt, QTimer
from PyQt6.QtGui import QBrush, QColor, QFont, QIcon, QPixmap, QValidator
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
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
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
EQ_COL_PRECISION = 0
EQ_COL_MIN_INCLUSIVE = 1
EQ_COL_MIN = 2
EQ_COL_MAX = 3
EQ_COL_MAX_INCLUSIVE = 4
EQ_COL_COLOR = 5
EQ_COL_VISIBLE = 6
EQ_COL_NAME = 7
EQ_COL_EXPRESSION = 8
EQ_COLORED_COLUMNS = {
    EQ_COL_COLOR,
    EQ_COL_VISIBLE,
    EQ_COL_NAME,
    EQ_COL_EXPRESSION,
}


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
        self._button_styles = self._load_button_styles()
        self._matplot_view_elev = 26
        self._matplot_view_azim = -55
        self._build_ui()
        self._set_dialog_style()
        self._register_button_settings_targets()
        self._apply_button_settings()
        self._add_variable_row("x", -10.0, 10.0, 0.0)
        self._load_saved_advanced_state()
        self._schedule_redraw()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(5)

        layout.addWidget(self._build_studio_header())
        layout.addWidget(self._build_workspace_toolbar())

        self.equation_type_panel = self._build_equation_type_panel()
        layout.addWidget(self.equation_type_panel)

        content_layout = QHBoxLayout()
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(5)

        top = QFrame()
        top.setObjectName("AdvancedPanel")
        top.setFixedWidth(390)
        top.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        top_layout = QVBoxLayout(top)
        top_layout.setContentsMargins(5, 4, 5, 5)
        top_layout.setSpacing(4)

        equation_row = QVBoxLayout()
        equation_row.setContentsMargins(0, 0, 0, 0)
        equation_row.setSpacing(5)
        self.equation_table = QTableWidget(0, 9)
        self.equation_table.setObjectName("AdvancedEquationTable")
        self.equation_table.setHorizontalHeaderLabels(["Prec", "[", "Min", "Max", "]", "C", "V", "Name", "Equation"])
        self.equation_table.verticalHeader().hide()
        self.equation_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectItems)
        self.equation_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.equation_table.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed)
        self.equation_table.horizontalHeader().setMinimumSectionSize(12)
        self.equation_table.setShowGrid(True)
        for column in range(EQ_COL_EXPRESSION):
            self.equation_table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)
        self.equation_table.horizontalHeader().setSectionResizeMode(EQ_COL_EXPRESSION, QHeaderView.ResizeMode.Stretch)
        self.equation_table.setColumnWidth(EQ_COL_PRECISION, 38)
        self.equation_table.setColumnWidth(EQ_COL_MIN_INCLUSIVE, 14)
        self.equation_table.setColumnWidth(EQ_COL_MIN, 55)
        self.equation_table.setColumnWidth(EQ_COL_MAX, 55)
        self.equation_table.setColumnWidth(EQ_COL_MAX_INCLUSIVE, 14)
        self.equation_table.setColumnWidth(EQ_COL_COLOR, 20)
        self.equation_table.setColumnWidth(EQ_COL_VISIBLE, 24)
        self.equation_table.setColumnWidth(EQ_COL_NAME, 55)
        self.equation_table.setMinimumHeight(90)
        self.equation_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.equation_table.setItemDelegate(AdvancedEquationDelegate(self.equation_table))
        self.equation_table.itemChanged.connect(self._on_equation_item_changed)
        self.equation_table.itemClicked.connect(self._on_equation_item_clicked)
        self.equation_table.itemDoubleClicked.connect(self._on_equation_item_double_clicked)
        equation_row.addWidget(self.equation_table)

        equation_buttons = QHBoxLayout()
        equation_buttons.setContentsMargins(0, 0, 0, 0)
        equation_buttons.setSpacing(5)
        self.btn_open_advanced = QPushButton("Open")
        self.btn_open_advanced.setObjectName("ToolWarmButton")
        self.btn_open_advanced.setProperty("buttonStyleId", "OpenButton")
        self.btn_open_advanced.setFixedSize(45, 25)
        self.btn_open_advanced.setToolTip("Open an Advanced setup file")
        self.btn_open_advanced.clicked.connect(self._open_advanced_state)
        self.btn_new_advanced = QPushButton("New")
        self.btn_new_advanced.setObjectName("ToolWarmButton")
        self.btn_new_advanced.setProperty("buttonStyleId", "NewButton")
        self.btn_new_advanced.setFixedSize(45, 25)
        self.btn_new_advanced.setToolTip("Start a new Advanced setup")
        self.btn_new_advanced.clicked.connect(self._new_advanced_state)
        self.engine_group = QButtonGroup(self)
        self.engine_group.setExclusive(True)
        self.btn_matplot_engine = QPushButton("MatPlot")
        self.btn_matplot_engine.setObjectName("ToolWarmButton")
        self.btn_matplot_engine.setProperty("buttonStyleId", "MatPlotEngineButton")
        self.btn_matplot_engine.setFixedSize(65, 25)
        self.btn_matplot_engine.setCheckable(True)
        self.btn_matplot_engine.setChecked(True)
        self.btn_matplot_engine.setToolTip("Use the MatPlot 3D engine")
        self.btn_matplot_engine.clicked.connect(lambda _checked=False: self._schedule_redraw())
        self.btn_pyvista_engine = QPushButton("PyVista")
        self.btn_pyvista_engine.setObjectName("ToolWarmButton")
        self.btn_pyvista_engine.setProperty("buttonStyleId", "PyVistaEngineButton")
        self.btn_pyvista_engine.setFixedSize(65, 25)
        self.btn_pyvista_engine.setCheckable(True)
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
        self.btn_save_advanced = QPushButton("Save")
        self.btn_save_advanced.setObjectName("ToolWarmButton")
        self.btn_save_advanced.setProperty("buttonStyleId", "SaveButton")
        self.btn_save_advanced.setFixedSize(45, 25)
        self.btn_save_advanced.setToolTip("Save this Advanced setup separately")
        self.btn_save_advanced.clicked.connect(self._save_advanced_state)
        self.btn_save_advanced_as = QPushButton("Save As")
        self.btn_save_advanced_as.setObjectName("ToolWarmButton")
        self.btn_save_advanced_as.setProperty("buttonStyleId", "SaveAsButton")
        self.btn_save_advanced_as.setFixedSize(65, 25)
        self.btn_save_advanced_as.setToolTip("Save this Advanced setup to a chosen file")
        self.btn_save_advanced_as.clicked.connect(self._save_advanced_state_as)
        equation_buttons.addWidget(self.btn_add_equation)
        equation_buttons.addWidget(self.btn_remove_equation)
        equation_buttons.addWidget(self.btn_matplot_engine)
        equation_buttons.addWidget(self.btn_pyvista_engine)
        equation_buttons.addWidget(self.btn_show_point)
        equation_buttons.addWidget(self.btn_angle_degree)
        equation_buttons.addWidget(self.btn_angle_radian)
        equation_buttons.addWidget(self.btn_angle_gradian)
        equation_buttons.addStretch(1)
        equation_row.addLayout(equation_buttons)

        top_layout.addLayout(equation_row, 6)
        self._add_equation_row("F(x)", "sin(x)")

        self.variable_table = QTableWidget(0, 6)
        self.variable_table.setObjectName("AdvancedVariableTable")
        self.variable_table.setHorizontalHeaderLabels(["Variable", "Min", "Max", "Value", "Prec", "Slider"])
        self.variable_table.verticalHeader().hide()
        self.variable_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.variable_table.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed)
        self.variable_table.setShowGrid(True)
        self.variable_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.variable_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.variable_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.variable_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.variable_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.variable_table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self.variable_table.setColumnWidth(0, 65)
        self.variable_table.setColumnWidth(1, 55)
        self.variable_table.setColumnWidth(2, 55)
        self.variable_table.setColumnWidth(3, 55)
        self.variable_table.setColumnWidth(4, 45)
        self.variable_table.setColumnWidth(5, 105)
        self.variable_table.setMinimumHeight(90)
        self.variable_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.variable_table.itemChanged.connect(self._on_variable_name_changed)
        top_layout.addWidget(self.variable_table, 5)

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
        controls.addWidget(self.btn_detect)
        controls.addWidget(self.btn_add)
        controls.addWidget(self.btn_remove)
        controls.addSpacing(10)
        controls.addLayout(self._build_graph_mode_toolbar())
        controls.addStretch(1)
        top_layout.addLayout(controls)
        self.implicit_controls = self._build_implicit_controls()
        top_layout.addWidget(self.implicit_controls)

        self._build_graph_view_cluster()
        self._build_graph_arrow_cluster()

        self.help_box = QTextEdit()
        self.help_box.setObjectName("AdvancedHelpBox")
        self.help_box.setReadOnly(True)
        self.help_box.setFixedHeight(165)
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
        graph_help_block.addWidget(self.help_box)
        top_layout.addLayout(graph_help_block)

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
        self.plot_stack.installEventFilter(self)

        self.plot_widget = pg.PlotWidget()
        self.plot_widget.setObjectName("AdvancedQtPlot")
        self.plot_widget.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.plot_widget.installEventFilter(self)
        self.plot_widget.setBackground("#FFFFFF")
        self.plot_widget.showGrid(x=True, y=True, alpha=0.22)
        self.plot_widget.setLabel("left", "y")
        self.plot_widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.plot_curve_items = []
        self.point_items = []
        self.point_labels = []
        self.plot_stack.addWidget(self.plot_widget)

        self.matplot_figure = Figure(figsize=(6, 3), dpi=110)
        self.matplot_canvas = FigureCanvas(self.matplot_figure)
        self.matplot_canvas.setObjectName("AdvancedMatPlot3D")
        self.matplot_canvas.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.matplot_canvas.installEventFilter(self)
        self.matplot_canvas.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.plot_stack.addWidget(self.matplot_canvas)

        self.pyvista_plotter = None
        self.pyvista_widget = self._build_pyvista_widget()
        self.pyvista_widget.setObjectName("AdvancedPyVista3D")
        self.pyvista_widget.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.pyvista_widget.installEventFilter(self)
        self.pyvista_widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.plot_stack.addWidget(self.pyvista_widget)
        plot_area_layout.addWidget(self.plot_stack, 0, 0)

        self.plot_file_toolbar = QFrame()
        self.plot_file_toolbar.setObjectName("AdvancedPlotFileToolbar")
        self.plot_file_toolbar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.plot_file_toolbar.setAutoFillBackground(False)
        plot_file_buttons = QHBoxLayout(self.plot_file_toolbar)
        plot_file_buttons.setContentsMargins(5, 4, 5, 4)
        plot_file_buttons.setSpacing(5)
        plot_file_buttons.addWidget(self.btn_new_advanced)
        plot_file_buttons.addWidget(self.btn_open_advanced)
        plot_file_buttons.addWidget(self.btn_save_advanced)
        plot_file_buttons.addWidget(self.btn_save_advanced_as)
        plot_area_layout.addWidget(self.plot_file_toolbar, 0, 0, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)

        self.plot_camera_toolbar = QFrame()
        self.plot_camera_toolbar.setObjectName("AdvancedPlotCameraToolbar")
        self.plot_camera_toolbar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        plot_camera_buttons = QHBoxLayout(self.plot_camera_toolbar)
        plot_camera_buttons.setContentsMargins(5, 4, 5, 4)
        plot_camera_buttons.setSpacing(5)
        plot_camera_buttons.addWidget(self.graph_view_cluster)
        plot_camera_buttons.addLayout(self._build_graph_detail_toolbar())
        plot_camera_buttons.addWidget(self.graph_arrow_cluster)
        plot_area_layout.addWidget(self.plot_camera_toolbar, 0, 0, Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignRight)
        plot_layout.addWidget(plot_area, 1)

        self.status = QLabel("")
        self.status.setObjectName("AdvancedStatus")
        self.status.setFixedHeight(20)
        plot_layout.addWidget(self.status)

        left_scroll = QScrollArea()
        left_scroll.setObjectName("AdvancedLeftScroll")
        left_scroll.setWidgetResizable(True)
        left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        left_scroll.setWidget(top)
        left_scroll.setFixedWidth(405)
        content_layout.addWidget(left_scroll, 0)
        content_layout.addWidget(plot_panel, 1)
        layout.addLayout(content_layout, 1)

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
        header_layout.setSpacing(8)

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

        for text, style_id, width in (
            ("Science", "HeaderScienceButton", 88),
            ("About", "HeaderAboutButton", 78),
            ("EN", "HeaderEnglishButton", 58),
            ("TR", "HeaderTurkishButton", 58),
        ):
            button = QPushButton(text)
            button.setObjectName("HeaderWarmButton")
            button.setProperty("buttonStyleId", style_id)
            button.setFixedSize(width, 40)
            header_layout.addWidget(button)
        return header

    def _build_workspace_toolbar(self) -> QFrame:
        toolbar = QFrame()
        toolbar.setObjectName("AdvancedWorkspaceToolbar")
        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(8, 7, 8, 7)
        toolbar_layout.setSpacing(8)
        for index, name in enumerate(
            ("Equation", "Explicit", "Implicit", "Parametric", "Polar", "Regions")
        ):
            button = QPushButton(name)
            button.setObjectName("WorkspaceModeButton")
            button.setProperty("buttonStyleId", f"WorkspaceMode_{index + 1}_{name}")
            button.setCheckable(True)
            button.setFixedSize(98, 34)
            if index == 0:
                button.setChecked(True)
            toolbar_layout.addWidget(button)
        toolbar_layout.addStretch(1)
        return toolbar

    def eventFilter(self, watched, event):
        if self._handle_graph_arrow_key_event(watched, event):
            return True
        return super().eventFilter(watched, event)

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
            if self._is_plot_file_button(button):
                button.setGraphicsEffect(None)
            elif bool(entry.get("effect_3d_enabled", False)):
                shadow = QGraphicsDropShadowEffect(button)
                shadow.setBlurRadius(10)
                shadow.setOffset(0, 2)
                shadow.setColor(QColor(15, 23, 42, 70))
                button.setGraphicsEffect(shadow)
            else:
                button.setGraphicsEffect(None)

    def _is_plot_file_button(self, button: QPushButton) -> bool:
        toolbar = getattr(self, "plot_file_toolbar", None)
        return toolbar is not None and button.parentWidget() is toolbar

    def _build_equation_type_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("AdvancedEquationTypePanel")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(5, 4, 5, 5)
        panel_layout.setSpacing(4)

        button_row = QHBoxLayout()
        button_row.setContentsMargins(0, 0, 0, 0)
        button_row.setSpacing(5)
        self.equation_type_group = QButtonGroup(self)
        self.equation_type_group.setExclusive(True)
        self.equation_type_buttons = {}
        for index, (name, _schema) in enumerate(EQUATION_TYPE_DEFINITIONS):
            button = QPushButton(name)
            button.setObjectName("EquationTypeButton")
            style_name = "".join(ch for ch in name if ch.isalnum())
            button.setProperty("buttonStyleId", f"EquationType_{index + 1}_{style_name}")
            button.setCheckable(True)
            button_width = max(72, min(150, 58 + len(name) * 5))
            button.setFixedSize(button_width, 32)
            button.setToolTip(name)
            self.equation_type_group.addButton(button)
            self.equation_type_buttons[name] = button
            button_row.addWidget(button)
        button_row.addStretch(1)
        self.equation_type_buttons["Explicit"].setChecked(True)
        self.equation_type_group.buttonClicked.connect(lambda button: self._set_equation_type(str(button.text())))
        panel_layout.addLayout(button_row)

        self.equation_type_stack = QStackedWidget()
        self.equation_type_stack.setObjectName("AdvancedEquationTypeStack")
        self.equation_type_pages = {}
        for name, schema in EQUATION_TYPE_DEFINITIONS:
            page = QFrame()
            page.setObjectName("AdvancedEquationTypePage")
            page_layout = QHBoxLayout(page)
            page_layout.setContentsMargins(5, 3, 5, 3)
            page_layout.setSpacing(6)
            name_label = QLabel(name)
            name_label.setObjectName("AdvancedEquationTypeName")
            schema_label = QLabel(schema)
            schema_label.setObjectName("AdvancedEquationTypeSchema")
            page_layout.addWidget(name_label)
            page_layout.addWidget(schema_label, 1)
            self.equation_type_stack.addWidget(page)
            self.equation_type_pages[name] = page
        self.equation_type_stack.setFixedHeight(31)
        panel_layout.addWidget(self.equation_type_stack)
        return panel

    def _build_graph_mode_toolbar(self) -> QHBoxLayout:
        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(5, 3, 5, 0)
        toolbar.setSpacing(3)

        self.mode_group = QButtonGroup(self)
        self.mode_group.setExclusive(True)
        self.btn_mode_2d = self._make_graph_toolbar_button("2D", 30, "2D graph", checkable=True)
        self.btn_mode_3d = self._make_graph_toolbar_button("3D", 30, "3D graph", checkable=True)
        self.btn_mode_implicit = self._make_graph_toolbar_button("Implicit", 62, "Implicit F(x,y,z) surface", checkable=True)
        self.btn_mode_2d.setChecked(True)
        self.mode_group.addButton(self.btn_mode_2d)
        self.mode_group.addButton(self.btn_mode_3d)
        self.mode_group.addButton(self.btn_mode_implicit)
        self.mode_group.buttonClicked.connect(lambda _button: self._set_plot_mode())
        toolbar.addWidget(self.btn_mode_2d)
        toolbar.addWidget(self.btn_mode_3d)
        toolbar.addWidget(self.btn_mode_implicit)
        toolbar.addSpacing(4)

        self._sync_graph_toolbar_state()
        return toolbar

    def _angle_unit(self) -> str:
        if getattr(self, "btn_angle_degree", None) is not None and self.btn_angle_degree.isChecked():
            return "degree"
        if getattr(self, "btn_angle_gradian", None) is not None and self.btn_angle_gradian.isChecked():
            return "gradian"
        return "radian"

    def _build_graph_detail_toolbar(self) -> QHBoxLayout:
        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(0, 0, 0, 0)
        toolbar.setSpacing(5)

        self.btn_iso_view = self._make_graph_toolbar_button("ISO", 55, "Isometric view")
        self.btn_iso_view.clicked.connect(lambda _checked=False: self._set_graph_camera_view("iso"))

        self.btn_fit_view = self._make_graph_toolbar_button("Fit", 35, "Center and fit the current graph")
        self.btn_fit_view.clicked.connect(self._fit_current_graph_view)
        self.btn_reset_view = self._make_graph_toolbar_button("Reset", 50, "Reset the current graph view")
        self.btn_reset_view.clicked.connect(self._reset_current_graph_view)
        toolbar.addWidget(self.btn_iso_view, 0, Qt.AlignmentFlag.AlignBottom)
        toolbar.addWidget(self.btn_fit_view, 0, Qt.AlignmentFlag.AlignBottom)
        toolbar.addWidget(self.btn_reset_view, 0, Qt.AlignmentFlag.AlignBottom)

        self._sync_graph_toolbar_state()
        return toolbar

    def _build_implicit_controls(self) -> QWidget:
        panel = QWidget()
        panel.setObjectName("AdvancedImplicitControls")
        layout = QHBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)

        expression_label = QLabel("F(x,y,z)")
        expression_label.setObjectName("AdvancedLabel")
        self.implicit_expression_edit = QLineEdit("sin(x)*cos(y)+sin(y)*cos(z)+sin(z)*cos(x)")
        self.implicit_expression_edit.setObjectName("AdvancedImplicitExpression")
        self.implicit_expression_edit.setToolTip("Implicit equation. TPMS example: sin(x)*cos(y)+sin(y)*cos(z)+sin(z)*cos(x)")
        self.implicit_expression_edit.textChanged.connect(lambda _text: self._schedule_redraw())

        iso_label = QLabel("Iso")
        iso_label.setObjectName("AdvancedLabel")
        self.implicit_iso_spin = CompactDoubleButtonStepper(-1.0e6, 1.0e6, 0.0)
        self.implicit_iso_spin.setObjectName("AdvancedImplicitSpin")
        self.implicit_iso_spin.setDecimals(6)
        self.implicit_iso_spin.setSingleStep(0.1)
        self.implicit_iso_spin.setFixedSize(58, 25)
        self.implicit_iso_spin.valueChanged.connect(lambda _value: self._schedule_redraw())

        thickness_label = QLabel("Thick")
        thickness_label.setObjectName("AdvancedLabel")
        self.implicit_thickness_spin = CompactDoubleButtonStepper(0.0, 1.0e6, 0.0)
        self.implicit_thickness_spin.setObjectName("AdvancedImplicitSpin")
        self.implicit_thickness_spin.setDecimals(6)
        self.implicit_thickness_spin.setSingleStep(0.1)
        self.implicit_thickness_spin.setFixedSize(58, 25)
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

        layout.insertWidget(0, expression_label)
        layout.insertWidget(1, self.implicit_expression_edit, 1)
        layout.insertWidget(2, iso_label)
        layout.insertWidget(3, self.implicit_iso_spin)
        layout.insertWidget(4, thickness_label)
        layout.insertWidget(5, self.implicit_thickness_spin)
        panel.setVisible(False)
        return panel

    def _build_graph_view_cluster(self):
        self.graph_view_cluster = QWidget()
        self.graph_view_cluster.setObjectName("AdvancedGraphViewCluster")
        self.graph_view_cluster.setFixedSize(50, 50)
        cluster_layout = QGridLayout(self.graph_view_cluster)
        cluster_layout.setContentsMargins(0, 0, 0, 0)
        cluster_layout.setHorizontalSpacing(0)
        cluster_layout.setVerticalSpacing(0)
        for label, view_key, tooltip, row, column in (
            ("T", "top", "Top view", 0, 0),
            ("B", "bottom", "Bottom view", 0, 1),
            ("R", "right", "Right side view", 1, 0),
            ("L", "left", "Left side view", 1, 1),
        ):
            button = self._make_graph_toolbar_button(label, 25, tooltip)
            button.clicked.connect(lambda _checked=False, key=view_key: self._set_graph_camera_view(key))
            cluster_layout.addWidget(button, row, column, Qt.AlignmentFlag.AlignCenter)

    def _build_graph_arrow_cluster(self):
        self.graph_arrow_cluster = QWidget()
        self.graph_arrow_cluster.setObjectName("AdvancedGraphArrowCluster")
        self.graph_arrow_cluster.setFixedSize(75, 50)
        arrow_layout = QGridLayout(self.graph_arrow_cluster)
        arrow_layout.setContentsMargins(0, 0, 0, 0)
        arrow_layout.setHorizontalSpacing(0)
        arrow_layout.setVerticalSpacing(0)
        for arrow, row, column, delta_azim, delta_elev, tooltip in (
            ("up", 0, 1, 0, 10, "Rotate view up"),
            ("left", 1, 0, -15, 0, "Rotate view left"),
            ("down", 1, 1, 0, -10, "Rotate view down"),
            ("right", 1, 2, 15, 0, "Rotate view right"),
        ):
            button = self._make_graph_toolbar_button("", 25, tooltip)
            button.setIcon(self._graph_arrow_icon(arrow))
            button.setIconSize(QSize(14, 14))
            button.clicked.connect(lambda _checked=False, az=delta_azim, el=delta_elev: self._nudge_graph_camera_view(az, el))
            arrow_layout.addWidget(button, row, column, Qt.AlignmentFlag.AlignCenter)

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

    @staticmethod
    def _graph_arrow_icon(direction: str) -> QIcon:
        svg_points = {
            "up": "12,6 5,18 19,18",
            "down": "12,18 5,6 19,6",
            "left": "6,12 18,5 18,19",
            "right": "18,12 6,5 6,19",
        }.get(str(direction), "12,6 5,18 19,18")
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">'
            f'<polygon points="{svg_points}" fill="#0F172A" stroke="#0F172A" stroke-width="1" stroke-linejoin="round"/>'
            '<path d="M12 7 L12 17" stroke="#FFFFFF" stroke-width="1.2" stroke-linecap="round" opacity="0.28"/>'
            "</svg>"
        )
        pixmap = QPixmap()
        pixmap.loadFromData(svg.encode("utf-8"), "SVG")
        return QIcon(pixmap)

    def _plot_mode(self) -> str:
        if getattr(self, "btn_mode_implicit", None) is not None and self.btn_mode_implicit.isChecked():
            return "Implicit"
        return "3D" if self.btn_mode_3d.isChecked() else "2D"

    def _equation_type(self) -> str:
        for name, button in getattr(self, "equation_type_buttons", {}).items():
            if button.isChecked():
                return name
        return "Explicit"

    def _set_equation_type(self, name: str, *, schedule: bool = True):
        if name not in getattr(self, "equation_type_buttons", {}):
            name = "Explicit"
        button = self.equation_type_buttons[name]
        button.setChecked(True)
        page = self.equation_type_pages.get(name)
        if page is not None:
            self.equation_type_stack.setCurrentWidget(page)
        if name == "Implicit":
            self.btn_mode_implicit.setChecked(True)
        elif name == "Explicit" and self.btn_mode_implicit.isChecked():
            self.btn_mode_2d.setChecked(True)
        self._sync_graph_toolbar_state()
        if schedule:
            self._schedule_redraw()

    def _on_pyvista_engine_clicked(self, checked: bool):
        self._schedule_redraw()

    def _set_plot_mode(self):
        if self._plot_mode() == "Implicit":
            self._set_equation_type("Implicit", schedule=False)
        elif self._equation_type() == "Implicit":
            self._set_equation_type("Explicit", schedule=False)
        self._sync_graph_toolbar_state()
        self._schedule_redraw()

    def _sync_graph_toolbar_state(self):
        mode = self._plot_mode()
        enabled = mode in {"3D", "Implicit"}
        implicit = mode == "Implicit"
        if hasattr(self, "implicit_controls"):
            self.implicit_controls.setVisible(implicit)
        if hasattr(self, "btn_matplot_engine"):
            self.btn_matplot_engine.setEnabled(enabled and not implicit)
        if hasattr(self, "btn_pyvista_engine"):
            self.btn_pyvista_engine.setEnabled(enabled and self._pyvista_runtime_available())
            if implicit and self._pyvista_runtime_available():
                self.btn_pyvista_engine.setChecked(True)
            if not self._pyvista_runtime_available():
                self.btn_pyvista_engine.setToolTip("PyVistaQt needs a desktop graphics context. Install pyvistaqt and run with the normal Qt platform.")
                self.btn_matplot_engine.setChecked(True)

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

    def _fit_current_graph_view(self):
        current = self.plot_stack.currentWidget()
        if current is self.plot_widget:
            self.plot_widget.enableAutoRange()
        elif current is self.matplot_canvas:
            self._redraw_plot()
        elif current is self.pyvista_widget:
            self._redraw_plot()

    def _reset_current_graph_view(self):
        current = self.plot_stack.currentWidget()
        if current is self.plot_widget:
            self.plot_widget.enableAutoRange()
        elif current is self.matplot_canvas:
            self._set_graph_camera_view("iso")
        elif current is self.pyvista_widget:
            self._set_graph_camera_view("iso")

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
        current = self.plot_stack.currentWidget()
        self._matplot_view_elev = elevation
        self._matplot_view_azim = azimuth
        if current is self.matplot_canvas or current is self.pyvista_widget:
            self._redraw_plot()
        elif self._plot_mode() in {"3D", "Implicit"}:
            self._redraw_plot()

    def _nudge_graph_camera_view(self, delta_azim: float, delta_elev: float):
        self._matplot_view_azim = (self._matplot_view_azim + float(delta_azim)) % 360
        self._matplot_view_elev = max(-90.0, min(90.0, self._matplot_view_elev + float(delta_elev)))
        if self._plot_mode() in {"3D", "Implicit"}:
            self._redraw_plot()

    def _handle_graph_arrow_key_event(self, watched, event) -> bool:
        if event.type() != QEvent.Type.KeyPress:
            return False
        if watched not in (self.plot_stack, self.plot_widget, self.matplot_canvas, self.pyvista_widget):
            return False
        key_map = {
            Qt.Key.Key_Left: (-15, 0),
            Qt.Key.Key_Right: (15, 0),
            Qt.Key.Key_Up: (0, 10),
            Qt.Key.Key_Down: (0, -10),
        }
        step = key_map.get(event.key())
        if step is None:
            return False
        self._nudge_graph_camera_view(*step)
        event.accept()
        return True

    def _set_dialog_style(self):
        self.setStyleSheet(
            """
            QDialog#AdvancedEquationDialog {
                background: #FFF8E8;
                font-family: "Segoe UI";
                font-size: 10pt;
            }
            QFrame#AdvancedStudioHeader {
                background: #123945;
                border: 1px solid #B89C45;
                border-radius: 5px;
            }
            QLabel#AdvancedStudioTitle {
                color: #FFFFFF;
                font-size: 17pt;
                font-weight: 700;
            }
            QLabel#AdvancedStudioSubtitle {
                color: #DDEAF0;
                font-size: 9pt;
            }
            QPushButton#HeaderWarmButton {
                background: #2E5278;
                border: 1px solid rgba(255, 255, 255, 70);
                border-radius: 5px;
                color: #FFFFFF;
                padding: 0;
            }
            QPushButton#HeaderWarmButton:hover {
                background: #3B6593;
            }
            QFrame#AdvancedWorkspaceToolbar,
            QFrame#AdvancedEquationTypePanel {
                background: #FFFDF4;
                border: 1px solid #D8BC67;
                border-radius: 7px;
            }
            QPushButton#WorkspaceModeButton {
                min-height: 34px;
                max-height: 34px;
                border: 1px solid #A8B6C8;
                border-radius: 5px;
                padding: 0;
                background: #F3F7FC;
                color: #111827;
                font-size: 9pt;
            }
            QPushButton#WorkspaceModeButton:hover {
                background: #EAF4FF;
                border-color: #7EA6D9;
            }
            QPushButton#WorkspaceModeButton:checked {
                background: #2F557F;
                border-color: #2F557F;
                color: #FFFFFF;
                font-weight: 600;
            }
            QScrollArea#AdvancedLeftScroll {
                background: transparent;
                border: none;
            }
            QScrollArea#AdvancedLeftScroll > QWidget > QWidget {
                background: transparent;
            }
            QFrame#AdvancedPanel {
                background: #FFFDF4;
                border: 1px solid #D8BC67;
                border-radius: 7px;
            }
            QPushButton#EquationTypeButton {
                min-height: 25px;
                max-height: 25px;
                border: 1px solid #A8B6C8;
                border-radius: 5px;
                padding: 0;
                background: #F3F7FC;
                color: #111827;
                font-size: 9pt;
            }
            QPushButton#EquationTypeButton:hover {
                background: #EAF4FF;
                border-color: #7EA6D9;
            }
            QPushButton#EquationTypeButton:checked {
                background: #DCFCE7;
                border-color: #16A34A;
                color: #166534;
            }
            QStackedWidget#AdvancedEquationTypeStack,
            QFrame#AdvancedEquationTypePage {
                background: transparent;
                border: none;
            }
            QLabel#AdvancedEquationTypeName {
                color: #0F172A;
                font-size: 9pt;
                font-weight: 600;
            }
            QLabel#AdvancedEquationTypeSchema {
                color: #475569;
                font-size: 9pt;
            }
            QLabel#AdvancedLabel,
            QLabel#AdvancedStatus {
                color: #334155;
                font-size: 10pt;
            }
            QDoubleSpinBox#AdvancedSpin,
            QSpinBox#AdvancedPrecision {
                min-height: 25px;
                max-height: 25px;
                border: 1px solid #A8B6C8;
                border-radius: 5px;
                background: #F3F7FC;
                padding: 0;
                margin: 0;
                color: #111827;
                font-size: 11px;
            }
            QDoubleSpinBox#AdvancedSpin::up-button,
            QDoubleSpinBox#AdvancedSpin::down-button,
            QSpinBox#AdvancedPrecision::up-button,
            QSpinBox#AdvancedPrecision::down-button {
                width: 12px;
                padding: 0;
                margin: 0;
            }
            QDoubleSpinBox#AdvancedSpin QLineEdit,
            QSpinBox#AdvancedPrecision QLineEdit {
                padding: 0;
                margin: 0;
                border: none;
            }
            QPushButton#GeometryPreviewObjectButton {
                background: #F3F7FC;
                border: 1px solid #A8B6C8;
                border-radius: 5px;
                color: #111827;
                padding: 0;
                font-size: 9pt;
                font-weight: 400;
            }
            QPushButton#GeometryPreviewObjectButton:hover {
                background: #EAF4FF;
                border-color: #7EA6D9;
            }
            QPushButton#GeometryPreviewObjectButton:pressed {
                background: #D8E4F2;
            }
            QPushButton#GeometryPreviewObjectButton:checked {
                background: #DCFCE7;
                border-color: #16A34A;
                color: #166534;
            }
            QWidget#AdvancedGraphViewCluster,
            QWidget#AdvancedGraphArrowCluster {
                background: transparent;
                border: none;
            }
            QWidget#AdvancedPlotFileToolbar {
                background: rgba(255, 255, 255, 210);
                border: 1px solid #D7E3EE;
                border-radius: 5px;
            }
            QWidget#AdvancedPlotCameraToolbar {
                background: rgba(255, 255, 255, 96);
                border: 1px solid #D7E3EE;
                border-radius: 5px;
            }
            QWidget#AdvancedPlotCameraToolbar QPushButton#GeometryPreviewObjectButton {
                background: rgba(255, 255, 255, 72);
            }
            QWidget#AdvancedPlotCameraToolbar QPushButton#GeometryPreviewObjectButton:hover {
                background: rgba(234, 244, 255, 145);
            }
            QWidget#AdvancedPlotCameraToolbar QPushButton#GeometryPreviewObjectButton:pressed {
                background: rgba(216, 228, 242, 165);
            }
            QWidget#AdvancedPlotCameraToolbar QPushButton#GeometryPreviewObjectButton:checked {
                background: rgba(220, 252, 231, 155);
            }
            QTableWidget#AdvancedVariableTable {
                border: 1px solid #000000;
                border-radius: 5px;
                background: #FFFFFF;
                gridline-color: #000000;
                color: #111827;
                font-size: 10pt;
                padding: 0;
            }
            QTableWidget#AdvancedVariableTable::item {
                padding: 0;
                margin: 0;
            }
            QTableWidget#AdvancedEquationTable {
                border: 1px solid #000000;
                border-radius: 5px;
                background: #FFFFFF;
                gridline-color: #000000;
                color: #111827;
                font-size: 10pt;
                padding: 0;
            }
            QTableWidget#AdvancedEquationTable::item {
                padding: 0;
                margin: 0;
            }
            QTableWidget#AdvancedEquationTable::item:selected {
                background: #F1F5F9;
                color: #111827;
            }
            QTableWidget#AdvancedEquationTable QHeaderView::section {
                background: #EAF4FB;
                border: 0;
                border-right: 1px solid #000000;
                border-bottom: 1px solid #000000;
                padding: 0;
                color: #334155;
                font-size: 10pt;
                font-weight: 600;
            }
            QTableWidget#AdvancedVariableTable QHeaderView::section {
                background: #EAF4FB;
                border: 0;
                border-right: 1px solid #000000;
                border-bottom: 1px solid #000000;
                padding: 0;
                color: #334155;
                font-size: 10pt;
                font-weight: 600;
            }
            QTextEdit#AdvancedHelpBox {
                border: 1px solid #D7E3EE;
                border-radius: 5px;
                background: #FFFFFF;
                color: #334155;
                font-size: 10pt;
                padding: 4px 6px;
            }
            QWidget#AdvancedImplicitControls {
                background: transparent;
                border: none;
            }
            QLineEdit#AdvancedImplicitExpression {
                border: 1px solid #D7E3EE;
                border-radius: 5px;
                background: #FFFFFF;
                color: #111827;
                min-height: 23px;
                padding: 0 6px;
            }
            QSlider::groove:horizontal {
                height: 5px;
                border-radius: 2px;
                background: #D7E3EE;
            }
            QSlider::handle:horizontal {
                width: 12px;
                height: 12px;
                margin: -4px 0;
                border-radius: 5px;
                background: #2563EB;
            }
            QPushButton#ToolWarmButton {
                min-height: 25px;
                max-height: 25px;
                border: 1px solid #A8B6C8;
                border-radius: 5px;
                padding: 0;
                background: #F3F7FC;
                color: #111827;
                font-size: 9pt;
            }
            QPushButton#ToolWarmButton:hover {
                background: #EAF4FF;
                border-color: #7EA6D9;
            }
            QPushButton#ToolWarmButton:pressed {
                background: #D8E4F2;
            }
            """
        )

    def _add_variable_row(self, name: str, minimum: float, maximum: float, current: float):
        row = self.variable_table.rowCount()
        self.variable_table.insertRow(row)
        item = QTableWidgetItem(name)
        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        self.variable_table.setItem(row, 0, item)
        self.variable_table.setCellWidget(row, 1, self._make_spin(minimum, partial(self._on_range_changed, row)))
        self.variable_table.setCellWidget(row, 2, self._make_spin(maximum, partial(self._on_range_changed, row)))
        self.variable_table.setCellWidget(row, 3, self._make_spin(current, partial(self._on_current_changed, row)))
        precision = CompactButtonStepper(0, 12, 0)
        precision.setObjectName("AdvancedPrecision")
        precision.setFixedSize(45, 25)
        precision.setToolTip("Decimal precision for this variable")
        precision.valueChanged.connect(partial(self._on_precision_changed, row))
        self.variable_table.setCellWidget(row, 4, precision)
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(0, SLIDER_STEPS)
        slider.setTracking(True)
        slider.valueChanged.connect(partial(self._on_slider_changed, row))
        self.variable_table.setCellWidget(row, 5, slider)
        self.variable_table.setRowHeight(row, ADVANCED_STEPPER_HEIGHT)
        self._sync_slider_from_current(row)
        self._schedule_redraw()

    def _add_equation_row(self, label: str, expression: str):
        row = self.equation_table.rowCount()
        self.equation_table.insertRow(row)
        precision = CompactButtonStepper(0, 12, 0)
        precision.setObjectName("AdvancedEquationPrecision")
        precision.setFixedSize(38, 25)
        precision.setToolTip("Decimal precision for this function range")
        precision.valueChanged.connect(partial(self._on_equation_precision_changed, row))
        minimum_spin = self._make_equation_range_spin(-10.0, partial(self._on_equation_range_changed, row))
        maximum_spin = self._make_equation_range_spin(10.0, partial(self._on_equation_range_changed, row))
        minimum_inclusive_item = self._make_equation_bound_item(True, lower=True)
        maximum_inclusive_item = self._make_equation_bound_item(True, lower=False)
        color = self._color_to_rgba_text(self._default_equation_color(row))
        color_item = QTableWidgetItem("")
        color_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
        color_item.setData(Qt.ItemDataRole.UserRole, color)
        color_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        color_item.setToolTip("Click to choose this function color")
        visible_item = QTableWidgetItem("")
        visible_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
        visible_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        visible_item.setToolTip("Show or hide this function")
        visible_font = QFont()
        visible_font.setPointSize(11)
        visible_font.setBold(True)
        visible_item.setFont(visible_font)
        self._set_equation_visible_item_state(visible_item, True)
        name_item = QTableWidgetItem(str(label or f"F(x{row})"))
        name_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        expression_item = QTableWidgetItem(str(expression or "0"))
        expression_item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.equation_table.setCellWidget(row, EQ_COL_PRECISION, precision)
        self.equation_table.setItem(row, EQ_COL_MIN_INCLUSIVE, minimum_inclusive_item)
        self.equation_table.setCellWidget(row, EQ_COL_MIN, minimum_spin)
        self.equation_table.setCellWidget(row, EQ_COL_MAX, maximum_spin)
        self.equation_table.setItem(row, EQ_COL_MAX_INCLUSIVE, maximum_inclusive_item)
        self.equation_table.setItem(row, EQ_COL_COLOR, color_item)
        self.equation_table.setItem(row, EQ_COL_VISIBLE, visible_item)
        self.equation_table.setItem(row, EQ_COL_NAME, name_item)
        self.equation_table.setItem(row, EQ_COL_EXPRESSION, expression_item)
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
        self._schedule_redraw()

    def _on_equation_item_clicked(self, item: QTableWidgetItem):
        if item.column() in (EQ_COL_MIN_INCLUSIVE, EQ_COL_MAX_INCLUSIVE):
            self._toggle_equation_bound_item(item)
            self._schedule_redraw()
            return
        if item.column() == EQ_COL_COLOR:
            self._choose_equation_row_color(item)
            return
        if item.column() != EQ_COL_VISIBLE:
            return
        self._set_equation_visible_item_state(item, not self._equation_visible(item.row()))
        self._schedule_redraw()

    def _on_equation_item_double_clicked(self, item: QTableWidgetItem):
        if item.column() != EQ_COL_COLOR:
            return
        self._choose_equation_row_color(item)

    def _choose_equation_row_color(self, item: QTableWidgetItem):
        dialog = EquationColorDialog(self._equation_qcolor(item.row()), self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        color = self._color_to_rgba_text(dialog.selected_color())
        if dialog.apply_to_all():
            for row in range(self.equation_table.rowCount()):
                color_item = self.equation_table.item(row, EQ_COL_COLOR)
                if color_item is not None:
                    color_item.setData(Qt.ItemDataRole.UserRole, color)
                self._apply_equation_row_color(row, color)
        else:
            item.setData(Qt.ItemDataRole.UserRole, color)
            self._apply_equation_row_color(item.row(), color)
        self._schedule_redraw()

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
        color_item = self.equation_table.item(row, EQ_COL_COLOR)
        if color_item is not None:
            color_item.setForeground(QBrush(accent_opaque))
        for column in (EQ_COL_MIN_INCLUSIVE, EQ_COL_MAX_INCLUSIVE):
            item = self.equation_table.item(row, column)
            if item is not None:
                item.setForeground(QBrush(accent_opaque))
                font = item.font()
                font.setBold(True)
                item.setFont(font)
        visible_item = self.equation_table.item(row, EQ_COL_VISIBLE)
        if visible_item is not None:
            visible_item.setForeground(QBrush(accent_opaque if self._equation_visible(row) else QColor("#94A3B8")))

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

    @staticmethod
    def _set_equation_visible_item_state(item: QTableWidgetItem, visible: bool):
        item.setData(Qt.ItemDataRole.UserRole, bool(visible))
        item.setText("on" if visible else "-")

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
        item = self.equation_table.item(row, EQ_COL_VISIBLE)
        return item is None or bool(item.data(Qt.ItemDataRole.UserRole))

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
        item = self.equation_table.item(row, EQ_COL_COLOR)
        return self._color_from_text(str(item.data(Qt.ItemDataRole.UserRole) if item is not None else ""), row)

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

    def _equation_precision_at(self, row: int) -> CompactButtonStepper | None:
        widget = self.equation_table.cellWidget(row, EQ_COL_PRECISION)
        return widget if isinstance(widget, CompactButtonStepper) else None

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

    def _on_equation_precision_changed(self, row: int, value: int):
        decimals = max(0, min(12, int(value)))
        for column in (EQ_COL_MIN, EQ_COL_MAX):
            spin = self._equation_range_spin_at(row, column)
            if spin is not None:
                spin.setDecimals(12)
                spin.setSingleStep(10 ** (-decimals) if decimals else 1.0)
        self._schedule_redraw()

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
            range_precision = self._equation_precision_at(row)
            range_minimum, range_maximum = self._equation_range(row)
            equations.append(
                {
                    "label": str(label_item.text() if label_item is not None else "F(x)").strip() or "F(x)",
                    "expression": str(expression_item.text() if expression_item is not None else "0").strip() or "0",
                    "range_precision": int(range_precision.value()) if range_precision is not None else 0,
                    "range_min": range_minimum,
                    "range_max": range_maximum,
                    "range_min_inclusive": self._equation_bound_inclusive(row, EQ_COL_MIN_INCLUSIVE),
                    "range_max_inclusive": self._equation_bound_inclusive(row, EQ_COL_MAX_INCLUSIVE),
                    "color": self._equation_color(row),
                    "visible": self._equation_visible(row),
                }
            )
        variables = []
        for row in range(self.variable_table.rowCount()):
            name_item = self.variable_table.item(row, 0)
            precision = self._precision_at(row)
            minimum, maximum, current = self._row_values(row)
            variables.append(
                {
                    "name": str(name_item.text() if name_item is not None else f"x{row}").strip() or f"x{row}",
                    "minimum": minimum,
                    "maximum": maximum,
                    "current": current,
                    "precision": int(precision.value()) if precision is not None else 0,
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
            "implicit": {
                "expression": self._implicit_expression(),
                "iso": float(self.implicit_iso_spin.value()),
                "thickness": float(self.implicit_thickness_spin.value()),
                "resolution": self._implicit_resolution(),
            },
            "camera": {"elev": float(self._matplot_view_elev), "azim": float(self._matplot_view_azim)},
        }

    def _write_advanced_state_to_path(self, path: Path):
        try:
            path.write_text(json.dumps(self._advanced_state_payload(), ensure_ascii=False, indent=2), encoding="utf-8")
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
        self._apply_advanced_state_payload(payload)
        self._schedule_redraw()
        self.status.setText(f"Advanced opened: {path.name}")

    def _new_advanced_state(self):
        self._apply_advanced_state_payload(
            {
                "version": ADVANCED_STATE_VERSION,
                "equations": [{"label": "F(x)", "expression": "sin(x)"}],
                "variables": [{"name": "x", "minimum": -10.0, "maximum": 10.0, "current": 0.0, "precision": 0}],
                "angle_unit": "radian",
                "equation_type": "Explicit",
                "plot_mode": "2D",
                "plot_engine": "matplot",
                "show_point": True,
                "implicit": {
                    "expression": "sin(x)*cos(y)+sin(y)*cos(z)+sin(z)*cos(x)",
                    "iso": 0.0,
                    "thickness": 0.0,
                    "resolution": IMPLICIT_RESOLUTION_PRESETS["Med"],
                },
                "camera": {"elev": 26.0, "azim": -55.0},
            }
        )
        self._schedule_redraw()
        self.status.setText("New Advanced setup.")

    def _load_saved_advanced_state(self):
        path = self._advanced_state_path()
        if not path.exists():
            return
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return
        if isinstance(payload, dict):
            self._apply_advanced_state_payload(payload)

    def _apply_advanced_state_payload(self, payload: dict):
        equations = payload.get("equations") if isinstance(payload.get("equations"), list) else []
        variables = payload.get("variables") if isinstance(payload.get("variables"), list) else []
        self.equation_table.setRowCount(0)
        for index, equation in enumerate(equations or [{"label": "F(x)", "expression": "sin(x)"}]):
            if not isinstance(equation, dict):
                continue
            row = self._add_equation_row(str(equation.get("label") or "F(x)"), str(equation.get("expression") or "0"))
            range_precision = self._equation_precision_at(row)
            if range_precision is not None:
                range_precision.setValue(max(0, min(12, int(equation.get("range_precision", 0) or 0))))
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
            color_item = self.equation_table.item(row, EQ_COL_COLOR)
            if color_item is not None:
                color_item.setData(Qt.ItemDataRole.UserRole, color)
            self._apply_equation_row_color(row, color)
            visible_item = self.equation_table.item(row, EQ_COL_VISIBLE)
            if visible_item is not None:
                self._set_equation_visible_item_state(visible_item, bool(equation.get("visible", True)))
        if self.equation_table.rowCount() <= 0:
            self._add_equation_row("F(x)", "sin(x)")

        self.variable_table.setRowCount(0)
        for variable in variables or [{"name": "x", "minimum": -10.0, "maximum": 10.0, "current": 0.0, "precision": 0}]:
            if not isinstance(variable, dict):
                continue
            try:
                row = self.variable_table.rowCount()
                self._add_variable_row(
                    str(variable.get("name") or f"x{row}"),
                    float(variable.get("minimum", -10.0)),
                    float(variable.get("maximum", 10.0)),
                    float(variable.get("current", 0.0)),
                )
                precision = self._precision_at(row)
                if precision is not None:
                    precision.setValue(max(0, min(12, int(variable.get("precision", 0) or 0))))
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
        self.btn_mode_implicit.setChecked(plot_mode == "Implicit")
        self.btn_mode_3d.setChecked(plot_mode == "3D")
        self.btn_mode_2d.setChecked(not self.btn_mode_3d.isChecked() and not self.btn_mode_implicit.isChecked())
        equation_type = str(payload.get("equation_type") or ("Implicit" if plot_mode == "Implicit" else "Explicit"))
        self._set_equation_type(equation_type, schedule=False)
        use_pyvista = str(payload.get("plot_engine") or "").strip().casefold() == "pyvista" or bool(payload.get("pyvista", False))
        self.btn_pyvista_engine.setChecked(use_pyvista and self._pyvista_runtime_available())
        self.btn_matplot_engine.setChecked(not self.btn_pyvista_engine.isChecked())
        self.btn_show_point.setChecked(bool(payload.get("show_point", True)))
        implicit = payload.get("implicit") if isinstance(payload.get("implicit"), dict) else {}
        self.implicit_expression_edit.setText(str(implicit.get("expression") or "sin(x)*cos(y)+sin(y)*cos(z)+sin(z)*cos(x)"))
        try:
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
        except (TypeError, ValueError):
            pass
        self._sync_graph_toolbar_state()

    def _make_spin(self, value: float, callback) -> CompactDoubleButtonStepper:
        spin = CompactDoubleButtonStepper(-1.0e12, 1.0e12, float(value))
        spin.setObjectName("AdvancedSpin")
        spin.setDecimals(12)
        spin.setSingleStep(1.0)
        spin.setFixedSize(55, 25)
        spin.setContentsMargins(0, 0, 0, 0)
        spin.valueChanged.connect(callback)
        return spin

    def _make_equation_range_spin(self, value: float, callback) -> CompactDoubleButtonStepper:
        spin = CompactDoubleButtonStepper(-1.0e12, 1.0e12, float(value))
        spin.setObjectName("AdvancedEquationRangeSpin")
        spin.setDecimals(12)
        spin.setSingleStep(1.0)
        spin.setFixedSize(55, 25)
        spin.setContentsMargins(0, 0, 0, 0)
        spin.setToolTip("Function value drawing range")
        spin.valueChanged.connect(callback)
        return spin

    @staticmethod
    def _advanced_stepper_style_sheet(selector: str) -> str:
        return plotter_stepper_style_sheet(selector)

    def _variable_name_at(self, row: int) -> str:
        item = self.variable_table.item(row, 0)
        return str(item.text() if item is not None else "").strip()

    def _spin_at(self, row: int, column: int) -> CompactDoubleButtonStepper | None:
        widget = self.variable_table.cellWidget(row, column)
        return widget if isinstance(widget, CompactDoubleButtonStepper) else None

    def _precision_at(self, row: int) -> CompactButtonStepper | None:
        widget = self.variable_table.cellWidget(row, 4)
        return widget if isinstance(widget, CompactButtonStepper) else None

    def _slider_at(self, row: int) -> QSlider | None:
        widget = self.variable_table.cellWidget(row, 5)
        return widget if isinstance(widget, QSlider) else None

    def _row_values(self, row: int) -> tuple[float, float, float]:
        minimum = self._spin_at(row, 1).value()
        maximum = self._spin_at(row, 2).value()
        current = self._spin_at(row, 3).value()
        return minimum, maximum, current

    def _set_current_value(self, row: int, value: float):
        spin = self._spin_at(row, 3)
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

    def _on_precision_changed(self, row: int, value: int):
        decimals = max(0, min(12, int(value)))
        for column in (1, 2, 3):
            spin = self._spin_at(row, column)
            if spin is not None:
                spin.setDecimals(12)
                spin.setSingleStep(10 ** (-decimals) if decimals else 1.0)
        self._schedule_redraw()

    def _on_slider_changed(self, row: int, value: int):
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

    def _show_graph_point(self) -> bool:
        button = getattr(self, "btn_show_point", None)
        return bool(button is None or button.isChecked())

    def _on_variable_name_changed(self, item: QTableWidgetItem):
        if item.column() == 0:
            self._schedule_redraw()

    def _variables(self) -> list[AdvancedVariable]:
        variables = []
        seen = set()
        for row in range(self.variable_table.rowCount()):
            raw = {
                "name": self._variable_name_at(row),
                "minimum": self._spin_at(row, 1).value(),
                "maximum": self._spin_at(row, 2).value(),
                "current": self._spin_at(row, 3).value(),
            }
            variable = clean_advanced_variable(raw)
            if variable.name in seen:
                raise ValueError(f"Duplicate variable: {variable.name}")
            seen.add(variable.name)
            variables.append(variable)
        return variables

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
            variables = self._variables()
            angle_unit = self._angle_unit()
            self._sync_graph_toolbar_state()
            if self._plot_mode() == "Implicit":
                self._redraw_pyvista_implicit(variables)
                return
            equations = self._equation_entries()
            if self._plot_mode() == "3D":
                x_name = self._sweep_name(variables)
                y_name = self._surface_y_name(variables, x_name)
                if not y_name:
                    raise ValueError("3D requires at least two variables.")
                if self.btn_pyvista_engine.isChecked():
                    self._redraw_pyvista_surface(equations, variables, x_name, y_name)
                    return
                self._redraw_matplot_surface(equations, variables, x_name, y_name)
                return
            self.plot_stack.setCurrentWidget(self.plot_widget)
            preserve_view = bool(self._preserve_plot_view_on_redraw)
            previous_view_range = self.plot_widget.viewRange() if preserve_view else None
            self.plot_widget.setUpdatesEnabled(False)
            self._clear_2d_plot_items()
            status_parts = []
            aliases = self._equation_aliases(equations)
            equation_context = {}
            first_visible_result = None
            show_point = self._show_graph_point()
            try:
                for index, (label, expression) in enumerate(equations):
                    result = evaluate_advanced_plot(
                        expression,
                        variables,
                        self._sweep_name(variables),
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
                    curve = self.plot_widget.plot(result.x_values, y_values, pen=pg.mkPen(color, width=2))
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
                self.plot_widget.setLabel("bottom", first_visible_result.sweep_name if first_visible_result is not None else self._sweep_name(variables))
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
            self._clear_2d_plot_items()
            self.matplot_figure.clear()
            self.matplot_canvas.draw_idle()
            self.status.setText(str(exc))

    def _redraw_pyvista_surface(self, equations: list[tuple[str, str]], variables: list[AdvancedVariable], x_name: str, y_name: str):
        self.plot_stack.setCurrentWidget(self.pyvista_widget)
        if pv is None or self.pyvista_plotter is None:
            self.status.setText("PyVistaQt needs a desktop graphics context. Use the normal app window to test this 3D engine.")
            return
        plotter = self.pyvista_plotter
        plotter.clear()
        plotter.set_background("white")
        status_parts = []
        first_result = None
        aliases = self._equation_aliases(equations)
        equation_context = {}
        point_context = {}
        show_point = self._show_graph_point()
        for index, (label, expression) in enumerate(equations):
            result = evaluate_advanced_surface(
                expression,
                variables,
                x_name,
                y_name,
                samples=SURFACE_SAMPLE_COUNT,
                context_overrides=equation_context,
                point_context_overrides=point_context,
                callable_aliases=aliases,
                angle_unit=self._angle_unit(),
            )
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
            self.status.setText("No visible equations.")
            return
        plotter.show_grid(
            xtitle=first_result.x_name,
            ytitle=first_result.y_name,
            ztitle="F(x)",
            color="#334155",
            grid="back",
            location="outer",
            font_size=10,
        )
        plotter.add_axes(
            xlabel=first_result.x_name,
            ylabel=first_result.y_name,
            zlabel="F(x)",
            color="#0F172A",
            line_width=2,
        )
        self._add_pyvista_scene_axes(plotter)
        self._apply_pyvista_camera()
        plotter.render()
        self.status.setText(" | ".join(status_parts))

    def _implicit_resolution(self) -> int:
        for button in getattr(self, "implicit_resolution_buttons", {}).values():
            if button.isChecked():
                return int(button.property("implicitResolution") or IMPLICIT_RESOLUTION_PRESETS["Med"])
        return IMPLICIT_RESOLUTION_PRESETS["Med"]

    def _implicit_expression(self) -> str:
        return str(self.implicit_expression_edit.text() if hasattr(self, "implicit_expression_edit") else "").strip() or "0"

    def _redraw_pyvista_implicit(self, variables: list[AdvancedVariable]):
        self.plot_stack.setCurrentWidget(self.pyvista_widget)
        if pv is None or self.pyvista_plotter is None:
            self.status.setText("Implicit surfaces need PyVistaQt and a desktop graphics context.")
            return
        plotter = self.pyvista_plotter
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
        for row, label, expression in visible_equations:
            result = evaluate_advanced_implicit(
                expression,
                variables,
                samples=self._implicit_resolution(),
                angle_unit=self._angle_unit(),
            )
            if first_result is None:
                first_result = result
            values = np.where(np.isfinite(result.values), result.values, np.nan)
            finite_values = values[np.isfinite(values)]
            if finite_values.size <= 0:
                continue
            grid = self._pyvista_implicit_grid(result, values)
            for iso_value in iso_values:
                if not bool(self._equation_range_mask(row, np.array([iso_value]))[0]):
                    continue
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
            status_parts.append(f"{label}: F={result.point_value:.4g}, {self._equation_range_text(row)}")
        if meshes_added <= 0:
            self.status.setText("No implicit iso surface in the current x/y/z ranges.")
            plotter.render()
            return
        result = first_result
        plotter.show_grid(
            xtitle=result.x_name,
            ytitle=result.y_name,
            ztitle=result.z_name,
            color="#334155",
            grid="back",
            location="outer",
            font_size=10,
        )
        plotter.add_axes(
            xlabel=result.x_name,
            ylabel=result.y_name,
            zlabel=result.z_name,
            color="#0F172A",
            line_width=2,
        )
        self._add_pyvista_scene_axes(plotter)
        self._apply_pyvista_camera()
        plotter.render()
        self.status.setText(
            f"Implicit: iso={iso:.4g}, thickness={thickness:.4g}, grid={self._implicit_resolution()} | "
            + " | ".join(status_parts)
        )

    @staticmethod
    def _add_pyvista_scene_axes(plotter):
        try:
            plotter.add_bounding_box(color="#0F172A", line_width=2)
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

    def _apply_pyvista_camera(self):
        if self.pyvista_plotter is None:
            return
        plotter = self.pyvista_plotter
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
        try:
            plotter.reset_camera_clipping_range()
        except AttributeError:
            pass

    def _redraw_matplot_surface(self, equations: list[tuple[str, str]], variables: list[AdvancedVariable], x_name: str, y_name: str):
        self.plot_stack.setCurrentWidget(self.matplot_canvas)
        self.matplot_figure.clear()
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
        for index, (label, expression) in enumerate(equations):
            result = evaluate_advanced_surface(
                expression,
                variables,
                x_name,
                y_name,
                samples=sample_count,
                context_overrides=equation_context,
                point_context_overrides=point_context,
                callable_aliases=aliases,
                angle_unit=self._angle_unit(),
            )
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
            self.status.setText("No visible equations.")
            return
        axes.set_xlabel(first_result.x_name, labelpad=6)
        axes.set_ylabel(first_result.y_name, labelpad=6)
        axes.set_zlabel("F(x)", labelpad=6)
        axes.set_box_aspect((1.35, 1.0, 0.62))
        axes.view_init(elev=self._matplot_view_elev, azim=self._matplot_view_azim)
        axes.grid(True)
        axes.xaxis.pane.set_facecolor((0.96, 0.98, 1.0, 1.0))
        axes.yaxis.pane.set_facecolor((0.96, 0.98, 1.0, 1.0))
        axes.zaxis.pane.set_facecolor((1.0, 1.0, 1.0, 1.0))
        axes.tick_params(axis="both", labelsize=8, colors="#334155")
        axes.tick_params(axis="z", labelsize=8, colors="#334155")
        self.matplot_figure.subplots_adjust(left=0.02, right=0.96, bottom=0.05, top=0.96)
        self.matplot_canvas.draw_idle()
        self.status.setText(" | ".join(status_parts))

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
