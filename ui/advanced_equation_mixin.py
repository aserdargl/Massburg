from __future__ import annotations

import json
import os
from functools import partial
from pathlib import Path

import numpy as np
import pyqtgraph as pg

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


class AdvancedEquationMixin:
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
        slider.setTracking(True)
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
        thickness_button = self._make_equation_thickness_direction_button(row)
        thickness_spin = self._make_equation_thickness_spin(0.0, partial(self._on_equation_thickness_changed, row))
        minimum_spin = self._make_equation_range_spin(-10.0, partial(self._on_equation_range_changed, row))
        maximum_spin = self._make_equation_range_spin(10.0, partial(self._on_equation_range_changed, row))
        self._attach_equation_range_context_menu(minimum_spin)
        self._attach_equation_range_context_menu(maximum_spin)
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
        name_item.setData(EQ_ROLE_RANGE_ENABLED, False)
        name_item.setData(EQ_ROLE_THICKNESS, 0.0)
        name_item.setData(EQ_ROLE_THICKNESS_DIRECTION, "middle")
        name_item.setData(EQ_ROLE_THICKNESS_PRECISION, None)
        name_item.setToolTip("Right-click this row for color and active/passive settings")
        name_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        expression_item = QTableWidgetItem(str(expression or "0"))
        expression_item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.equation_table.setCellWidget(row, EQ_COL_THICKNESS_DIRECTION, thickness_button)
        self.equation_table.setCellWidget(row, EQ_COL_THICKNESS, thickness_spin)
        self.equation_table.setItem(row, EQ_COL_MIN_INCLUSIVE, minimum_inclusive_item)
        self.equation_table.setCellWidget(row, EQ_COL_MIN, minimum_spin)
        self.equation_table.setCellWidget(row, EQ_COL_MAX, maximum_spin)
        self.equation_table.setItem(row, EQ_COL_MAX_INCLUSIVE, maximum_inclusive_item)
        self.equation_table.setCellWidget(row, EQ_COL_DOMAIN, domain_button)
        self.equation_table.setItem(row, EQ_COL_NAME, name_item)
        self.equation_table.setItem(row, EQ_COL_EXPRESSION, expression_item)
        self._set_equation_domain(row, self._equation_domain(row))
        self._apply_precision_to_equation_row(row)
        self._apply_precision_to_equation_thickness(row)
        self._apply_equation_row_color(row, color)
        self.equation_table.setRowHeight(row, 25)
        self.equation_table.setCurrentCell(row, EQ_COL_EXPRESSION)
        return row

    def _make_equation_thickness_direction_button(self, row: int) -> QPushButton:
        button = QPushButton()
        button.setObjectName("EquationThicknessDirectionButton")
        button.setProperty("buttonStyleId", "EquationThicknessDirectionButton")
        button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        button.clicked.connect(lambda _checked=False, selected_row=row: self._show_equation_thickness_direction_menu(selected_row))
        self._sync_equation_thickness_direction_button(row, button)
        return button

    def _make_equation_thickness_spin(self, value: float, callback) -> CompactDoubleButtonStepper:
        spin = CompactDoubleButtonStepper(0.0, 1.0e12, float(value))
        spin.setObjectName("AdvancedEquationThicknessSpin")
        spin.setFixedSize(55, 25)
        spin.setContentsMargins(0, 0, 0, 0)
        spin.setToolTip("Equation thickness")
        spin.valueChanged.connect(callback)
        self._apply_precision_to_spin(spin, self._equation_thickness_precision_default())
        return spin

    def _add_next_equation_row(self):
        self._add_equation_row(self._next_equation_label(), "0")
        self._schedule_redraw()

    def _next_equation_label(self) -> str:
        arguments = self._default_equation_label_arguments()
        existing_symbols = {
            advanced_equation_symbol(label)
            for label, _expression in self._equation_entries()
        }
        existing_symbols = {symbol for symbol in existing_symbols if symbol}
        if "F" not in existing_symbols:
            return f"F({arguments})"
        index = 2
        while f"F{index}" in existing_symbols:
            index += 1
        return f"F{index}({arguments})"

    def _default_equation_label_arguments(self) -> str:
        equation_type = self._equation_type()
        if equation_type == "Implicit":
            return "x,y,z"
        if equation_type == "Parametric Curve":
            return "t"
        if equation_type == "Parametric Surface":
            return "u,v"
        if equation_type == "Polar/Cylindrical":
            return "theta"
        if equation_type == "Spherical":
            return "theta,phi"
        variables = [variable.name for variable in self._variables()]
        if self._plot_mode() == "3D" or "y" in variables:
            return "x,y"
        return "x"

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

    def _on_equation_header_clicked(self, column: int):
        if column not in (EQ_COL_MIN_INCLUSIVE, EQ_COL_MIN, EQ_COL_MAX, EQ_COL_MAX_INCLUSIVE):
            return
        any_disabled = any(not self._equation_range_enabled(row) for row in range(self.equation_table.rowCount()))
        self._set_all_equation_ranges_enabled(any_disabled)

    def _show_equation_header_context_menu(self, pos):
        column = self.equation_table.horizontalHeader().logicalIndexAt(pos)
        if column != EQ_COL_THICKNESS:
            return
        menu = QMenu(self.equation_table)
        current = self._equation_thickness_column_precision()
        global_action = menu.addAction(f"Use default precision ({self._equation_thickness_precision_default()})")
        global_action.setCheckable(True)
        global_action.setChecked(current is None)
        global_action.triggered.connect(lambda _checked=False: self._set_all_equation_thickness_precision(None))
        menu.addSeparator()
        for decimals in range(0, 7):
            action = menu.addAction(f"Precision {decimals}")
            action.setCheckable(True)
            action.setChecked(current == decimals)
            action.triggered.connect(lambda _checked=False, value=decimals: self._set_all_equation_thickness_precision(value))
        menu.exec(self.equation_table.horizontalHeader().mapToGlobal(pos))

    def _set_all_equation_ranges_enabled(self, enabled: bool):
        for row in range(self.equation_table.rowCount()):
            item = self.equation_table.item(row, EQ_COL_NAME)
            if item is not None:
                item.setData(EQ_ROLE_RANGE_ENABLED, bool(enabled))
            self._apply_equation_range_enabled_style(row)
        self.status.setText(f"Equation Min/Max {'enabled' if enabled else 'disabled'} for all rows.")
        self._schedule_redraw()

    def _show_equation_context_menu(self, pos):
        item = self.equation_table.itemAt(pos)
        index = self.equation_table.indexAt(pos)
        if item is None and not index.isValid():
            return
        row = item.row() if item is not None else index.row()
        column = item.column() if item is not None else index.column()
        self.equation_table.setCurrentCell(row, column)
        if column == EQ_COL_THICKNESS_DIRECTION:
            self._show_equation_thickness_direction_menu(row, self.equation_table.viewport().mapToGlobal(pos))
            return
        if column == EQ_COL_THICKNESS:
            self._show_equation_thickness_precision_menu(row, self.equation_table.viewport().mapToGlobal(pos))
            return
        if column in (EQ_COL_MIN_INCLUSIVE, EQ_COL_MIN, EQ_COL_MAX, EQ_COL_MAX_INCLUSIVE):
            self._show_equation_range_context_menu(row, self.equation_table.viewport().mapToGlobal(pos))
            return
        menu = QMenu(self.equation_table)
        visible_action = menu.addAction("Set passive" if self._equation_visible(row) else "Set active")
        visible_action.triggered.connect(lambda _checked=False, selected_row=row: self._set_equation_row_visible(selected_row, not self._equation_visible(selected_row)))
        range_action = menu.addAction("Disable Min/Max for this row" if self._equation_range_enabled(row) else "Enable Min/Max for this row")
        range_action.triggered.connect(lambda _checked=False, selected_row=row: self._set_equation_range_enabled(selected_row, not self._equation_range_enabled(selected_row)))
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

    def _attach_equation_range_context_menu(self, spin: CompactDoubleButtonStepper):
        spin.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        spin.customContextMenuRequested.connect(lambda pos, target=spin: self._show_equation_range_spin_context_menu(target, pos))
        field = getattr(spin, "field", None)
        if isinstance(field, QLineEdit):
            field.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            field.customContextMenuRequested.connect(lambda pos, target=spin, child=field: self._show_equation_range_spin_context_menu(target, child.mapTo(target, pos)))

    def _show_equation_range_spin_context_menu(self, spin: CompactDoubleButtonStepper, pos):
        for row in range(self.equation_table.rowCount()):
            for column in (EQ_COL_MIN, EQ_COL_MAX):
                if self.equation_table.cellWidget(row, column) is spin:
                    self.equation_table.setCurrentCell(row, column)
                    self._show_equation_range_context_menu(row, spin.mapToGlobal(pos))
                    return

    def _show_equation_range_context_menu(self, row: int, global_pos):
        if row < 0:
            return
        menu = QMenu(self.equation_table)
        range_action = menu.addAction("Disable Min/Max for this equation" if self._equation_range_enabled(row) else "Enable Min/Max for this equation")
        range_action.triggered.connect(lambda _checked=False, selected_row=row: self._set_equation_range_enabled(selected_row, not self._equation_range_enabled(selected_row)))
        precision_menu = menu.addMenu("Min/Max precision")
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
        menu.exec(global_pos)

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
        self._apply_equation_range_enabled_style(row)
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
        body_name = body.name()
        self.equation_variable_table.setStyleSheet("")
        self.equation_variable_title.setStyleSheet(f"color: {self._equation_plot_qcolor(row).name()};")
        for variable_row in range(self.equation_variable_table.rowCount()):
            for column in range(self.equation_variable_table.columnCount()):
                item = self.equation_variable_table.item(variable_row, column)
                if item is not None:
                    item.setBackground(QBrush(body))
                    item.setForeground(QBrush(QColor("#111827")))
                widget = self.equation_variable_table.cellWidget(variable_row, column)
                if isinstance(widget, (CompactButtonStepper, CompactDoubleButtonStepper)):
                    widget.setStyleSheet(
                        f"""
                        QWidget[compactStepper="true"] {{
                            background: {body_name};
                            border: 1px solid #829792;
                            border-radius: 5px;
                            outline: none;
                        }}
                        QWidget[compactStepper="true"]:hover {{
                            background: {body_name};
                            border-color: #6E8491;
                        }}
                        QLineEdit#CompactStepperField {{
                            background: transparent;
                            border: none;
                            color: #1F2A2E;
                            font-size: 11px;
                            padding: 0 0 1px 1px;
                            margin: 0;
                            selection-background-color: #C9D8D2;
                        }}
                        """
                    )

    @staticmethod
    def _make_equation_bound_item(inclusive: bool, *, lower: bool) -> QTableWidgetItem:
        item = QTableWidgetItem()
        item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        item.setToolTip("Click to include or exclude this range limit")
        AdvancedEquationMixin._set_equation_bound_item_state(item, inclusive, lower=lower)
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

    def _equation_range_enabled(self, row: int) -> bool:
        item = self.equation_table.item(row, EQ_COL_NAME)
        value = item.data(EQ_ROLE_RANGE_ENABLED) if item is not None else True
        return True if value is None else bool(value)

    def _set_equation_range_enabled(self, row: int, enabled: bool):
        item = self.equation_table.item(row, EQ_COL_NAME)
        if item is not None:
            item.setData(EQ_ROLE_RANGE_ENABLED, bool(enabled))
        self._apply_equation_range_enabled_style(row)
        self.status.setText(f"Equation Min/Max {'enabled' if enabled else 'disabled'}.")
        self._schedule_redraw()

    def _apply_equation_range_enabled_style(self, row: int):
        enabled = self._equation_range_enabled(row)
        background = "#FFFFFF" if enabled else "#E5E7EB"
        foreground = "#111827" if enabled else "#6B7280"
        for column in (EQ_COL_MIN_INCLUSIVE, EQ_COL_MIN, EQ_COL_MAX, EQ_COL_MAX_INCLUSIVE):
            item = self.equation_table.item(row, column)
            if item is not None:
                item.setBackground(QBrush(QColor(background)))
                item.setForeground(QBrush(QColor(foreground)))
            widget = self.equation_table.cellWidget(row, column)
            if isinstance(widget, (CompactButtonStepper, CompactDoubleButtonStepper)):
                widget.setEnabled(enabled)
                widget.setStyleSheet(
                    f"""
                    QWidget[compactStepper="true"] {{
                        background: {background};
                        border: 1px solid {'#829792' if enabled else '#CBD5E1'};
                        border-radius: 5px;
                        outline: none;
                    }}
                    QLineEdit#CompactStepperField {{
                        background: transparent;
                        border: none;
                        color: {foreground};
                        font-size: 11px;
                        padding: 0 0 1px 1px;
                        margin: 0;
                        selection-background-color: #C9D8D2;
                    }}
                    """
                )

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
        self._refresh_equation_row_tooltip(row)
        self.status.setText(f"STL role set to {label}.")

    def _equation_row_thickness(self, row: int) -> float | None:
        item = self.equation_table.item(row, EQ_COL_NAME)
        if item is None:
            return None
        spin = self._equation_thickness_spin_at(row)
        if spin is not None:
            try:
                return max(0.0, float(spin.value()))
            except (TypeError, ValueError):
                return 0.0
        value = item.data(EQ_ROLE_THICKNESS)
        if value is None:
            return None
        try:
            return max(0.0, float(value))
        except (TypeError, ValueError):
            return None

    def _equation_effective_thickness(self, row: int, *, fallback: float | None = None) -> float:
        row_value = self._equation_row_thickness(row)
        if row_value is not None and row_value > 0:
            return max(0.0, float(row_value))
        if fallback is None:
            fallback = 0.0
        try:
            return max(0.0, float(fallback))
        except (TypeError, ValueError):
            return 0.0

    def _equation_thickness_direction(self, row: int) -> str:
        item = self.equation_table.item(row, EQ_COL_NAME)
        value = str(item.data(EQ_ROLE_THICKNESS_DIRECTION) if item is not None else "both").strip().lower()
        if value == "both":
            value = "middle"
        return value if value in {"middle", "plus", "minus"} else "middle"

    def _set_equation_thickness_direction(self, row: int, direction: str):
        item = self.equation_table.item(row, EQ_COL_NAME)
        if item is None:
            return
        clean_direction = str(direction or "both").strip().lower()
        if clean_direction == "both":
            clean_direction = "middle"
        if clean_direction not in {"middle", "plus", "minus"}:
            clean_direction = "middle"
        item.setData(EQ_ROLE_THICKNESS_DIRECTION, clean_direction)
        self._sync_equation_thickness_direction_button(row)
        self._refresh_equation_row_tooltip(row)
        self.status.setText(f"Equation thickness direction: {self._thickness_direction_label(clean_direction)}.")
        self._schedule_redraw(preserve_view=True)

    def _set_equation_row_thickness(self, row: int, value: float | None):
        item = self.equation_table.item(row, EQ_COL_NAME)
        if item is None:
            return
        if value is None:
            thickness = 0.0
        else:
            thickness = max(0.0, float(value))
        item.setData(EQ_ROLE_THICKNESS, thickness)
        spin = self._equation_thickness_spin_at(row)
        if spin is not None and abs(float(spin.value()) - thickness) > 1.0e-12:
            spin.blockSignals(True)
            spin.setValue(thickness)
            spin.blockSignals(False)
        label = "none" if thickness <= 0 else f"{thickness:.4g}"
        self._refresh_equation_row_tooltip(row)
        self.status.setText(f"Equation thickness: {label}.")
        self._schedule_redraw(preserve_view=True)

    def _on_equation_thickness_changed(self, row: int, value: float):
        item = self.equation_table.item(row, EQ_COL_NAME)
        if item is not None:
            item.setData(EQ_ROLE_THICKNESS, max(0.0, float(value)))
        self._refresh_equation_row_tooltip(row)
        self._schedule_redraw(preserve_view=True)

    def _equation_thickness_spin_at(self, row: int) -> CompactDoubleButtonStepper | None:
        widget = self.equation_table.cellWidget(row, EQ_COL_THICKNESS)
        return widget if isinstance(widget, CompactDoubleButtonStepper) else None

    def _equation_thickness_precision_default(self) -> int:
        return 4

    def _equation_thickness_precision(self, row: int) -> int | None:
        item = self.equation_table.item(row, EQ_COL_NAME)
        value = item.data(EQ_ROLE_THICKNESS_PRECISION) if item is not None else None
        if value is None or value == "":
            return None
        try:
            return max(0, min(12, int(value)))
        except (TypeError, ValueError):
            return None

    def _equation_thickness_effective_precision(self, row: int) -> int:
        precision = self._equation_thickness_precision(row)
        return self._equation_thickness_precision_default() if precision is None else precision

    def _equation_thickness_column_precision(self) -> int | None:
        values = {self._equation_thickness_precision(row) for row in range(self.equation_table.rowCount())}
        return values.pop() if len(values) == 1 else None

    def _set_equation_thickness_precision(self, row: int, precision: int | None):
        item = self.equation_table.item(row, EQ_COL_NAME)
        if item is None:
            return
        clean_precision = None if precision is None else max(0, min(12, int(precision)))
        item.setData(EQ_ROLE_THICKNESS_PRECISION, clean_precision)
        self._apply_precision_to_equation_thickness(row)
        label = self._equation_thickness_precision_default() if clean_precision is None else clean_precision
        self.status.setText(f"Thickness precision: {label}.")

    def _set_all_equation_thickness_precision(self, precision: int | None):
        for row in range(self.equation_table.rowCount()):
            self._set_equation_thickness_precision(row, precision)
        label = self._equation_thickness_precision_default() if precision is None else max(0, min(12, int(precision)))
        self.status.setText(f"Thickness precision applied to all rows: {label}.")

    def _show_equation_thickness_precision_menu(self, row: int, global_pos):
        menu = QMenu(self.equation_table)
        current = self._equation_thickness_precision(row)
        global_action = menu.addAction(f"Use default precision ({self._equation_thickness_precision_default()})")
        global_action.setCheckable(True)
        global_action.setChecked(current is None)
        global_action.triggered.connect(lambda _checked=False, selected_row=row: self._set_equation_thickness_precision(selected_row, None))
        menu.addSeparator()
        for decimals in range(0, 7):
            action = menu.addAction(f"Precision {decimals}")
            action.setCheckable(True)
            action.setChecked(current == decimals)
            action.triggered.connect(lambda _checked=False, value=decimals, selected_row=row: self._set_equation_thickness_precision(selected_row, value))
        menu.exec(global_pos)

    def _show_equation_thickness_direction_menu(self, row: int, global_pos=None):
        menu = QMenu(self.equation_table)
        current = self._equation_thickness_direction(row)
        for direction, text in self._thickness_direction_choices():
            action = menu.addAction(text)
            action.setCheckable(True)
            action.setChecked(current == direction)
            action.triggered.connect(lambda _checked=False, selected_direction=direction, selected_row=row: self._set_equation_thickness_direction(selected_row, selected_direction))
        if global_pos is None:
            button = self.equation_table.cellWidget(row, EQ_COL_THICKNESS_DIRECTION)
            fallback = self.equation_table.visualRect(self.equation_table.model().index(row, EQ_COL_THICKNESS_DIRECTION)).bottomLeft()
            global_pos = button.mapToGlobal(button.rect().bottomLeft()) if isinstance(button, QPushButton) else self.equation_table.viewport().mapToGlobal(fallback)
        menu.exec(global_pos)

    def _sync_equation_thickness_direction_button(self, row: int, button: QPushButton | None = None):
        if button is None:
            widget = self.equation_table.cellWidget(row, EQ_COL_THICKNESS_DIRECTION)
            button = widget if isinstance(widget, QPushButton) else None
        if button is None:
            return
        direction = self._equation_thickness_direction(row)
        label = {"plus": "+", "middle": "M", "minus": "-"}.get(direction, "M")
        button.setText(label)
        button.setToolTip(f"Thickness direction: {self._thickness_direction_label(direction)}")

    def _thickness_direction_choices(self) -> tuple[tuple[str, str], ...]:
        if self._equation_type() == "Implicit":
            return (("plus", "Outer"), ("middle", "Middle"), ("minus", "Inner"))
        return (("plus", "+Z"), ("middle", "Middle +/-Z"), ("minus", "-Z"))

    def _thickness_direction_label(self, direction: str) -> str:
        clean_direction = str(direction or "middle").strip().lower()
        if clean_direction == "both":
            clean_direction = "middle"
        for direction_key, label in self._thickness_direction_choices():
            if direction_key == clean_direction:
                return label
        return self._thickness_direction_choices()[0][1]

    def _refresh_equation_row_tooltip(self, row: int):
        item = self.equation_table.item(row, EQ_COL_NAME)
        if item is None:
            return
        role = self._equation_stl_role(row)
        role_label = "Auto" if role == "auto" else role.title()
        row_thickness = self._equation_row_thickness(row)
        thickness_label = "None" if row_thickness is None or row_thickness <= 0 else f"{row_thickness:.4g}"
        direction_label = self._thickness_direction_label(self._equation_thickness_direction(row))
        item.setToolTip(f"STL Role: {role_label}. Thickness: {thickness_label}. Direction: {direction_label}. Right-click this row for color, active/passive, precision, and STL role.")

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
        value_array = np.asarray(values, dtype=float)
        if not self._equation_range_enabled(row):
            return np.isfinite(value_array)
        minimum, maximum = self._equation_range(row)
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

    def _apply_precision_to_equation_thickness(self, row: int):
        self._apply_precision_to_spin(self._equation_thickness_spin_at(row), self._equation_thickness_effective_precision(row))

    def _apply_precision_to_variable_row(self, row: int):
        decimals = self._effective_table_row_precision(self.variable_table, row)
        for column in (VAR_COL_MIN, VAR_COL_MAX, VAR_COL_VALUE):
            self._apply_precision_to_spin(self._spin_at(row, column), decimals)

    def _apply_precision_to_equation_variable_row(self, row: int):
        decimals = self._effective_table_row_precision(self.equation_variable_table, row)
        for column in (VAR_COL_MIN, VAR_COL_MAX):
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

