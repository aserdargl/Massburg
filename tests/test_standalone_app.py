from __future__ import annotations

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


ADVANCED_SOURCE_FILES = (
    "ui/advanced_dialog.py",
    "ui/advanced_constants.py",
    "ui/advanced_dialog_widgets.py",
    "ui/advanced_stl_mixin.py",
    "ui/advanced_layout_mixin.py",
    "ui/advanced_button_style_mixin.py",
    "ui/advanced_style_mixin.py",
    "ui/advanced_equation_mixin.py",
    "ui/advanced_state_mixin.py",
    "ui/advanced_variable_mixin.py",
    "ui/advanced_render_mixin.py",
)


def advanced_source() -> str:
    return "\n".join((ROOT / relative).read_text(encoding="utf-8") for relative in ADVANCED_SOURCE_FILES)



class StandaloneAppTest(unittest.TestCase):
    def test_main_uses_massburg_identity(self):
        source = (ROOT / "main.py").read_text(encoding="utf-8")

        self.assertIn('APP_NAME = "Maßburg"', source)
        self.assertIn('WINDOWS_APP_ID = "Massburg.Plotter"', source)
        self.assertIn("def _restart_inside_project_env() -> None:", source)
        self.assertIn('env_python = PROJECT_ROOT / "env" / "Scripts" / "python.exe"', source)
        self.assertIn('os.environ["MASSBURG_ENV_RESTARTED"] = "1"', source)
        self.assertIn("os.execv(str(env_python)", source)
        self.assertIn("AdvancedEquationDialog(None)", source)

    def test_no_dataprep_runtime_imports_remain(self):
        combined = "\n".join(
            path.read_text(encoding="utf-8")
            for path in (
                ROOT / "main.py",
                ROOT / "ui" / "advanced_dialog.py",
                ROOT / "advanced_math_service.py",
                ROOT / "formula_evaluator.py",
            )
        )

        for forbidden in (
            "from backend_main",
            "from constants",
            "from data_manager",
            "QSettings(\"DataPrep\"",
        ):
            self.assertNotIn(forbidden, combined)

    def test_advanced_plotter_core_files_exist(self):
        for relative in (
            "ui/advanced_dialog.py",
            "ui/advanced_constants.py",
            "ui/advanced_dialog_widgets.py",
            "ui/advanced_stl_mixin.py",
            "ui/advanced_layout_mixin.py",
            "ui/advanced_button_style_mixin.py",
            "ui/advanced_style_mixin.py",
            "ui/advanced_equation_mixin.py",
            "ui/advanced_state_mixin.py",
            "ui/advanced_variable_mixin.py",
            "ui/advanced_render_mixin.py",
            "advanced_math_service.py",
            "formula_evaluator.py",
            "app_utils.py",
            "widgets.py",
            "assets/spin-up-blue.svg",
            "assets/spin-down-blue.svg",
            "assets/massburg_icon.png",
            "assets/massburg_icon.ico",
        ):
            self.assertTrue((ROOT / relative).exists(), relative)

    def test_global_precision_replaces_variable_precision_column(self):
        source = advanced_source()

        default_tabs = source[source.index("ADVANCED_EXAMPLE_DEFAULTS = {"):source.index("EQ_COL_THICKNESS_DIRECTION = 0")]
        self.assertNotIn('"precision"', default_tabs)
        self.assertIn("self.global_precision_stepper = CompactButtonStepper(0, 12, 0)", source)
        self.assertIn("def __init__(", source)
        self.assertIn("default_domain: dict | None = None", source)
        self.assertIn("same_axes: set[str] | None = None", source)
        self.assertIn("self._precision = max(0, min(12, int(precision)))", source)
        self.assertIn("edit.setText(self._format_value(float(value)))", source)
        self.assertIn("def _format_value(self, value: float) -> str:", source)
        self.assertIn('precision_label = self._make_stepper_label("Prec")', source)
        self.assertIn('iso_label = self._make_stepper_label("Iso")', source)
        self.assertIn('thickness_label = self._make_stepper_label("Thick")', source)
        self.assertIn("self._implicit_iso_precision = 1", source)
        self.assertIn("self._implicit_thickness_precision = 1", source)
        self.assertIn("self.implicit_iso_spin.setDecimals(self._implicit_iso_precision)", source)
        self.assertIn("self.implicit_thickness_spin.setDecimals(self._implicit_thickness_precision)", source)
        self.assertIn("self.implicit_iso_spin.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)", source)
        self.assertIn("self.implicit_thickness_spin.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)", source)
        self.assertIn('lambda pos: self._show_implicit_precision_menu(self.implicit_iso_spin, "iso", pos)', source)
        self.assertIn('lambda pos: self._show_implicit_precision_menu(self.implicit_thickness_spin, "thickness", pos)', source)
        self.assertIn("def _show_implicit_precision_menu(self, spin: CompactDoubleButtonStepper, field: str, position):", source)
        self.assertIn('action = menu.addAction(f"Precision {decimals}")', source)
        self.assertIn("def _set_implicit_field_precision(self, field: str, decimals: int):", source)
        self.assertIn("def _make_stepper_label(self, text: str) -> QLabel:", source)
        self.assertIn('label.setObjectName("AdvancedStepperLabel")', source)
        self.assertIn("label.setFixedHeight(25)", source)
        self.assertIn("label.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight)", source)
        self.assertIn("QLabel#AdvancedStepperLabel", source)
        self.assertIn("layout.insertWidget(0, precision_label)", source)
        self.assertIn("layout.insertWidget(1, self.global_precision_stepper)", source)
        self.assertIn('"precision": self._global_precision()', source)
        self.assertIn('"iso_precision": self._implicit_field_precision("iso")', source)
        self.assertIn('"thickness_precision": self._implicit_field_precision("thickness")', source)
        self.assertIn('payload.get("precision", 0)', source)
        self.assertIn('implicit.get("iso_precision", 1)', source)
        self.assertIn('implicit.get("thickness_precision", 1)', source)
        self.assertIn("def _on_global_precision_changed(self, value: int):", source)
        self.assertIn("def _show_precision_row_menu(self, table: QTableWidget, position):", source)
        self.assertIn('global_action = menu.addAction(f"Use global precision ({self._global_precision()})")', source)
        self.assertIn('action = menu.addAction(f"Precision {decimals}")', source)
        self.assertIn("def _set_table_row_precision(self, table: QTableWidget, row: int, precision: int | None):", source)
        self.assertIn("def _effective_table_row_precision(self, table: QTableWidget, row: int) -> int:", source)
        self.assertIn("def _apply_precision_to_equation_row(self, row: int):", source)
        self.assertIn("def _apply_precision_to_variable_row(self, row: int):", source)
        self.assertIn("def _apply_precision_to_equation_variable_row(self, row: int):", source)
        self.assertIn("def _apply_precision_to_all_numeric_rows(self):", source)
        self.assertIn("self._apply_precision_to_all_numeric_rows()", source)
        self.assertIn("self.variable_table.customContextMenuRequested.connect(lambda pos: self._show_precision_row_menu(self.variable_table, pos))", source)
        self.assertIn("self.equation_variable_table.customContextMenuRequested.connect(lambda pos: self._show_precision_row_menu(self.equation_variable_table, pos))", source)
        self.assertIn('precision_menu = menu.addMenu("Precision")', source)
        self.assertIn("EQ_ROLE_PRECISION", source)
        self.assertIn("VAR_ROLE_PRECISION", source)
        self.assertIn('"precision": self._table_row_precision(self.equation_table, row)', source)
        self.assertIn('"precision": self._table_row_precision(self.variable_table, row)', source)
        self.assertIn('domain[axis]["precision"] = int(precision)', source)
        self.assertIn('axis_domain["precision"] = max(0, min(12, int(raw_axis.get("precision"))))', source)
        numeric_steppers_block = source[source.index("def _numeric_steppers(self) -> list[CompactDoubleButtonStepper]:"):source.index("def _advanced_stepper_style_sheet")]
        self.assertNotIn("implicit_iso_spin", numeric_steppers_block)
        self.assertNotIn("implicit_thickness_spin", numeric_steppers_block)
        self.assertIn('variable.get("precision")', source)
        self.assertNotIn("def _precision_at", source)
        self.assertNotIn("def _on_precision_changed", source)
        self.assertNotIn("AdvancedPrecision", source)
        self.assertNotIn('equation.get("range_precision", 0)', source)
        self.assertNotIn('"range_precision"', source)
        self.assertNotIn("AdvancedEquationPrecision", source)
        self.assertIn("def _next_equation_label(self) -> str:", source)
        self.assertIn("def _default_equation_label_arguments(self) -> str:", source)
        self.assertIn('self._add_equation_row(self._next_equation_label(), "0")', source)
        self.assertIn('return f"F{index}({arguments})"', source)
        self.assertIn('return "x,y"', source)

    def test_implicit_default_uses_mathematical_function_label(self):
        source = (ROOT / "ui" / "advanced_constants.py").read_text(encoding="utf-8")
        defaults = source[source.index('"Implicit": {'):source.index('"Parametric Curve": {')]

        self.assertIn('"label": "F(x,y,z)"', defaults)
        self.assertNotIn('"label": "Gyroid(x,y,z)"', defaults)
        self.assertIn('"expression": "sin(x)*cos(y)+sin(y)*cos(z)+sin(z)*cos(x)"', defaults)

    def test_implicit_coordinate_suffixes_behave_like_axes(self):
        import numpy as np

        from advanced_math_service import AdvancedVariable, evaluate_advanced_implicit

        variables = [
            AdvancedVariable("x", -1.0, 1.0, 0.0),
            AdvancedVariable("y", -1.0, 1.0, 0.0),
            AdvancedVariable("z", -1.0, 1.0, 0.0),
        ]

        result = evaluate_advanced_implicit("x2 + y2 + z2", variables, samples=12)

        self.assertEqual(result.values.shape, (12, 12, 12))
        self.assertGreater(float(np.nanmax(result.values) - np.nanmin(result.values)), 0.0)

    def test_implicit_equations_can_reference_previous_rows(self):
        import numpy as np

        from advanced_math_service import AdvancedVariable, evaluate_advanced_implicit

        variables = [
            AdvancedVariable("x", -1.0, 1.0, 0.0),
            AdvancedVariable("y", -1.0, 1.0, 0.0),
            AdvancedVariable("z", -1.0, 1.0, 0.0),
        ]

        first = evaluate_advanced_implicit("x + y + z", variables, samples=12)
        second = evaluate_advanced_implicit(
            "F1(x,y,z) * x",
            variables,
            samples=12,
            context_overrides={"F1": first.values},
            point_context_overrides={"F1": first.point_value},
            callable_aliases={"F1"},
        )

        self.assertTrue(np.allclose(second.values, first.values * first.x_values[:, None, None]))
        self.assertEqual(second.point_value, 0.0)

    def test_hyperbolic_functions_are_not_variables(self):
        import math

        from advanced_math_service import AdvancedVariable, evaluate_advanced_plot, expression_variable_names

        self.assertEqual(expression_variable_names("sinh(x)+cosh(y)+tanh(z)"), ["x", "y", "z"])
        self.assertEqual(expression_variable_names("arcsinh(x)+asinh(y)+arctanh(z)"), ["x", "y", "z"])

        result = evaluate_advanced_plot(
            "sinh(x)",
            [AdvancedVariable("x", -1.0, 1.0, 0.5)],
            samples=12,
        )

        self.assertAlmostEqual(result.point_y, math.sinh(0.5), places=3)

    def test_variable_open_interval_limits_are_not_sampled(self):
        from advanced_math_service import AdvancedVariable, evaluate_advanced_plot

        variable = AdvancedVariable("x", 0.0, 1.0, 0.5, False, False)
        result = evaluate_advanced_plot("x", [variable], samples=50)

        self.assertGreater(float(result.x_values[0]), 0.0)
        self.assertLess(float(result.x_values[-1]), 1.0)

    def test_stepper_style_draws_visible_arrows_without_svg_assets(self):
        from widgets import plotter_stepper_style_sheet

        style = plotter_stepper_style_sheet("QSpinBox, QDoubleSpinBox")

        self.assertIn("background: #EEF3F1", style)
        self.assertIn("border: 1px solid #9FAEAA", style)
        self.assertIn("font-size: 11px", style)
        self.assertIn("padding: 0;", style)
        self.assertNotIn("padding: 0 14px 1px 1px", style)
        self.assertIn("border-color: #6E8491", style)
        self.assertNotIn("QSpinBox::up-button, QDoubleSpinBox::up-button", style)
        self.assertNotIn("QSpinBox::down-button, QDoubleSpinBox::down-button", style)
        self.assertNotIn("QSpinBox::up-arrow, QDoubleSpinBox::up-arrow", style)
        self.assertNotIn("image: url(", style)
        widgets_source = (ROOT / "widgets.py").read_text(encoding="utf-8")
        self.assertIn("class CompactButtonStepper(QWidget):", widgets_source)
        self.assertIn("class CompactDoubleButtonStepper(CompactButtonStepper):", widgets_source)
        self.assertIn('self.setProperty("compactStepper", True)', widgets_source)
        self.assertIn('QWidget[compactStepper="true"]', widgets_source)
        self.assertIn("border: 1px solid #829792", widgets_source)
        self.assertNotIn("QWidget#CompactStepper {", widgets_source)
        self.assertIn("class _CompactStepperArrow(QLabel):", widgets_source)
        self.assertIn('self.setObjectName("CompactStepper")', widgets_source)
        self.assertIn('QLineEdit#CompactStepperField', widgets_source)
        self.assertIn('up_icon = QIcon(str(asset_dir / "spin-up-blue.svg"))', widgets_source)
        self.assertIn('down_icon = QIcon(str(asset_dir / "spin-down-blue.svg"))', widgets_source)
        self.assertNotIn("class BlueSpinArrowStyle", widgets_source)

    def test_equation_bound_columns_stay_tight(self):
        source = advanced_source()

        self.assertIn('setHorizontalHeaderLabels(["", "t", "[", "Min", "Max", "]", "Min-Max", "Name", "Equation"])', source)
        self.assertIn("self.equation_table = QTableWidget(0, 9)", source)
        self.assertIn("self.variable_table = QTableWidget(0, 7)", source)
        self.assertIn('self.variable_table.setHorizontalHeaderLabels(["Var.", "[", "Min", "Max", "]", "Value", "Slider"])', source)
        self.assertIn('self.equation_variable_table.setHorizontalHeaderLabels(["Var.", "[", "Min", "Max", "]"])', source)
        self.assertNotIn('"Variable", "Min", "Max", "Value", "Prec", "Slider"', source)
        self.assertNotIn('"C", "V"', source)
        self.assertNotIn('"V", "Name"', source)
        self.assertIn("SelectionBehavior.SelectItems", source)
        self.assertIn("self.equation_table.setShowGrid(True)", source)
        self.assertIn("self.variable_table.setShowGrid(True)", source)
        self.assertIn("horizontalHeader().setMinimumSectionSize(12)", source)
        self.assertIn("self.variable_table.horizontalHeader().setMinimumSectionSize(28)", source)
        self.assertIn("self.equation_table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeMode.Interactive)", source)
        self.assertIn("self.variable_table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeMode.Interactive)", source)
        self.assertIn("def _lock_equation_stepper_columns(table: QTableWidget):", source)
        self.assertIn("self._lock_equation_stepper_columns(self.equation_table)", source)
        self.assertIn("for column in (EQ_COL_MIN_INCLUSIVE, EQ_COL_MIN, EQ_COL_MAX, EQ_COL_MAX_INCLUSIVE):", source)
        self.assertNotIn("self.equation_table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)", source)
        self.assertNotIn("self.variable_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)", source)
        self.assertIn("def _lock_variable_stepper_columns(table: QTableWidget):", source)
        self.assertIn("self._lock_variable_stepper_columns(self.variable_table)", source)
        self.assertIn("self._lock_variable_stepper_columns(self.equation_variable_table)", source)
        self.assertIn("header.setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)", source)
        self.assertNotIn("self.equation_table.horizontalHeader().setSectionResizeMode(EQ_COL_EXPRESSION, QHeaderView.ResizeMode.Stretch)", source)
        self.assertIn("setColumnWidth(EQ_COL_MIN_INCLUSIVE, 14)", source)
        self.assertIn("setColumnWidth(EQ_COL_MAX_INCLUSIVE, 14)", source)
        self.assertIn("setColumnWidth(VAR_COL_MIN_INCLUSIVE, 14)", source)
        self.assertIn("setColumnWidth(VAR_COL_MAX_INCLUSIVE, 14)", source)
        self.assertIn("setColumnWidth(EQ_COL_DOMAIN, 62)", source)
        self.assertIn("setColumnWidth(EQ_COL_EXPRESSION, 260)", source)
        self.assertNotIn("setColumnWidth(EQ_COL_MIN_INCLUSIVE, 22)", source)
        self.assertNotIn("setColumnWidth(EQ_COL_MAX_INCLUSIVE, 22)", source)

    def test_equation_table_uses_clean_swatch_only_row_color(self):
        source = advanced_source()

        self.assertIn("gridline-color: #A7B5B0", source)
        self.assertIn("QTableWidget#AdvancedEquationTable {\n                border: 1px solid #111827;", source)
        self.assertIn("QTableWidget#AdvancedVariableTable,\n            QTableWidget#AdvancedEquationVariableTable {\n                border: 1px solid #111827;", source)
        self.assertIn("self.equation_table.setFrameShape(QFrame.Shape.Box)", source)
        self.assertIn("self.variable_table.setFrameShape(QFrame.Shape.Box)", source)
        self.assertIn("self.equation_variable_table.setFrameShape(QFrame.Shape.Box)", source)
        self.assertIn("border-right: 1px solid #A7B5B0", source)
        self.assertIn("border-bottom: 1px solid #A7B5B0", source)
        self.assertIn("QTableWidget#AdvancedEquationTable QHeaderView::section {\n                background: #DFE7E4;", source)
        self.assertNotIn("border-left: 1px solid #000000;", source)
        equation_item_style = source[source.index("QTableWidget#AdvancedEquationTable::item {"):source.index("QTableWidget#AdvancedEquationTable::item:selected")]
        self.assertIn("padding: 0;", equation_item_style)
        self.assertNotIn("border-right", equation_item_style)
        self.assertNotIn("border-bottom", equation_item_style)
        self.assertIn("QTableWidget#AdvancedEquationTable::item:selected", source)
        self.assertIn("painter.fillRect(option.rect, background)", source)
        self.assertIn("EQ_COLORED_COLUMNS = {", source)
        colored_columns = source[source.index("EQ_COLORED_COLUMNS = {"):source.index("VAR_COL_NAME = 0")]
        self.assertIn("row_background = QColor(accent)", source)
        self.assertNotIn("EQ_COL_PRECISION", colored_columns)
        self.assertNotIn("EQ_COL_MIN_INCLUSIVE", colored_columns)
        self.assertNotIn("EQ_COL_MIN", colored_columns)
        self.assertNotIn("EQ_COL_MAX", colored_columns)
        self.assertNotIn("EQ_COL_MAX_INCLUSIVE", colored_columns)
        self.assertNotIn("EQ_COL_DOMAIN", colored_columns)
        self.assertNotIn("EQ_COL_COLOR", source)
        self.assertNotIn("EQ_COL_VISIBLE", source)
        self.assertIn("EQ_COL_NAME", colored_columns)
        self.assertIn("EQ_COL_EXPRESSION", colored_columns)
        self.assertIn("row_fill = self._blend_table_color(row_background, plain_background)", source)
        self.assertIn("background = row_fill if column in EQ_COLORED_COLUMNS else plain_background", source)
        self.assertIn("item.setBackground(QBrush(background))", source)
        self.assertNotIn("item.setText(\"on\" if visible else \"-\")", source)
        self.assertIn("EQ_ROLE_VISIBLE = int(Qt.ItemDataRole.UserRole) + 1", source)
        self.assertIn('visible_action = menu.addAction("Set passive" if self._equation_visible(row) else "Set active")', source)
        self.assertIn('plain_background = QColor("#FFFFFF" if row % 2 == 0 else "#F8FAFC")', source)
        self.assertIn("def _blend_table_color(color: QColor, base: QColor) -> QColor:", source)
        self.assertIn("blended.setAlpha(255)", source)
        self.assertNotIn("color_item", source)
        self.assertNotIn("row_background_css", source)
        self.assertNotIn("_qcolor_to_rgba_css", source)

    def test_popup_menu_checked_indicator_is_small(self):
        source = advanced_source()

        self.assertIn("QMenu::indicator {", source)
        self.assertIn("width: 9px;", source)
        self.assertIn("height: 9px;", source)
        self.assertIn("QMenu::indicator:checked {", source)
        self.assertIn("background: #5B7FA5;", source)
        self.assertIn("border-radius: 4px;", source)

    def test_main_surfaces_do_not_use_old_yellow_palette(self):
        source = advanced_source()

        self.assertIn("QDialog#AdvancedEquationDialog {\n                background: #EEF1F2;", source)
        self.assertIn("QFrame#AdvancedPanel {\n                background: #FAFAF7;", source)
        self.assertIn("border: 1px solid #B8C2BF", source)
        for old_color in ("#FFF8E8", "#FFFDF4", "#D8BC67", "#B89C45"):
            self.assertNotIn(old_color, source)

    def test_pyvista_only_graph_engine_replaces_resolution_path(self):
        source = advanced_source()

        self.assertIn('"plot_engine": "pyvista"', source)
        self.assertIn("self._redraw_pyvista_surface(equations, variables, x_name, y_name, preserve_view=preserve_view)", source)
        self.assertNotIn("self.engine_group", source)
        self.assertIn("samples=SURFACE_SAMPLE_COUNT", source)
        for forbidden in (
            "btn_surface_preview",
            "btn_surface_detail",
            "surface_draw_group",
            "surface_mode",
            "graph_resolution",
            "GRAPH_RESOLUTION",
            "_graph_resolution_samples",
            "_plot_sample_count",
            "graph_resolution_spin",
        ):
            self.assertNotIn(forbidden, source)

    def test_implicit_surface_controls_and_pyvista_contour_path(self):
        source = advanced_source()
        service = (ROOT / "advanced_math_service.py").read_text(encoding="utf-8")

        for equation_type in (
            "Explicit",
            "Implicit",
            "Parametric Curve",
            "Parametric Surface",
            "Polar/Cylindrical",
            "Spherical",
            "Inequality/Region",
            "System/Intersection",
            "Differential/ODE",
        ):
            self.assertIn(equation_type, source)
        self.assertIn("EQUATION_TYPE_DEFINITIONS = (", source)
        self.assertIn("EQUATION_TYPE_BUTTON_LABELS = {", source)
        self.assertIn("self.equation_type_panel = self._build_equation_type_panel()", source)
        self.assertIn('button_scroll.setObjectName("EquationTypeButtonScroll")', source)
        self.assertIn("button_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)", source)
        self.assertIn('button_strip.setObjectName("EquationTypeButtonStrip")', source)
        self.assertIn("button_row.addWidget(button)", source)
        self.assertIn("button_row.addStretch(1)", source)
        self.assertIn('button.setProperty("equationTypeName", name)', source)
        self.assertIn("button.setFixedSize(100, 34)", source)
        self.assertIn("font-size: 9.5pt;", source)
        equation_type_button_block = source[source.index("QPushButton#EquationTypeButton {"):source.index("QPushButton#EquationTypeButton:pressed {")]
        self.assertNotIn("font-weight:", equation_type_button_block)
        for style_id, color in (
            ("EquationType_1_Explicit", "#6E8491"),
            ("EquationType_2_Implicit", "#79728F"),
            ("EquationType_3_ParametricCurve", "#718D73"),
            ("EquationType_4_ParametricSurface", "#668D89"),
            ("EquationType_5_PolarCylindrical", "#A47E58"),
            ("EquationType_6_Spherical", "#8C6F89"),
            ("EquationType_7_InequalityRegion", "#9A6967"),
            ("EquationType_8_SystemIntersection", "#82769E"),
            ("EquationType_9_DifferentialODE", "#678EA0"),
        ):
            self.assertIn(f'QPushButton#EquationTypeButton[buttonStyleId="{style_id}"]', source)
            self.assertIn(f"background: {color};", source)
        for style_id, active_color, active_border in (
            ("EquationType_1_Explicit", "#435E6B", "#D7E4EA"),
            ("EquationType_2_Implicit", "#554E6F", "#E0DBEF"),
            ("EquationType_3_ParametricCurve", "#4C6A4F", "#DDEADC"),
            ("EquationType_4_ParametricSurface", "#426C68", "#D8E9E6"),
            ("EquationType_5_PolarCylindrical", "#7A5736", "#F0E0CC"),
            ("EquationType_6_Spherical", "#674A64", "#EAD9E8"),
            ("EquationType_7_InequalityRegion", "#724846", "#EBD6D5"),
            ("EquationType_8_SystemIntersection", "#5D527B", "#E2DDEF"),
            ("EquationType_9_DifferentialODE", "#416D80", "#D8E8EF"),
        ):
            self.assertIn(f'QPushButton#EquationTypeButton[buttonStyleId="{style_id}"]:checked', source)
            self.assertIn(f"background: {active_color};", source)
            self.assertIn(f"border: 2px solid {active_border};", source)
        self.assertNotIn("QPushButton#EquationTypeButton:checked {\n                background: #465854;", source)
        self.assertIn('self._set_equation_type(str(button.property("equationTypeName") or button.text()), load_example=True)', source)
        self.assertNotIn("self.equation_type_stack = QStackedWidget()", source)
        self.assertNotIn("AdvancedEquationTypeSchema", source)
        self.assertIn("def _equation_type(self) -> str:", source)
        self.assertIn('"equation_type": self._equation_type()', source)
        self.assertIn('equation_type = str(payload.get("equation_type")', source)
        self.assertIn("ADVANCED_EXAMPLE_DEFAULTS = {", source)
        self.assertIn("def _advanced_example_payload(self, equation_type: str) -> dict:", source)
        self.assertIn("load_example: bool = False", source)
        self.assertIn("self._session_equation_states: dict[str, dict] = {}", source)
        self.assertIn('self._active_equation_type = "Explicit"', source)
        self.assertIn("def _remember_session_equation_state(self, name: str | None = None):", source)
        self.assertIn("self._remember_session_equation_state(previous_name)", source)
        self.assertIn("payload = self._session_equation_states.get(name)", source)
        self.assertIn("payload = self._advanced_example_payload(name)", source)
        self.assertIn("self._session_equation_states[state_name] = payload", source)
        self.assertIn("def _advanced_setup_payload(self) -> dict:", source)
        self.assertIn('setup["equation_states"] = states', source)
        self.assertIn("def _apply_advanced_setup_payload(self, payload: dict):", source)
        self.assertIn('states = payload.get("equation_states") if isinstance(payload.get("equation_states"), dict) else {}', source)
        self.assertIn("self._applying_state_payload = True", source)
        self.assertIn("self._applying_state_payload = previous_applying", source)
        self.assertIn("self._session_equation_states.clear()", source)
        self.assertIn('self._apply_advanced_state_payload(self._advanced_example_payload("Explicit"))', source)
        self.assertIn("self._disable_button_default_activation()", source)
        self.assertIn("def _disable_button_default_activation(self):", source)
        self.assertIn("button.setAutoDefault(False)", source)
        self.assertIn("button.setDefault(False)", source)
        self.assertIn("def keyPressEvent(self, event: QKeyEvent):", source)
        self.assertIn("if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):", source)
        self.assertIn("focus.clearFocus()", source)
        self.assertNotIn("self._load_saved_advanced_state()", source)
        self.assertNotIn("def _load_saved_advanced_state", source)
        self.assertIn('if plot_mode == "3D":\n                self.btn_mode_3d.setChecked(True)\n            else:\n                self.btn_mode_2d.setChecked(True)', source)
        for example_type in (
            '"Explicit"',
            '"Implicit"',
            '"Parametric Curve"',
            '"Parametric Surface"',
            '"Polar/Cylindrical"',
            '"Spherical"',
            '"Inequality/Region"',
            '"System/Intersection"',
            '"Differential/ODE"',
        ):
            self.assertIn(f"{example_type}: {{", source)
        self.assertIn('IMPLICIT_RESOLUTION_PRESETS = {"Low": 32, "Med": 48, "High": 64}', source)
        self.assertNotIn('self.btn_mode_implicit = self._make_graph_toolbar_button("Implicit"', source)
        self.assertIn('if self._equation_type() == "Implicit":', source)
        self.assertIn("sin(x)*cos(y)+sin(y)*cos(z)+sin(z)*cos(x)", source)
        self.assertNotIn("self.implicit_expression_edit", source)
        self.assertNotIn("def _build_implicit_controls", source)
        self.assertNotIn("def _implicit_expression", source)
        self.assertNotIn('"expression": self._implicit_expression()', source)
        self.assertIn("self.implicit_iso_spin", source)
        self.assertIn("self.implicit_thickness_spin", source)
        self.assertIn("def _implicit_preview_resolution(self) -> int:", source)
        self.assertIn("samples=self._implicit_preview_resolution()", source)
        self.assertIn("self._schedule_redraw(preserve_view=True)", source)
        self.assertIn('resolution_label.setToolTip("Implicit preview and STL mesh/export resolution")', source)
        self.assertIn("button.setProperty(\"implicitResolution\", samples)", source)
        self.assertIn("self.implicit_generate_cluster = self._build_implicit_generate_cluster()", source)
        self.assertIn("def _build_implicit_generate_cluster(self) -> QFrame:", source)
        self.assertIn("equation_buttons.addWidget(self.implicit_generate_cluster)", source)
        self.assertIn("self.implicit_generate_cluster.setVisible(implicit)", source)
        self.assertIn("Iso is the target value in F(x,y,z)=Iso", source)
        self.assertIn("Thickness draws two nearby iso surfaces around Iso", source)
        self.assertIn('if self._plot_mode() == "Implicit":', source)
        self.assertIn("self._redraw_pyvista_implicit(variables, preserve_view=preserve_view)", source)
        self.assertIn("evaluate_advanced_implicit(", source)
        self.assertIn("skipped_parts = []", source)
        self.assertIn("except Exception as exc:\n                skipped_parts.append(f\"{label}: {exc}\")", source)
        self.assertIn("Skipped: {' | '.join(skipped_parts)}", source)
        self.assertIn("def _visible_equation_rows(self) -> list[tuple[int, str, str]]:", source)
        self.assertIn("visible_equations = self._visible_equation_rows()", source)
        self.assertIn("if not visible_equations:", source)
        self.assertIn("No visible implicit equations.", source)
        self.assertIn("for row, label, expression in visible_equations:", source)
        self.assertIn("color=self._equation_rgb_color(row)", source)
        self.assertNotIn("def _implicit_expression_hidden_by_equation_table(self) -> bool:", source)
        implicit_block = source[source.index("def _redraw_pyvista_implicit"):source.index("def _add_pyvista_scene_axes")]
        self.assertIn("domain = self._equation_domain(row)", implicit_block)
        self.assertIn("implicit_variables = self._implicit_variables_for_domain(variables, domain)", implicit_block)
        self.assertIn("implicit_variables,", implicit_block)
        self.assertIn("skipped_parts = []", implicit_block)
        self.assertIn("except Exception as exc:", implicit_block)
        self.assertNotIn("_equation_range_mask(row, np.array([iso_value]))", implicit_block)
        self.assertNotIn("_equation_range_text(row)", implicit_block)
        self.assertIn("self._sync_equation_range_columns(implicit)", source)
        self.assertIn("def _sync_equation_range_columns(self, implicit: bool):", source)
        self.assertIn("self.equation_table.setColumnHidden(column, bool(implicit))", source)
        self.assertIn("self.equation_table.setColumnHidden(EQ_COL_DOMAIN, not bool(implicit))", source)
        self.assertIn("class EquationDomainDialog(QDialog):", source)
        self.assertIn("domain_button = QPushButton(\"Set\")", source)
        self.assertIn('domain_button.setObjectName("EquationDomainButton")', source)
        self.assertIn("domain_button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)", source)
        self.assertNotIn("domain_button.setFixedSize", source)
        self.assertIn("QPushButton#EquationDomainButton", source)
        self.assertIn("dialog = EquationDomainDialog(", source)
        self.assertIn("default_domain=default_domain", source)
        self.assertIn("same_axes=set(self._shared_domain_axes)", source)
        self.assertIn('same_button = QPushButton("Same")', source)
        self.assertIn('default_button = QPushButton("Def")', source)
        self.assertIn('QPushButton#EquationDomainSameButton:checked', source)
        self.assertIn("background: #D7E3D1;", source)
        self.assertIn("border-color: #6F8F72;", source)
        self.assertIn("color: #244329;", source)
        self.assertNotIn("background: #DCFCE7;", source)
        self.assertNotIn("border-color: #16A34A;", source)
        self.assertIn("def _set_shared_domain_axes(self, axes: set[str], source_domain: dict):", source)
        self.assertIn("def _shared_domain_for_new_equation(self) -> dict:", source)
        self.assertIn('"shared_domain": {', source)
        self.assertIn('self.equation_variable_table = QTableWidget(0, 5)', source)
        self.assertNotIn("self.variable_tables_splitter = QSplitter(Qt.Orientation.Vertical)", source)
        self.assertNotIn('self.variable_tables_splitter.setObjectName("AdvancedVariableTablesSplitter")', source)
        self.assertIn('self.global_variable_title = QLabel("General / fallback variables")', source)
        self.assertIn('self.global_variable_title.setObjectName("AdvancedVariableSectionTitle")', source)
        self.assertIn('variable_separator.setObjectName("AdvancedVariableSeparator")', source)
        self.assertIn('self.equation_variable_title = QLabel("Selected equation variables")', source)
        self.assertIn('self.equation_variable_title.setObjectName("AdvancedVariableSectionTitle")', source)
        self.assertIn('self.equation_variable_table.setObjectName("AdvancedEquationVariableTable")', source)
        self.assertIn("def _sync_equation_variable_panel(self):", source)
        self.assertIn("def _save_equation_variable_panel_to_domain(self):", source)
        self.assertIn("def _variables_for_equation_domain(self, variables: list[AdvancedVariable], domain: dict) -> list[AdvancedVariable]:", source)
        self.assertIn("equation_variables = self._variables_for_equation_domain(variables, self._equation_domain(index))", source)
        self.assertIn("def _label_variable_names(label: str) -> list[str]:", source)
        self.assertNotIn("self.equation_variable_table.setVisible(implicit)", source)
        self.assertNotIn('"current": float(min(max(current, minimum), maximum))', source)
        self.assertIn("current = min(max(float(base.current), minimum), maximum)", source)
        self.assertIn("def _default_equation_domain(self) -> dict:", source)
        self.assertIn("domain_button.clicked.connect(lambda _checked=False, selected_row=row: self._show_equation_domain_dialog(selected_row))", source)
        self.assertIn("def _implicit_variables_for_domain(variables: list[AdvancedVariable], domain: dict) -> list[AdvancedVariable]:", source)
        self.assertIn('base = by_name.get(axis) or AdvancedVariable(name=axis, minimum=-10.0, maximum=10.0, current=0.0)', source)
        self.assertIn("def _apply_implicit_domain(values: np.ndarray, result, domain: dict) -> np.ndarray:", source)
        self.assertIn("values = self._apply_implicit_domain(values, result, domain)", source)
        self.assertIn('"domain": self._equation_domain(row)', source)
        self.assertIn("self._set_equation_domain(row, equation.get(\"domain\") if isinstance(equation.get(\"domain\"), dict) else {})", source)
        self.assertIn("mesh = grid.contour(isosurfaces=[float(iso)], scalars=\"F\")", source)
        self.assertIn("row_thickness = self._equation_effective_thickness(row, fallback=thickness)", source)
        self.assertIn("show_edges=True", source)
        self.assertNotIn("show_edges=False", source)
        self.assertIn('edge_color="#475569"', source)
        self.assertIn("line_width=0.22", source)
        self.assertIn('edge_color="#1E293B"', source)
        self.assertIn("line_width=0.7", source)
        self.assertIn("lower, upper = self._implicit_thickness_bounds(iso, thickness, direction)", source)
        self.assertIn("return iso - thickness, iso", source)
        self.assertIn("return iso, iso + thickness", source)
        self.assertIn("return iso - half, iso + half", source)
        self.assertIn('self.btn_export_stl = QPushButton("Export STL")', source)
        self.assertIn("self.btn_export_stl.clicked.connect(self._export_stl)", source)
        self.assertIn("equation_buttons.addWidget(self._build_stl_control_cluster())", source)
        self.assertIn("def _build_stl_control_cluster(self) -> QFrame:", source)
        self.assertNotIn("self.stl_thickness_spin = CompactDoubleButtonStepper", source)
        self.assertIn("self.stl_resolution_stepper = CompactButtonStepper", source)
        self.assertIn('self.btn_stl_watertight = self._make_graph_toolbar_button("WT"', source)
        self.assertIn('self.btn_stl_fill_between = self._make_graph_toolbar_button("Fill"', source)
        self.assertNotIn("self.stl_thickness_spin.valueChanged.connect(self._set_stl_thickness)", source)
        self.assertIn("self.stl_resolution_stepper.valueChanged.connect(self._set_stl_resolution)", source)
        self.assertIn("self.btn_stl_watertight.toggled.connect(self._set_stl_watertight)", source)
        self.assertIn("self.btn_stl_fill_between.toggled.connect(self._set_stl_fill_between)", source)
        self.assertNotIn("class STLSettingsDialog(QDialog):", source)
        self.assertNotIn("def _show_stl_settings(self):", source)
        self.assertNotIn("self._stl_thickness = 0.2", source)
        self.assertIn("self._stl_watertight = True", source)
        self.assertIn("self._stl_resolution = 70", source)
        self.assertIn("self._stl_fill_between = False", source)
        self.assertIn("self._show_infill_preview = False", source)
        self.assertIn('self.btn_infill_preview = self._make_graph_toolbar_button("Infill"', source)
        self.assertIn("self.btn_infill_preview.toggled.connect(self._set_infill_preview_enabled)", source)
        self.assertIn('"show_infill_preview": bool(getattr(self, "_show_infill_preview", False))', source)
        self.assertIn('payload.get("show_infill_preview"', source)
        self.assertIn("EQ_ROLE_STL_ROLE", source)
        self.assertIn("EQ_ROLE_THICKNESS", source)
        self.assertIn("EQ_ROLE_THICKNESS_DIRECTION", source)
        self.assertIn("EQ_ROLE_THICKNESS_PRECISION", source)
        self.assertIn("EQ_ROLE_RANGE_ENABLED", source)
        self.assertIn('name_item.setData(EQ_ROLE_STL_ROLE, "auto")', source)
        self.assertIn("name_item.setData(EQ_ROLE_RANGE_ENABLED, False)", source)
        self.assertIn('"range_enabled": self._equation_range_enabled(row)', source)
        self.assertIn('name_item.setData(EQ_ROLE_RANGE_ENABLED, bool(equation.get("range_enabled", False)))', source)
        self.assertIn("self.equation_table.horizontalHeader().sectionClicked.connect(self._on_equation_header_clicked)", source)
        self.assertIn("def _on_equation_header_clicked(self, column: int):", source)
        self.assertIn("def _set_all_equation_ranges_enabled(self, enabled: bool):", source)
        self.assertIn('range_action = menu.addAction("Disable Min/Max for this row" if self._equation_range_enabled(row) else "Enable Min/Max for this row")', source)
        self.assertIn("def _set_equation_range_enabled(self, row: int, enabled: bool):", source)
        self.assertIn("def _apply_equation_range_enabled_style(self, row: int):", source)
        self.assertIn("if not self._equation_range_enabled(row):", source)
        self.assertIn('stl_role_menu = menu.addMenu("STL Role")', source)
        self.assertIn('self.equation_table.setHorizontalHeaderLabels(["", "t", "[", "Min", "Max", "]", "Min-Max", "Name", "Equation"])', source)
        self.assertIn("def _show_equation_header_context_menu(self, pos):", source)
        self.assertIn("def _show_equation_thickness_precision_menu(self, row: int, global_pos):", source)
        self.assertIn("def _show_equation_thickness_direction_menu(self, row: int, global_pos=None):", source)
        self.assertIn("for direction, text in self._thickness_direction_choices():", source)
        self.assertIn('for role, text in (("auto", "Auto"), ("lower", "Lower"), ("upper", "Upper")):', source)
        self.assertIn("def _equation_stl_role(self, row: int) -> str:", source)
        self.assertIn("def _set_equation_stl_role(self, row: int, role: str):", source)
        self.assertIn("def _equation_row_thickness(self, row: int) -> float | None:", source)
        self.assertIn("def _equation_effective_thickness(self, row: int, *, fallback: float | None = None) -> float:", source)
        self.assertIn("def _equation_thickness_direction(self, row: int) -> str:", source)
        self.assertIn("def _set_equation_thickness_direction(self, row: int, direction: str):", source)
        self.assertIn("def _set_equation_row_thickness(self, row: int, value: float | None):", source)
        self.assertIn("def _equation_thickness_precision(self, row: int) -> int | None:", source)
        self.assertNotIn("def _show_equation_thickness_dialog(self, row: int):", source)
        self.assertIn("def _thickness_direction_choices(self) -> tuple[tuple[str, str], ...]:", source)
        self.assertIn('return (("plus", "Outer"), ("middle", "Middle"), ("minus", "Inner"))', source)
        self.assertIn('return (("plus", "+Z"), ("middle", "Middle +/-Z"), ("minus", "-Z"))', source)
        self.assertIn('"stl": {', source)
        self.assertNotIn('"thickness": float(self._stl_thickness)', source)
        self.assertIn('"watertight": bool(self._stl_watertight)', source)
        self.assertIn('"resolution": int(self._stl_resolution)', source)
        self.assertIn('"fill_between": bool(self._stl_fill_between)', source)
        self.assertIn('stl.get("fill_between", self._stl_fill_between)', source)
        self.assertIn('"stl_role": self._equation_stl_role(row)', source)
        self.assertIn('"thickness": self._equation_row_thickness(row)', source)
        self.assertIn('"thickness_direction": self._equation_thickness_direction(row)', source)
        self.assertIn('"thickness_precision": self._equation_thickness_precision(row)', source)
        self.assertIn('equation.get("stl_role")', source)
        self.assertIn('self._set_equation_row_thickness(row, 0.0 if thickness is None else max(0.0, float(thickness)))', source)
        self.assertIn('name_item.setData(EQ_ROLE_THICKNESS_DIRECTION, thickness_direction if thickness_direction in {"middle", "plus", "minus"} else "middle")', source)
        self.assertNotIn("def _set_stl_thickness(self, value: float):", source)
        self.assertIn("def _set_stl_resolution(self, value: int):", source)
        self.assertIn("def _set_stl_watertight(self, enabled: bool):", source)
        self.assertIn("def _set_stl_fill_between(self, enabled: bool):", source)
        self.assertIn("def _sync_stl_controls_from_state(self):", source)
        self.assertIn("def _export_stl(self):", source)
        self.assertIn("def _export_implicit_stl(self):", source)
        self.assertNotIn("def _export_implicit_stl_legacy", source)
        self.assertIn("def _build_stl_mesh(self):", source)
        self.assertIn('if self._plot_mode() == "Implicit":', source)
        self.assertIn("return self._build_surface_stl_mesh(equations, variables, x_name, y_name)", source)
        self.assertIn("return self._build_curve_stl_mesh(equations, variables)", source)
        self.assertIn("def _build_implicit_stl_mesh(self, variables: list[AdvancedVariable], thickness: float | None = None, resolution: int | None = None):", source)
        self.assertIn("def _build_surface_stl_mesh(self, equations: list[tuple[str, str]], variables: list[AdvancedVariable], x_name: str, y_name: str):", source)
        self.assertIn("def _build_curve_stl_mesh(self, equations: list[tuple[str, str]], variables: list[AdvancedVariable]):", source)
        self.assertIn('def _surface_grid_to_stl_mesh(self, x_grid: np.ndarray, y_grid: np.ndarray, z_grid: np.ndarray, *, thickness: float | None = None, direction: str = "middle"):', source)
        self.assertIn("def _surface_grids_to_filled_stl_mesh(", source)
        self.assertIn("def _surface_fill_preview_pairs(self, surface_grids: list[dict]) -> list[dict]:", source)
        self.assertIn("def _add_pyvista_surface_fill_preview(self, plotter, surface_grids: list[dict], skipped_parts: list[str]) -> int:", source)
        self.assertIn("def _set_infill_preview_enabled(self, enabled: bool):", source)
        self.assertIn("filtered_z_values = np.where(range_mask, z_values, np.nan)", source)
        self.assertIn("z_values = np.where(self._equation_range_mask(index, result.z_grid), result.z_grid, np.nan)", source)
        for forbidden in (
            "target_minimum + normalized * (target_maximum - target_minimum)",
            "source_minimum",
            "source_maximum",
            "Normalize to Band",
            "Map to Z Band",
            "def _explicit_surface_z_values",
            "def _explicit_surface_placement_enabled",
            "def _explicit_surface_point_z",
        ):
            self.assertNotIn(forbidden, source)
        self.assertIn("if bool(getattr(self, \"_show_infill_preview\", False)):", source)
        self.assertIn("if self._stl_fill_between:", source)
        self.assertIn('"role": self._equation_stl_role(index)', source)
        self.assertIn("def _filled_surface_meshes(self, surface_grids: list[dict], skipped: list[str], warnings: list[str]) -> list:", source)
        self.assertIn('lower_surfaces = [surface for surface in surface_grids if surface.get("role") == "lower"]', source)
        self.assertIn("if fill_requested and len(surface_grids) >= 2:", source)
        self.assertIn('warnings.append("Fill Between needs a second surface or a positive Thickness for a single surface.")', source)
        self.assertIn("bool(getattr(self, \"_show_infill_preview\", False))", source)
        self.assertIn("Fill preview needs two surfaces, paired Lower/Upper roles, or one surface with positive Thickness.", source)
        self.assertIn("lower_z, upper_z = self._surface_thickness_bounds", source)
        self.assertIn("return z_grid - thickness, z_grid", source)
        self.assertIn("return z_grid, z_grid + thickness", source)
        self.assertIn("return z_grid - half, z_grid + half", source)
        self.assertIn("Fill Between ignored unpaired surface", source)
        self.assertIn("pv.PolyData(points, np.asarray(faces, dtype=np.int64)).triangulate().clean()", source)
        self.assertIn("def _curve_points_to_stl_mesh(self, points: np.ndarray, *, thickness: float | None = None):", source)
        self.assertIn('"thickness": self._equation_effective_thickness(index)', source)
        self.assertIn("smooth_band=True", source)
        self.assertIn("mesh = self._mesh_from_implicit_grid(grid, finite_values, iso, row_thickness, direction=self._equation_thickness_direction(row))", source)
        self.assertIn("return (\"lower\" in roles and \"upper\" in roles) or any(float(surface.get(\"thickness\") or 0.0) > 0 for surface in surface_grids)", source)
        self.assertIn("pen_width = 2.4 if thickness <= 0 else max(2.4, min(14.0, 2.4 + thickness * 2.0))", source)
        self.assertIn('axis_name = self._parametric_axis_name(label) if self._equation_type() == "Parametric Curve" else None', source)
        self.assertIn("mesh.clear_data()", source)
        self.assertNotIn("mesh.extrude((0.0, 0.0, -thickness), capping=bool(self._stl_watertight)).triangulate().clean()", source)
        self.assertIn("line.tube(radius=radius, n_sides=24, capping=bool(self._stl_watertight)).triangulate().clean()", source)
        self.assertIn('def _mesh_from_implicit_grid(self, grid, finite_values: np.ndarray, iso: float, thickness: float, direction: str = "middle", *, smooth_band: bool = False):', source)
        self.assertIn("def _surface_thickness_bounds(z_grid: np.ndarray, thickness: float, direction: str):", source)
        self.assertIn("def _implicit_thickness_bounds(iso: float, thickness: float, direction: str):", source)
        self.assertIn('warnings = ["Thickness is 0. Exporting a single iso surface may not create a closed/watertight STL."]', source)
        self.assertIn('mesh = grid.contour(isosurfaces=[float(lower), float(upper)], scalars="F").triangulate().clean()', source)
        self.assertIn("def _prepare_implicit_preview_mesh(mesh):", source)
        self.assertIn("mesh.compute_normals(", source)
        self.assertIn('volume = grid.threshold([lower, upper], scalars="F")', source)
        self.assertIn("def _extract_volume_surface(volume):", source)
        self.assertIn('volume.extract_surface(algorithm="dataset_surface")', source)
        self.assertIn("self._extract_volume_surface(volume).triangulate().clean()", source)
        self.assertIn("mesh.fill_holes(1.0e9).clean()", source)
        self.assertIn("def _mesh_open_edge_count(mesh) -> int:", source)
        self.assertIn("boundary_edges=True", source)
        self.assertIn("mesh.save(str(path))", source)
        self.assertIn("def _add_pyvista_scene_axes(plotter):", source)
        self.assertIn('color="#64748B"', source)
        self.assertIn('color="#475569"', source)
        self.assertIn("line_width=1", source)
        self.assertIn('plotter.add_bounding_box(color="#94A3B8", line_width=0.8)', source)
        self.assertNotIn('plotter.add_bounding_box(color="#0F172A", line_width=2)', source)
        self.assertIn('for name in ("x", "y", "z", "a", "b", "c", "d", "k"):', source)
        self.assertIn('if self._plot_mode() == "Implicit":\n                for _row, _label, expression in self._visible_equation_rows():', source)
        self.assertIn("else:\n                aliases = self._equation_aliases(self._equation_entries())", source)
        self.assertIn('"implicit": {', source)
        default_implicit_settings = source[source.index('"implicit": {"iso": 0.0'):source.index('"Parametric Curve": {')]
        self.assertNotIn('"expression"', default_implicit_settings)
        self.assertNotIn("QLineEdit#AdvancedImplicitExpression", source)

        self.assertIn("class AdvancedImplicitResult", service)
        self.assertIn("def evaluate_advanced_implicit(", service)
        self.assertIn("context_overrides: dict | None = None", service)
        self.assertIn("point_context_overrides: dict | None = None", service)
        self.assertIn("callable_aliases: set[str] | None = None", service)
        self.assertIn('context.update({"x": x_grid, "y": y_grid, "z": z_grid})', service)
        self.assertIn("context.update(context_overrides or {})", service)
        self.assertIn("point_context.update(point_context_overrides or {})", service)
        self.assertIn("implicit_alias_names = expression_variable_names(expression)", service)
        self.assertIn("node.func.id in aliases and not node.keywords", service)
        self.assertIn('re.match(r"^x\\d+$", name)', service)
        self.assertIn('return AdvancedVariable(name=name, minimum=-10.0, maximum=10.0, current=0.0)', service)
        self.assertIn("aliases = self._equation_aliases([(label, expression) for _row, label, expression in visible_equations])", source)
        self.assertIn("context_overrides=equation_context", source)
        self.assertIn("point_context_overrides=point_context", source)
        self.assertIn("callable_aliases=aliases", source)

    def test_buttons_use_dataprep_advanced_style(self):
        source = advanced_source()

        self.assertIn("QPushButton#GeometryPreviewObjectButton", source)
        self.assertIn("QPushButton#ToolWarmButton", source)
        self.assertIn("background: #EEF3F1", source)
        self.assertIn("border: 1px solid #9FAEAA", source)
        self.assertIn("background: #E2EAE7", source)
        self.assertIn("background: #D3DDD9", source)
        self.assertIn("QPushButton#GeometryPreviewObjectButton:pressed", source)
        default_style = source[source.index("def _set_dialog_style"):source.index("def _add_variable_row")]
        self.assertNotIn("qlineargradient", default_style)
        self.assertNotIn("border-bottom: 2px solid #71889C", default_style)

    def test_slider_redraw_preserves_view_and_point_toggle_is_central(self):
        source = advanced_source()

        self.assertIn('QPushButton("Point")', source)
        self.assertIn('"show_point": self._show_graph_point()', source)
        self.assertIn("self.btn_show_point.setChecked(bool(payload.get(\"show_point\", True)))", source)
        self.assertIn("self._schedule_redraw(preserve_view=True)", source)
        self.assertIn("slider.setTracking(True)", source)
        self.assertIn("self._redraw_timer.setInterval(16)", source)
        self.assertIn("slider.sliderMoved.connect(partial(self._on_slider_moved, row))", source)
        self.assertNotIn("slider.sliderMoved.connect(partial(self._on_equation_variable_slider_moved, row))", source)
        self.assertIn("def _on_slider_moved(self, row: int, value: int):", source)
        self.assertNotIn("def _on_equation_variable_slider_moved(self, row: int, value: int):", source)
        self.assertIn("self._set_current_from_slider(row, value, schedule=True)", source)
        self.assertIn("self._set_current_from_slider(row, value, schedule=True)", source)
        self.assertNotIn("self._set_equation_variable_current_from_slider(row, value, schedule=False)", source)
        self.assertNotIn("self._set_equation_variable_current_from_slider(row, value, schedule=True)", source)
        slider_move_block = source[source.index("def _on_slider_moved"):source.index("def _set_current_from_slider")]
        self.assertNotIn("_schedule_redraw", slider_move_block)
        self.assertNotIn("def _set_equation_variable_current_from_slider", source)
        self.assertIn("previous_view_range = self.plot_widget.viewRange() if preserve_view else None", source)
        self.assertIn("self.plot_widget.disableAutoRange()", source)
        self.assertIn("self.plot_widget.setRange(xRange=previous_view_range[0], yRange=previous_view_range[1], padding=0)", source)
        self.assertIn("previous_camera = plotter.camera_position if preserve_view else None", source)
        self.assertIn("self._apply_pyvista_camera(previous_camera=previous_camera)", source)
        self.assertIn("updates_enabled = self._begin_pyvista_scene_update(plotter)", source)
        self.assertIn("self._finish_pyvista_scene_update(plotter, updates_enabled)", source)
        self.assertIn("def _begin_pyvista_scene_update(plotter):", source)
        self.assertIn("plotter.setUpdatesEnabled(False)", source)
        self.assertIn("def _finish_pyvista_scene_update(plotter, updates_enabled):", source)
        self.assertIn("plotter.setUpdatesEnabled(bool(updates_enabled))", source)
        self.assertIn("except TypeError:", source)
        self.assertIn("def _apply_pyvista_camera(self, *, previous_camera=None):", source)
        self.assertIn("if previous_camera is not None:", source)
        self.assertIn('self.plot_widget.setTitle(f"{self._equation_type()} example", color="#0F172A", size="10pt")', source)
        self.assertIn('self.plot_widget.setLabel("left", "<i>F</i>"', source)
        self.assertIn("show_point and bool(self._equation_range_mask", source)

    def test_save_as_uses_same_advanced_state_payload(self):
        source = advanced_source()

        self.assertIn("QFileDialog", source)
        self.assertIn('self.btn_save_advanced_as = self._make_header_file_button("Save As", "SaveAsButton", self._save_advanced_state_as)', source)
        self.assertIn("button.clicked.connect(callback)", source)
        self.assertIn("def _write_advanced_state_to_path(self, path: Path):", source)
        self.assertIn("json.dumps(self._advanced_setup_payload()", source)
        self.assertIn('setup["equation_states"] = states', source)
        self.assertIn("self._apply_advanced_setup_payload(payload)", source)
        self.assertIn("QFileDialog.getSaveFileName", source)
        self.assertIn('path = path.with_suffix(".json")', source)

    def test_equation_buttons_start_with_add_remove_and_file_buttons_live_in_header(self):
        source = advanced_source()

        self.assertIn('self.btn_open_advanced = self._make_header_file_button("Open", "OpenButton", self._open_advanced_state)', source)
        self.assertIn('self.btn_new_advanced = self._make_header_file_button("New", "NewButton", self._new_advanced_state)', source)
        self.assertIn('QPushButton("+")', source)
        self.assertIn('QPushButton("-")', source)
        self.assertIn('self.btn_open_advanced = self._make_header_file_button("Open", "OpenButton", self._open_advanced_state)', source)
        self.assertIn('button.setProperty("buttonStyleId", style_id)', source)
        self.assertIn('setProperty("buttonStyleId", "AddEquationButton")', source)
        self.assertIn('self.btn_generate_graph = QPushButton("Generate")', source)
        self.assertIn('self.btn_generate_graph.setProperty("buttonStyleId", "GenerateGraphButton")', source)
        self.assertIn("self.btn_generate_graph.clicked.connect(lambda _checked=False: self._schedule_redraw())", source)
        self.assertIn("content_splitter = QSplitter(Qt.Orientation.Horizontal)", source)
        self.assertIn('content_splitter.setObjectName("AdvancedContentSplitter")', source)
        self.assertIn("content_splitter.addWidget(plot_panel)", source)
        self.assertIn("content_splitter.addWidget(left_scroll)", source)
        self.assertLess(source.index("content_splitter.addWidget(plot_panel)"), source.index("content_splitter.addWidget(left_scroll)"))
        self.assertIn("self.plot_equation_splitter = QSplitter(Qt.Orientation.Vertical)", source)
        self.assertIn("self.plot_equation_splitter.addWidget(plot_area)", source)
        self.assertIn("self.plot_equation_splitter.addWidget(equation_area_panel)", source)
        self.assertIn("plot_layout.addWidget(self.plot_equation_splitter, 1)", source)
        self.assertIn("top_layout.setAlignment(Qt.AlignmentFlag.AlignTop)", source)
        self.assertIn("self.right_column_splitter = QSplitter(Qt.Orientation.Vertical)", source)
        self.assertIn('self.right_column_splitter.setObjectName("AdvancedRightColumnSplitter")', source)
        self.assertIn('return QSettings("Massburg", "AdvancedEquationDialog")', source)
        self.assertIn("def _restore_dialog_user_layout(self):", source)
        self.assertIn('settings.remove("variableTablesSplitter")', source)
        self.assertIn('geometry = settings.value("geometry")', source)
        self.assertIn("self.restoreGeometry(geometry)", source)
        self.assertIn('size = settings.value("size")', source)
        self.assertIn("self.resize(size)", source)
        self.assertIn('position = settings.value("position")', source)
        self.assertIn("self.move(position)", source)
        self.assertNotIn('variable_sizes = settings.value("variableTablesSplitter")', source)
        self.assertNotIn("self.variable_tables_splitter.setSizes", source)
        self.assertIn("def _save_dialog_user_layout(self):", source)
        self.assertIn('settings.setValue("geometry", self.saveGeometry())', source)
        self.assertIn('settings.setValue("size", self.size())', source)
        self.assertIn('settings.setValue("position", self.pos())', source)
        self.assertNotIn('settings.setValue("variableTablesSplitter"', source)
        self.assertIn("def closeEvent(self, event):", source)
        self.assertIn("self._save_dialog_user_layout()", source)
        self.assertIn("self._initial_view_fit_done = False", source)
        self.assertIn("def showEvent(self, event):", source)
        self.assertIn("QTimer.singleShot(0, self._schedule_redraw)", source)
        self.assertIn("QTimer.singleShot(150, self._schedule_redraw)", source)
        self.assertIn("def _enable_standard_window_controls(self):", source)
        self.assertIn("Qt.WindowType.WindowMinimizeButtonHint", source)
        self.assertIn("Qt.WindowType.WindowMaximizeButtonHint", source)
        self.assertIn("Qt.WindowType.WindowCloseButtonHint", source)
        self.assertIn("Qt.WindowType.WindowContextHelpButtonHint", source)
        self.assertIn("self.variable_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)", source)
        self.assertIn('variable_panel.setObjectName("AdvancedVariablePanel")', source)
        self.assertIn("variable_panel.setFrameShape(QFrame.Shape.StyledPanel)", source)
        self.assertIn("variable_layout.setContentsMargins(5, 5, 5, 5)", source)
        self.assertNotIn("self.variable_table.setMaximumHeight(150)", source)
        self.assertNotIn("variable_layout.addWidget(self.variable_tables_splitter, 1)", source)
        self.assertIn("variable_layout.addWidget(self.variable_table, 1)", source)
        self.assertIn("variable_layout.addWidget(self.equation_variable_table, 1)", source)
        self.assertNotIn("self.variable_tables_splitter.addWidget", source)
        self.assertNotIn("self.variable_tables_splitter.setSizes", source)
        self.assertIn("self.equation_variable_table.setMinimumHeight(90)", source)
        self.assertNotIn("self.equation_variable_table.setFixedHeight(106)", source)
        self.assertIn("top.setMinimumWidth(425)", source)
        self.assertIn("left_scroll.setMinimumWidth(435)", source)
        self.assertIn("content_splitter.setSizes([860, 455])", source)
        self.assertLess(source.index("variable_layout.addWidget(self.variable_table, 1)"), source.index("variable_layout.addLayout(controls)"))
        self.assertLess(source.index('self.global_variable_title = QLabel("General / fallback variables")'), source.index("self.variable_table = QTableWidget(0, 7)"))
        self.assertLess(source.index("variable_layout.addLayout(controls)"), source.index('variable_separator.setObjectName("AdvancedVariableSeparator")'))
        self.assertLess(source.index('variable_separator.setObjectName("AdvancedVariableSeparator")'), source.index('self.equation_variable_title = QLabel("Selected equation variables")'))
        self.assertLess(source.index('self.equation_variable_title = QLabel("Selected equation variables")'), source.index("self.equation_variable_table = QTableWidget(0, 5)"))
        self.assertIn('self.btn_examples_library = QPushButton("Examples")', source)
        self.assertIn("self.btn_examples_library.clicked.connect(self._show_equation_examples)", source)
        self.assertIn("controls.addWidget(self.btn_examples_library)", source)
        controls_block = source[source.index("controls.addWidget(self.btn_detect)"):source.index("variable_layout.addLayout(controls)")]
        self.assertLess(controls_block.index("controls.addWidget(self.btn_detect)"), controls_block.index("controls.addWidget(self.btn_add)"))
        self.assertLess(controls_block.index("controls.addWidget(self.btn_add)"), controls_block.index("controls.addWidget(self.btn_remove)"))
        self.assertLess(controls_block.index("controls.addStretch(1)"), controls_block.index("controls.addWidget(self.btn_examples_library)"))
        self.assertNotIn("examples_layout.addWidget(self.btn_examples_library", source)
        self.assertNotIn("self.help_box.setFixedHeight(165)", source)
        self.assertIn("self.help_box.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)", source)
        self.assertIn("examples_layout.addLayout(graph_help_block, 1)", source)
        self.assertIn('examples_panel.setObjectName("AdvancedExamplesPanel")', source)
        self.assertIn("examples_panel.setFrameShape(QFrame.Shape.StyledPanel)", source)
        self.assertIn("examples_layout.setContentsMargins(5, 5, 5, 5)", source)
        self.assertIn("self.right_column_splitter.addWidget(variable_panel)", source)
        self.assertIn("self.right_column_splitter.addWidget(examples_panel)", source)
        self.assertLess(source.index("self.right_column_splitter.addWidget(variable_panel)"), source.index("self.right_column_splitter.addWidget(examples_panel)"))
        self.assertNotIn("top_layout.addLayout(equation_row", source)
        self.assertLess(source.index("self.plot_equation_splitter.addWidget(plot_area)"), source.index("self.plot_equation_splitter.addWidget(equation_area_panel)"))
        self.assertLess(source.index("plot_layout.addWidget(self.plot_equation_splitter, 1)"), source.index("plot_layout.addWidget(self.status)"))
        self.assertIn("def _open_advanced_state(self):", source)
        self.assertIn("QFileDialog.getOpenFileName", source)
        self.assertIn("def _new_advanced_state(self):", source)
        self.assertIn('"plot_engine": "pyvista"', source)
        self.assertIn("self._create_graph_setting_buttons()", source)
        self.assertIn("layout.addWidget(self._build_top_settings_toolbar())", source)
        self.assertIn("QFrame#AdvancedTopSettingsToolbar", source)

    def test_examples_dialog_generates_large_searchable_library(self):
        source = advanced_source()

        self.assertIn("class EquationExamplesDialog(QDialog):", source)
        self.assertIn("self.search_edit = QLineEdit()", source)
        self.assertIn("self.example_list = QListWidget()", source)
        self.assertIn('buttons.addButton("Use Example"', source)
        self.assertIn("def _equation_example_library() -> list[tuple[str, str, str]]:", source)
        self.assertIn('"Gyroid(x,y,z)"', source)
        self.assertIn("for harmonic in range(1, 41):", source)
        self.assertIn("for phase in range(0, 25):", source)
        self.assertIn("dialog = EquationExamplesDialog(self._equation_example_library(), self)", source)
        self.assertIn("expression_item.setText(expression)", source)

        self.assertIn("def _make_equation_button_cluster(self, object_name: str, *buttons: QPushButton) -> QFrame:", source)
        self.assertIn("QFrame#AdvancedEquationEditCluster", source)
        self.assertIn("QFrame#AdvancedEquationAngleCluster", source)
        self.assertIn("QFrame#AdvancedImplicitGenerateCluster", source)
        self.assertIn("QFrame#AdvancedEquationGenerateCluster", source)
        self.assertIn("cluster.setFrameShape(QFrame.Shape.StyledPanel)", source)
        self.assertIn("cluster_layout.setContentsMargins(6, 4, 6, 4)", source)
        self.assertIn("layout.setContentsMargins(6, 4, 6, 4)", source)
        self.assertIn('self.equation_controls_widget.setObjectName("AdvancedEquationControlStrip")', source)
        self.assertIn('self.equation_controls_scroll.setObjectName("AdvancedEquationControlScroll")', source)
        self.assertIn("self.equation_controls_scroll.setWidgetResizable(False)", source)
        self.assertIn("self.equation_controls_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)", source)
        self.assertIn("self.equation_controls_scroll.setWidget(self.equation_controls_widget)", source)
        self.assertIn("def _refresh_equation_control_strip_width(self):", source)
        self.assertIn("strip.setMinimumWidth(max(1, strip.sizeHint().width()))", source)
        button_block = source[source.index('equation_buttons.addWidget(self._make_equation_button_cluster("AdvancedEquationEditCluster"'):source.index("equation_table_layout.addWidget(self.equation_controls_scroll)")]
        expected_order = [
            "AdvancedEquationEditCluster",
            "btn_add_equation",
            "btn_remove_equation",
            "AdvancedEquationAngleCluster",
            "btn_angle_degree",
            "btn_angle_radian",
            "btn_angle_gradian",
            "implicit_generate_cluster",
            "AdvancedEquationGenerateCluster",
            "btn_generate_graph",
        ]
        positions = [button_block.index(name) for name in expected_order]
        self.assertEqual(positions, sorted(positions))
        self.assertLess(button_block.index("implicit_generate_cluster"), button_block.index("AdvancedEquationGenerateCluster"))
        self.assertLess(button_block.index("equation_buttons.addStretch(1)"), button_block.index("AdvancedEquationGenerateCluster"))
        self.assertNotIn("equation_buttons.addWidget(self.btn_show_point)", source)
        self.assertNotIn("controls.addLayout(self._build_graph_mode_toolbar())", source)
        self.assertNotIn("def _build_graph_mode_toolbar", source)
        top_settings_block = source[source.index("def _build_top_settings_toolbar"):source.index("def _angle_unit")]
        expected_graph_order = [
            "btn_mode_2d",
            "btn_mode_3d",
            "btn_show_point",
        ]
        graph_positions = [top_settings_block.index(name) for name in expected_graph_order]
        self.assertEqual(graph_positions, sorted(graph_positions))
        self.assertNotIn("row.addWidget(self.btn_generate_graph)", top_settings_block)
        self.assertNotIn("row.addWidget(self.btn_angle_degree)", top_settings_block)
        self.assertNotIn("row.addWidget(self.btn_angle_radian)", top_settings_block)
        self.assertNotIn("row.addWidget(self.btn_angle_gradian)", top_settings_block)
        for file_button in ("btn_open_advanced", "btn_new_advanced", "btn_save_advanced", "btn_save_advanced_as"):
            self.assertNotIn(f"equation_buttons.addWidget(self.{file_button})", source)

        self.assertIn('self.btn_new_advanced = self._make_header_file_button("New", "NewButton", self._new_advanced_state)', source)
        self.assertIn('self.btn_open_advanced = self._make_header_file_button("Open", "OpenButton", self._open_advanced_state)', source)
        self.assertIn('self.btn_save_advanced = self._make_header_file_button("Save", "SaveButton", self._save_advanced_state)', source)
        self.assertIn('self.btn_save_advanced_as = self._make_header_file_button("Save As", "SaveAsButton", self._save_advanced_state_as)', source)
        self.assertIn("header_layout.setSpacing(4)", source)
        self.assertIn("button.setFixedSize(80, 35)", source)
        self.assertIn('("Science", "HeaderScienceButton", 80, 35)', source)
        self.assertIn('("About", "HeaderAboutButton", 80, 35)', source)
        self.assertIn('("EN", "HeaderEnglishButton", 35, 35)', source)
        self.assertIn('("TR", "HeaderTurkishButton", 35, 35)', source)
        self.assertIn("button.setFixedSize(width, height)", source)
        self.assertNotIn("button.setFixedSize(88, 40)", source)
        self.assertNotIn('("EN", "HeaderEnglishButton", 58)', source)
        self.assertNotIn('("TR", "HeaderTurkishButton", 58)', source)
        for style_id, color in (
            ("NewButton", "#5F7F75"),
            ("OpenButton", "#5B718C"),
            ("SaveButton", "#6F8059"),
            ("SaveAsButton", "#786A8A"),
            ("HeaderScienceButton", "#E9EFEA"),
            ("HeaderAboutButton", "#EFEAE2"),
            ("HeaderEnglishButton", "#9C4E4E"),
            ("HeaderTurkishButton", "#4E648F"),
        ):
            self.assertIn(f'QPushButton#HeaderWarmButton[buttonStyleId="{style_id}"]', source)
            self.assertIn(f"background: {color};", source)
        header_file_block = source[source.index("self.btn_new_advanced = self._make_header_file_button"):source.index('for text, style_id, width, height in (')]
        expected_file_order = [
            "btn_new_advanced",
            "btn_open_advanced",
            "btn_save_advanced",
            "btn_save_advanced_as",
        ]
        file_positions = [header_file_block.index(name) for name in expected_file_order]
        self.assertEqual(file_positions, sorted(file_positions))
        self.assertNotIn("AdvancedPlotFileToolbar", source)
        self.assertNotIn("plot_file_buttons.addWidget", source)
        self.assertIn("QFrame#AdvancedEquationTablePanel,", source)
        self.assertIn("QFrame#AdvancedVariablePanel,", source)
        self.assertIn("border: 1px solid #B8C2BF;", source)
        self.assertIn("QFrame#AdvancedExamplesPanel {", source)
        self.assertIn("QWidget#AdvancedGraphViewCluster {\n                background: rgba(250, 250, 247, 198);", source)
        self.assertIn("border: 1px solid #B8C2BF", source)
        self.assertIn("QWidget#AdvancedGraphViewCluster QPushButton#GeometryPreviewObjectButton {\n                background: rgba(238, 243, 241, 120);", source)
        self.assertNotIn("AdvancedPlotCameraToolbar", source)
        self.assertNotIn("def _is_plot_file_button", source)
        self.assertNotIn("plot_area_layout.addWidget(self.plot_file_toolbar, 0, 0, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight)", source)

    def test_graph_view_buttons_live_on_equations_top_right(self):
        source = advanced_source()

        self.assertIn('equation_table_panel.setObjectName("AdvancedEquationTablePanel")', source)
        self.assertIn("equation_table_panel.setFrameShape(QFrame.Shape.StyledPanel)", source)
        self.assertIn("equation_table_layout = QVBoxLayout(equation_table_panel)", source)
        self.assertIn("equation_table_layout.setContentsMargins(5, 5, 5, 5)", source)
        self.assertIn("equation_table_layout.addWidget(self.equation_table, 1)", source)
        self.assertIn("equation_table_layout.addWidget(self.equation_controls_scroll)", source)
        self.assertIn('equation_area_panel.setObjectName("AdvancedEquationAreaPanel")', source)
        self.assertIn("equation_area_layout = QHBoxLayout(equation_area_panel)", source)
        self.assertIn("equation_area_layout.addWidget(equation_table_panel, 1)", source)
        self.assertIn("equation_area_layout.addWidget(self.graph_view_cluster, 0, Qt.AlignmentFlag.AlignTop)", source)
        self.assertIn("self.plot_equation_splitter = QSplitter(Qt.Orientation.Vertical)", source)
        self.assertIn('self.plot_equation_splitter.setObjectName("AdvancedPlotEquationSplitter")', source)
        self.assertIn("self.plot_equation_splitter.addWidget(plot_area)", source)
        self.assertIn("self.plot_equation_splitter.addWidget(equation_area_panel)", source)
        self.assertIn("plot_layout.addWidget(self.plot_equation_splitter, 1)", source)
        self.assertIn("self.equation_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)", source)
        self.assertNotIn("self.equation_table.setMaximumHeight(150)", source)
        self.assertLess(source.index("equation_area_layout.addWidget(equation_table_panel, 1)"), source.index("equation_area_layout.addWidget(self.graph_view_cluster, 0, Qt.AlignmentFlag.AlignTop)"))
        self.assertNotIn("plot_area_layout.addWidget(self.graph_view_cluster", source)
        self.assertNotIn("plot_area_layout.addWidget(self.plot_camera_toolbar", source)
        graph_view_block = source[source.index("def _build_graph_view_cluster"):source.index("def _make_graph_toolbar_button")]
        self.assertIn("cluster_layout = QGridLayout(self.graph_view_cluster)", graph_view_block)
        self.assertIn("self.graph_view_cluster.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)", graph_view_block)
        self.assertIn("self.graph_view_cluster.setFixedSize(70, 154)", graph_view_block)
        self.assertIn("cluster_layout.setContentsMargins(4, 4, 4, 4)", graph_view_block)
        for label in ('"F"', '"B"', '"T"', '"R"', '"L"', '"ISO"', '"Pers"'):
            self.assertIn(label, graph_view_block)
        self.assertLess(
            graph_view_block.index('(("T", "top", "Top view"), ("B", "bottom", "Bottom view"))'),
            graph_view_block.index('(("F", "front", "Front view"), ("B", "back", "Back view"))'),
        )
        self.assertLess(
            graph_view_block.index('(("F", "front", "Front view"), ("B", "back", "Back view"))'),
            graph_view_block.index('(("R", "right", "Right side view"), ("L", "left", "Left side view"))'),
        )
        self.assertIn("cluster_layout.addWidget(button, row, column, Qt.AlignmentFlag.AlignCenter)", graph_view_block)
        self.assertIn("cluster_layout.addWidget(self.btn_iso_view, 3, 0, 1, 2, Qt.AlignmentFlag.AlignCenter)", graph_view_block)
        self.assertIn("cluster_layout.addWidget(self.btn_perspective_view, 4, 0, 1, 2, Qt.AlignmentFlag.AlignCenter)", graph_view_block)
        self.assertIn("self.btn_perspective_view.toggled.connect(self._set_graph_perspective_enabled)", graph_view_block)
        self.assertIn('if self._equation_type() != "Implicit":\n            self.btn_mode_3d.setChecked(True)', source)
        self.assertIn("def _apply_current_graph_camera_view(self):", source)
        self.assertIn("self._graph_view_elev = elevation", source)
        self.assertIn("self._graph_view_azim = azimuth", source)
        self.assertIn("camera.parallel_projection_on()", source)
        self.assertIn("camera.parallel_projection_off()", source)
        self.assertIn('"perspective": bool(self._graph_perspective_enabled)', source)
        self.assertIn("self._apply_pyvista_camera()", source)
        self.assertNotIn('"TB"', graph_view_block)
        self.assertNotIn('"RL"', graph_view_block)
        self.assertNotIn("def _toggle_paired_graph_camera_view", source)
        self.assertNotIn("_paired_camera_view_next", source)
        self.assertNotIn("plot_camera_buttons", source)
        self.assertNotIn("def _build_graph_detail_toolbar", source)
        self.assertNotIn("def _build_graph_arrow_cluster", source)
        self.assertNotIn("def _graph_arrow_icon", source)
        self.assertNotIn("def _handle_graph_arrow_key_event", source)
        self.assertNotIn("def _nudge_graph_camera_view", source)
        self.assertNotIn("def _fit_current_graph_view", source)
        self.assertNotIn("def _reset_current_graph_view", source)
        self.assertNotIn("installEventFilter(self)", source)
        self.assertNotIn("btn_fit_view", source)
        self.assertNotIn("btn_reset_view", source)
        self.assertNotIn("graph_control_row.addWidget(self.graph_view_cluster", source)
        self.assertNotIn("graph_help_block.addLayout(graph_control_row)", source)
        self.assertNotIn("toolbar.addStretch(1)", source)

    def test_equation_colors_store_alpha_and_apply_to_all(self):
        source = advanced_source()

        self.assertIn("ADVANCED_COLOR_ALPHA = 128", source)
        self.assertIn("class EquationColorDialog", source)
        self.assertIn("QColorDialog.ColorDialogOption.ShowAlphaChannel", source)
        self.assertIn('QCheckBox("Apply to all")', source)
        self.assertIn('buttons.addButton("Apply to all"', source)
        self.assertIn("def _color_to_rgba_text(color: QColor) -> str:", source)
        self.assertIn("return f\"#{color.red():02X}{color.green():02X}{color.blue():02X}{color.alpha():02X}\"", source)
        self.assertIn("for row in range(self.equation_table.rowCount()):", source)
        self.assertIn("self.equation_table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)", source)
        self.assertIn("self.equation_table.customContextMenuRequested.connect(self._show_equation_context_menu)", source)
        self.assertIn('color_action = menu.addAction("Color...")', source)
        self.assertIn("name_item.setData(EQ_ROLE_COLOR, color)", source)
        self.assertIn("name_item.setData(EQ_ROLE_VISIBLE, True)", source)
        self.assertIn("item = self.equation_table.item(row, EQ_COL_NAME)", source)
        self.assertIn("def _apply_selected_equation_variable_table_color(self, row: int):", source)
        self.assertIn("row == self._current_equation_row()", source)
        self.assertIn("self.equation_variable_table.setStyleSheet(", source)
        self.assertIn("QTableWidget#AdvancedEquationVariableTable QHeaderView::section", source)
        self.assertIn("self.equation_variable_title.setStyleSheet", source)
        self.assertIn("self._apply_selected_equation_variable_table_color(row)", source)
        self.assertIn("def _equation_plot_qcolor(self, row: int) -> QColor:", source)
        self.assertIn("color.setAlpha(255)", source)
        self.assertIn("opacity=1.0", source)
        self.assertNotIn("_equation_alpha_ratio", source)
        self.assertNotIn("visible_count = sum", source)
        self.assertNotIn("alpha = 0.68", source)

    def test_equation_minmax_cells_have_direct_context_menu(self):
        source = advanced_source()

        self.assertIn("self._attach_equation_range_context_menu(minimum_spin)", source)
        self.assertIn("self._attach_equation_range_context_menu(maximum_spin)", source)
        self.assertIn("def _show_equation_range_spin_context_menu(self, spin: CompactDoubleButtonStepper, pos):", source)
        self.assertIn("for column in (EQ_COL_MIN, EQ_COL_MAX):", source)
        self.assertIn("field.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)", source)
        self.assertIn('menu.addAction("Disable Min/Max for this equation" if self._equation_range_enabled(row) else "Enable Min/Max for this equation")', source)
        self.assertIn("if column in (EQ_COL_MIN_INCLUSIVE, EQ_COL_MIN, EQ_COL_MAX, EQ_COL_MAX_INCLUSIVE):", source)

    def test_button_settings_context_menu_persists_user_file(self):
        source = advanced_source()
        gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")

        self.assertIn("class ButtonSettingsDialog", source)
        self.assertIn('menu.addAction("Settings")', source)
        self.assertIn("button.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)", source)
        self.assertIn('return Path(__file__).resolve().parents[1] / "massburg_button_settings.json"', source)
        self.assertIn('"width": int(self.width_spin.value())', source)
        self.assertIn('"height": int(self.height_spin.value())', source)
        self.assertIn('"bg_color": self._bg_color', source)
        self.assertIn('"border_color": self._border_color', source)
        self.assertIn('"border_width": int(self.border_width_spin.value())', source)
        self.assertIn("self.border_width_spin.setRange(0, 8)", source)
        self.assertIn('form.addRow("Border color", self.border_button)', source)
        self.assertIn('form.addRow("Border width", self.border_width_spin)', source)
        self.assertIn('border: {border_width}px solid {border}', source)
        self.assertIn('"effect_3d_enabled": bool(self.effect_3d.isChecked())', source)
        self.assertIn("QGraphicsDropShadowEffect", source)
        self.assertNotIn("button.text()]", source)
        self.assertIn('stable_id = widget.property("buttonStyleId")', source)
        self.assertIn("massburg_button_settings.json", gitignore)


if __name__ == "__main__":
    unittest.main()
