from __future__ import annotations

import ast
from dataclasses import dataclass
import math
import re

import numpy as np

from app_utils import pythonize_math_expression
from formula_evaluator import safe_eval_math_expression, safe_math_names


_RESERVED_NAMES = safe_math_names() | {
    "abs",
    "acos",
    "arccos",
    "arcsin",
    "arctan",
    "asin",
    "atan",
    "ceil",
    "cos",
    "cumtrapz",
    "derivative",
    "diff",
    "e",
    "exp",
    "floor",
    "ln",
    "log",
    "log10",
    "max",
    "mean",
    "median",
    "min",
    "minimum",
    "maximum",
    "np",
    "pi",
    "round",
    "sin",
    "sqrt",
    "std",
    "tan",
    "trapz",
    "where",
}


@dataclass(frozen=True)
class AdvancedVariable:
    name: str
    minimum: float
    maximum: float
    current: float
    minimum_inclusive: bool = True
    maximum_inclusive: bool = True


@dataclass(frozen=True)
class AdvancedPlotResult:
    sweep_name: str
    x_values: np.ndarray
    y_values: np.ndarray
    point_x: float
    point_y: float


@dataclass(frozen=True)
class AdvancedSurfaceResult:
    x_name: str
    y_name: str
    x_grid: np.ndarray
    y_grid: np.ndarray
    z_grid: np.ndarray
    point_x: float
    point_y: float
    point_z: float


@dataclass(frozen=True)
class AdvancedImplicitResult:
    x_name: str
    y_name: str
    z_name: str
    x_values: np.ndarray
    y_values: np.ndarray
    z_values: np.ndarray
    values: np.ndarray
    point_value: float


def _normalize_angle_unit(angle_unit: str | None) -> str:
    text = str(angle_unit or "radian").strip().lower()
    if text in {"degree", "degrees", "deg"}:
        return "degree"
    if text in {"gradian", "gradians", "grad", "gon"}:
        return "gradian"
    return "radian"


def _safe_angle_function(function):
    def wrapped(value):
        return function(value)

    wrapped.__dataprep_safe_function__ = True
    return wrapped


def _angle_context(angle_unit: str | None) -> dict[str, object]:
    unit = _normalize_angle_unit(angle_unit)
    to_radian = {"radian": 1.0, "degree": math.pi / 180.0, "gradian": math.pi / 200.0}[unit]
    from_radian = {"radian": 1.0, "degree": 180.0 / math.pi, "gradian": 200.0 / math.pi}[unit]
    return {
        "sin": _safe_angle_function(lambda value: np.sin(np.asarray(value) * to_radian)),
        "cos": _safe_angle_function(lambda value: np.cos(np.asarray(value) * to_radian)),
        "tan": _safe_angle_function(lambda value: np.tan(np.asarray(value) * to_radian)),
        "asin": _safe_angle_function(lambda value: np.arcsin(value) * from_radian),
        "acos": _safe_angle_function(lambda value: np.arccos(value) * from_radian),
        "atan": _safe_angle_function(lambda value: np.arctan(value) * from_radian),
        "arcsin": _safe_angle_function(lambda value: np.arcsin(value) * from_radian),
        "arccos": _safe_angle_function(lambda value: np.arccos(value) * from_radian),
        "arctan": _safe_angle_function(lambda value: np.arctan(value) * from_radian),
    }


def advanced_equation_symbol(label: str) -> str:
    text = str(label or "").strip()
    if "=" in text:
        text = text.split("=", 1)[0].strip()
    match = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*(?:\([^)]*\))?$", text)
    if not match:
        return ""
    name = match.group(1)
    if name.startswith("_") or name in _RESERVED_NAMES:
        return ""
    return name


def _expression_with_value_alias_calls(expression: str, callable_aliases: set[str] | None) -> str:
    expression = pythonize_math_expression(expression or "0")
    aliases = {str(alias) for alias in (callable_aliases or set()) if str(alias).isidentifier()}
    if not aliases:
        return expression
    parsed = ast.parse(expression, mode="eval")

    class AliasCallRewriter(ast.NodeTransformer):
        def visit_Call(self, node: ast.Call):
            self.generic_visit(node)
            if isinstance(node.func, ast.Name) and node.func.id in aliases and not node.keywords:
                return ast.copy_location(ast.Name(id=node.func.id, ctx=ast.Load()), node)
            return node

    rewritten = AliasCallRewriter().visit(parsed)
    ast.fix_missing_locations(rewritten)
    return ast.unparse(rewritten)


