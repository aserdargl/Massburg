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


class AdvancedStateMixin:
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
                    "range_enabled": self._equation_range_enabled(row),
                    "range_min_inclusive": self._equation_bound_inclusive(row, EQ_COL_MIN_INCLUSIVE),
                    "range_max_inclusive": self._equation_bound_inclusive(row, EQ_COL_MAX_INCLUSIVE),
                    "color": self._equation_color(row),
                    "visible": self._equation_visible(row),
                    "precision": self._table_row_precision(self.equation_table, row),
                    "stl_role": self._equation_stl_role(row),
                    "thickness": self._equation_row_thickness(row),
                    "thickness_direction": self._equation_thickness_direction(row),
                    "thickness_precision": self._equation_thickness_precision(row),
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
            "plot_engine": "pyvista",
            "show_point": self._show_graph_point(),
            "show_infill_preview": bool(getattr(self, "_show_infill_preview", False)),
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
                "elev": float(self._graph_view_elev),
                "azim": float(self._graph_view_azim),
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
            "plot_engine": "pyvista",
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
                    thickness = equation.get("thickness")
                    try:
                        self._set_equation_row_thickness(row, 0.0 if thickness is None else max(0.0, float(thickness)))
                    except (TypeError, ValueError):
                        self._set_equation_row_thickness(row, 0.0)
                    thickness_direction = str(equation.get("thickness_direction") or "middle").strip().lower()
                    if thickness_direction == "both":
                        thickness_direction = "middle"
                    name_item.setData(EQ_ROLE_THICKNESS_DIRECTION, thickness_direction if thickness_direction in {"middle", "plus", "minus"} else "middle")
                    thickness_precision = equation.get("thickness_precision")
                    try:
                        name_item.setData(EQ_ROLE_THICKNESS_PRECISION, None if thickness_precision is None else max(0, min(12, int(thickness_precision))))
                    except (TypeError, ValueError):
                        name_item.setData(EQ_ROLE_THICKNESS_PRECISION, None)
                    name_item.setData(EQ_ROLE_RANGE_ENABLED, bool(equation.get("range_enabled", False)))
                self._apply_precision_to_equation_row(row)
                self._apply_precision_to_equation_thickness(row)
                self._sync_equation_thickness_direction_button(row)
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
            self.btn_show_point.setChecked(bool(payload.get("show_point", True)))
            self._show_infill_preview = bool(payload.get("show_infill_preview", getattr(self, "_show_infill_preview", False)))
            if hasattr(self, "btn_infill_preview"):
                self.btn_infill_preview.setChecked(self._show_infill_preview)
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
                self._sync_stl_controls_from_state()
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
                self._graph_view_elev = float(camera.get("elev", self._graph_view_elev))
                self._graph_view_azim = float(camera.get("azim", self._graph_view_azim))
                self._graph_perspective_enabled = bool(camera.get("perspective", False))
                if hasattr(self, "btn_perspective_view"):
                    self.btn_perspective_view.setChecked(self._graph_perspective_enabled)
            except (TypeError, ValueError):
                pass
            self._sync_graph_toolbar_state()
        finally:
            self._applying_state_payload = previous_applying

