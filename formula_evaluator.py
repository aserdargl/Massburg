from __future__ import annotations

from app_logging import log_silent_exception
import ast
import math
from functools import lru_cache

import numpy as np

try:
    import pandas as pd
except ImportError:  # pragma: no cover - pandas is not required by Maßburg.
    pd = None

try:
    import numexpr as ne
except ImportError:  # pragma: no cover - optional accelerator.
    ne = None


_SAFE_FUNCTIONS = {
    "abs": abs,
    "min": min,
    "max": max,
    "round": round,
    "sqrt": np.sqrt,
    "sin": np.sin,
    "cos": np.cos,
    "tan": np.tan,
    "sinh": np.sinh,
    "cosh": np.cosh,
    "tanh": np.tanh,
    "arcsin": np.arcsin,
    "arccos": np.arccos,
    "arctan": np.arctan,
    "arcsinh": np.arcsinh,
    "arccosh": np.arccosh,
    "arctanh": np.arctanh,
    "asin": np.arcsin,
    "acos": np.arccos,
    "atan": np.arctan,
    "asinh": np.arcsinh,
    "acosh": np.arccosh,
    "atanh": np.arctanh,
    "log": np.log,
    "ln": np.log,
    "log10": np.log10,
    "exp": np.exp,
    "floor": np.floor,
    "ceil": np.ceil,
    "mean": np.mean,
    "median": np.median,
    "std": np.std,
    "minimum": np.minimum,
    "maximum": np.maximum,
    "where": np.where,
}

_SAFE_NUMPY_ATTRS = {
    name
    for name in dir(np)
    if not name.startswith("_")
}


def _numeric_derivative(values, coordinates=None):
    values_array = np.asarray(values, dtype=float)
    if values_array.ndim == 0:
        return 0.0
    if coordinates is None:
        return np.gradient(values_array)
    coordinate_array = np.asarray(coordinates, dtype=float)
    return np.gradient(values_array, coordinate_array, axis=0)


def _cumulative_trapezoid(values, coordinates=None):
    values_array = np.asarray(values, dtype=float)
    if values_array.ndim == 0:
        return 0.0
    if coordinates is None:
        coordinate_array = np.arange(values_array.shape[0], dtype=float)
    else:
        coordinate_array = np.asarray(coordinates, dtype=float)
    dx = np.diff(coordinate_array, axis=0)
    slices_left = [slice(None)] * values_array.ndim
    slices_right = [slice(None)] * values_array.ndim
    slices_left[0] = slice(0, -1)
    slices_right[0] = slice(1, None)
    areas = dx * (values_array[tuple(slices_left)] + values_array[tuple(slices_right)]) * 0.5
    first_shape = list(values_array.shape)
    first_shape[0] = 1
    return np.concatenate((np.zeros(first_shape, dtype=float), np.cumsum(areas, axis=0)), axis=0)


def _trapezoid_integral(values, coordinates=None):
    values_array = np.asarray(values, dtype=float)
    if values_array.ndim == 0:
        return float(values_array)
    if coordinates is None:
        return float(np.trapezoid(values_array, axis=0))
    return float(np.trapezoid(values_array, np.asarray(coordinates, dtype=float), axis=0))


_SAFE_FUNCTIONS.update(
    {
        "derivative": _numeric_derivative,
        "diff": _numeric_derivative,
        "integral": _cumulative_trapezoid,
        "cumtrapz": _cumulative_trapezoid,
        "trapz": _trapezoid_integral,
    }
)


@lru_cache(maxsize=1024)
def _parse_expression(expression: str) -> ast.Expression:
    return ast.parse(str(expression or "0"), mode="eval")


def _normalized_context(context: dict) -> dict:
    values = dict(context or {})
    values.setdefault("pi", math.pi)
    values.setdefault("e", math.e)
    values.setdefault("np", np)
    for name, function in _SAFE_FUNCTIONS.items():
        values.setdefault(name, function)
    return values


def _safe_numpy_attr(name: str):
    if name.startswith("_") or name not in _SAFE_NUMPY_ATTRS:
        raise ValueError(f"Unsupported numpy attribute: {name}")
    value = getattr(np, name)
    if callable(value) or isinstance(value, (int, float, np.number)):
        return value
    raise ValueError(f"Unsupported numpy attribute: {name}")