def expression_variable_names(expression: str) -> list[str]:
    parsed = ast.parse(pythonize_math_expression(expression or "0"), mode="eval")
    names: list[str] = []

    class VariableVisitor(ast.NodeVisitor):
        def visit_Attribute(self, node: ast.Attribute):
            self.visit(node.value)

        def visit_Name(self, node: ast.Name):
            name = str(node.id)
            if name.startswith("_") or name in _RESERVED_NAMES:
                return
            if name not in names:
                names.append(name)

    VariableVisitor().visit(parsed)
    return names


def clean_advanced_variable(raw: dict) -> AdvancedVariable:
    name = str(raw.get("name") or "").strip()
    if not name.isidentifier() or name in _RESERVED_NAMES:
        raise ValueError(f"Invalid variable name: {name or '(blank)'}")
    minimum = float(raw.get("minimum", 0.0))
    maximum = float(raw.get("maximum", 1.0))
    current = float(raw.get("current", minimum))
    if not math.isfinite(minimum) or not math.isfinite(maximum):
        raise ValueError(f"{name} min/max must be finite.")
    if maximum <= minimum:
        raise ValueError(f"{name} max must be greater than min.")
    current = min(max(current, minimum), maximum)
    return AdvancedVariable(
        name=name,
        minimum=minimum,
        maximum=maximum,
        current=current,
        minimum_inclusive=bool(raw.get("min_inclusive", True)),
        maximum_inclusive=bool(raw.get("max_inclusive", True)),
    )


def _sample_interval(variable: AdvancedVariable, count: int) -> np.ndarray:
    count = max(2, int(count))
    if variable.minimum_inclusive and variable.maximum_inclusive:
        return np.linspace(variable.minimum, variable.maximum, count)
    if variable.minimum_inclusive and not variable.maximum_inclusive:
        return np.linspace(variable.minimum, variable.maximum, count, endpoint=False)
    if not variable.minimum_inclusive and variable.maximum_inclusive:
        return np.linspace(variable.minimum, variable.maximum, count + 1)[1:]
    return np.linspace(variable.minimum, variable.maximum, count + 2)[1:-1]


def evaluate_advanced_plot(
    expression: str,
    variables: list[AdvancedVariable],
    sweep_name: str | None = None,
    samples: int = 500,
    context_overrides: dict | None = None,
    callable_aliases: set[str] | None = None,
    angle_unit: str = "radian",
) -> AdvancedPlotResult:
    expression = _expression_with_value_alias_calls(expression, callable_aliases)
    if not variables:
        raise ValueError("Add at least one variable.")
    by_name = {variable.name: variable for variable in variables}
    sweep_name = str(sweep_name or variables[0].name).strip()
    if sweep_name not in by_name:
        raise ValueError("Sweep variable is not available.")
    sweep_variable = by_name[sweep_name]
    count = max(50, min(2000, int(samples or 500)))
    x_values = _sample_interval(sweep_variable, count)
    context = {variable.name: variable.current for variable in variables}
    context[sweep_name] = x_values
    context.update(_angle_context(angle_unit))
    context.update(context_overrides or {})
    y_values = safe_eval_math_expression(expression, context)
    y_values = np.asarray(y_values, dtype=float)
    if y_values.ndim == 0:
        y_values = np.full_like(x_values, float(y_values), dtype=float)
    y_values = y_values.reshape(-1)
    length = min(len(x_values), len(y_values))
    if length <= 0:
        raise ValueError("Expression returned no plottable values.")
    x_values = x_values[:length]
    y_values = y_values[:length]
    finite = np.isfinite(x_values) & np.isfinite(y_values)
    if not finite.any():
        raise ValueError("Expression result is not finite in this range.")
    finite_x = x_values[finite]
    finite_y = y_values[finite]
    order = np.argsort(finite_x)
    point_y = float(np.interp(float(sweep_variable.current), finite_x[order], finite_y[order]))
    if not math.isfinite(point_y):
        raise ValueError("Current point is not finite.")
    return AdvancedPlotResult(
        sweep_name=sweep_name,
        x_values=finite_x,
        y_values=finite_y,
        point_x=float(sweep_variable.current),
        point_y=point_y,
    )


