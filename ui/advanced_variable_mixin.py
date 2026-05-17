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
from ui.advanced_constants import *
from ui.advanced_dialog_widgets import (
    AdvancedEquationDelegate,
    ButtonSettingsDialog,
    EquationColorDialog,
    EquationDomainDialog,
    EquationExamplesDialog,
)


class AdvancedVariableMixin:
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