def safe_math_names() -> set[str]:
    return set(_SAFE_FUNCTIONS) | {"pi", "e", "np"}


def _is_safe_function(function) -> bool:
    if function in _SAFE_FUNCTIONS.values():
        return True
    if callable(function) and getattr(function, "__module__", "").startswith("numpy"):
        return True
    return callable(function) and bool(getattr(function, "__dataprep_safe_function__", False))


def _eval_node(node: ast.AST, context: dict):
    if isinstance(node, ast.Expression):
        return _eval_node(node.body, context)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float, bool)):
            return node.value
        raise ValueError("Only numeric constants are allowed.")
    if isinstance(node, ast.Name):
        if node.id.startswith("__"):
            raise ValueError("Unsafe name.")
        if node.id in context:
            return context[node.id]
        raise NameError(f"name '{node.id}' is not defined")
    if isinstance(node, ast.Attribute):
        value = _eval_node(node.value, context)
        if value is np:
            return _safe_numpy_attr(node.attr)
        raise ValueError("Only numpy attributes are allowed.")
    if isinstance(node, ast.UnaryOp):
        value = _eval_node(node.operand, context)
        if isinstance(node.op, ast.UAdd):
            return +value
        if isinstance(node.op, ast.USub):
            return -value
        raise ValueError("Unsupported unary operator.")
    if isinstance(node, ast.BinOp):
        left = _eval_node(node.left, context)
        right = _eval_node(node.right, context)
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            return left / right
        if isinstance(node.op, ast.FloorDiv):
            return left // right
        if isinstance(node.op, ast.Mod):
            return left % right
        if isinstance(node.op, ast.Pow):
            return left ** right
        raise ValueError("Unsupported binary operator.")
    if isinstance(node, ast.Call):
        if node.keywords:
            raise ValueError("Keyword arguments are not supported in formulas.")
        function = _eval_node(node.func, context)
        if not _is_safe_function(function):
            raise ValueError("Unsupported function call.")
        args = [_eval_node(arg, context) for arg in node.args]
        return function(*args)
    if isinstance(node, ast.Compare):
        left = _eval_node(node.left, context)
        comparisons = []
        for operator, comparator in zip(node.ops, node.comparators):
            right = _eval_node(comparator, context)
            if isinstance(operator, ast.Lt):
                result = left < right
            elif isinstance(operator, ast.LtE):
                result = left <= right
            elif isinstance(operator, ast.Gt):
                result = left > right
            elif isinstance(operator, ast.GtE):
                result = left >= right
            elif isinstance(operator, ast.Eq):
                result = left == right
            elif isinstance(operator, ast.NotEq):
                result = left != right
            else:
                raise ValueError("Unsupported comparison operator.")
            comparisons.append(result)
            left = right
        result = comparisons[0]
        for comparison in comparisons[1:]:
            result = result & comparison
        return result
    raise ValueError(f"Unsupported formula syntax: {type(node).__name__}")


def _can_try_numexpr(expression: str) -> bool:
    text = str(expression or "")
    return ne is not None and "np." not in text and "__" not in text


def _numexpr_context(context: dict) -> dict:
    values = {}
    for key, value in context.items():
        if key == "np" or callable(value):
            continue
        if pd is not None and isinstance(value, pd.Series):
            values[key] = value.to_numpy()
        elif isinstance(value, (np.ndarray, int, float, bool, np.number)):
            values[key] = value
    values.setdefault("pi", math.pi)
    values.setdefault("e", math.e)
    return values


def safe_eval_math_expression(expression: str, context: dict):
    expression = str(expression or "0")
    has_callable_overrides = any(callable(value) for value in (context or {}).values())
    if not has_callable_overrides and _can_try_numexpr(expression):
        try:
            return ne.evaluate(expression, local_dict=_numexpr_context(_normalized_context(context)))
        except Exception as exc:
            log_silent_exception("formula_evaluator.py:181", exc)
    parsed = _parse_expression(expression)
    return _eval_node(parsed, _normalized_context(context))