def evaluate_advanced_surface(
    expression: str,
    variables: list[AdvancedVariable],
    x_name: str,
    y_name: str,
    samples: int = 70,
    context_overrides: dict | None = None,
    point_context_overrides: dict | None = None,
    callable_aliases: set[str] | None = None,
    angle_unit: str = "radian",
) -> AdvancedSurfaceResult:
    expression = _expression_with_value_alias_calls(expression, callable_aliases)
    by_name = {variable.name: variable for variable in variables}
    x_name = str(x_name or "").strip()
    y_name = str(y_name or "").strip()
    if x_name not in by_name or y_name not in by_name or x_name == y_name:
        raise ValueError("Select two different variables for 3D.")
    count = max(20, min(160, int(samples or 70)))
    x_variable = by_name[x_name]
    y_variable = by_name[y_name]
    x_values = _sample_interval(x_variable, count)
    y_values = _sample_interval(y_variable, count)
    x_grid, y_grid = np.meshgrid(x_values, y_values)
    context = {variable.name: variable.current for variable in variables}
    context[x_name] = x_grid
    context[y_name] = y_grid
    context.update(_angle_context(angle_unit))
    context.update(context_overrides or {})
    z_grid = np.asarray(safe_eval_math_expression(expression, context), dtype=float)
    if z_grid.ndim == 0:
        z_grid = np.full_like(x_grid, float(z_grid), dtype=float)
    if z_grid.shape != x_grid.shape:
        z_grid = np.reshape(z_grid, x_grid.shape)
    if not np.isfinite(z_grid).any():
        raise ValueError("Expression result is not finite in this surface range.")
    try:
        point_context = {variable.name: variable.current for variable in variables}
        point_context.update(_angle_context(angle_unit))
        point_context.update(point_context_overrides or {})
        point_z = float(np.asarray(safe_eval_math_expression(expression, point_context), dtype=float).reshape(-1)[0])
    except Exception:
        x_index = int(np.abs(x_values - float(x_variable.current)).argmin())
        y_index = int(np.abs(y_values - float(y_variable.current)).argmin())
        point_z = float(z_grid[y_index, x_index])
    if not math.isfinite(point_z):
        raise ValueError("Current 3D point is not finite.")
    return AdvancedSurfaceResult(
        x_name=x_name,
        y_name=y_name,
        x_grid=x_grid,
        y_grid=y_grid,
        z_grid=z_grid,
        point_x=float(x_variable.current),
        point_y=float(y_variable.current),
        point_z=point_z,
    )


def evaluate_advanced_implicit(
    expression: str,
    variables: list[AdvancedVariable],
    samples: int = 48,
    context_overrides: dict | None = None,
    point_context_overrides: dict | None = None,
    callable_aliases: set[str] | None = None,
    angle_unit: str = "radian",
) -> AdvancedImplicitResult:
    expression = _expression_with_value_alias_calls(expression, callable_aliases)
    by_name = {variable.name: variable for variable in variables}

    def axis_variable(name: str) -> AdvancedVariable:
        variable = by_name.get(name)
        if variable is not None:
            return variable
        return AdvancedVariable(name=name, minimum=-10.0, maximum=10.0, current=0.0)

    x_variable = axis_variable("x")
    y_variable = axis_variable("y")
    z_variable = axis_variable("z")
    count = max(12, min(96, int(samples or 48)))
    x_values = _sample_interval(x_variable, count)
    y_values = _sample_interval(y_variable, count)
    z_values = _sample_interval(z_variable, count)
    x_grid, y_grid, z_grid = np.meshgrid(x_values, y_values, z_values, indexing="ij")
    implicit_alias_names = expression_variable_names(expression)
    context = {variable.name: variable.current for variable in variables}
    context.update({"x": x_grid, "y": y_grid, "z": z_grid})
    for name in implicit_alias_names:
        if re.match(r"^x\d+$", name):
            context[name] = x_grid
        elif re.match(r"^y\d+$", name):
            context[name] = y_grid
        elif re.match(r"^z\d+$", name):
            context[name] = z_grid
    context.update(_angle_context(angle_unit))
    context.update(context_overrides or {})
    values = np.asarray(safe_eval_math_expression(expression, context), dtype=float)
    if values.ndim == 0:
        values = np.full_like(x_grid, float(values), dtype=float)
    if values.shape != x_grid.shape:
        values = np.reshape(values, x_grid.shape)
    if not np.isfinite(values).any():
        raise ValueError("Implicit expression result is not finite in this range.")
    point_context = {variable.name: variable.current for variable in variables}
    point_context.update({"x": x_variable.current, "y": y_variable.current, "z": z_variable.current})
    for name in implicit_alias_names:
        if re.match(r"^x\d+$", name):
            point_context[name] = x_variable.current
        elif re.match(r"^y\d+$", name):
            point_context[name] = y_variable.current
        elif re.match(r"^z\d+$", name):
            point_context[name] = z_variable.current
    point_context.update(_angle_context(angle_unit))
    point_context.update(point_context_overrides or {})
    point_value = float(np.asarray(safe_eval_math_expression(expression, point_context), dtype=float).reshape(-1)[0])
    if not math.isfinite(point_value):
        raise ValueError("Current implicit point is not finite.")
    return AdvancedImplicitResult(
        x_name=x_variable.name,
        y_name=y_variable.name,
        z_name=z_variable.name,
        x_values=x_values,
        y_values=y_values,
        z_values=z_values,
        values=values,
        point_value=point_value,
    )
