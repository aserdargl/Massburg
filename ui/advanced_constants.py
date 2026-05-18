from PyQt6.QtCore import Qt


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
EQ_COL_THICKNESS_DIRECTION = 0
EQ_COL_THICKNESS = 1
EQ_COL_MIN_INCLUSIVE = 2
EQ_COL_MIN = 3
EQ_COL_MAX = 4
EQ_COL_MAX_INCLUSIVE = 5
EQ_COL_DOMAIN = 6
EQ_COL_NAME = 7
EQ_COL_EXPRESSION = 8
EQ_ROLE_COLOR = int(Qt.ItemDataRole.UserRole)
EQ_ROLE_VISIBLE = int(Qt.ItemDataRole.UserRole) + 1
EQ_ROLE_DOMAIN = int(Qt.ItemDataRole.UserRole) + 2
EQ_ROLE_PRECISION = int(Qt.ItemDataRole.UserRole) + 3
EQ_ROLE_STL_ROLE = int(Qt.ItemDataRole.UserRole) + 4
EQ_ROLE_RANGE_ENABLED = int(Qt.ItemDataRole.UserRole) + 5
EQ_ROLE_THICKNESS = int(Qt.ItemDataRole.UserRole) + 6
EQ_ROLE_THICKNESS_DIRECTION = int(Qt.ItemDataRole.UserRole) + 7
EQ_ROLE_THICKNESS_PRECISION = int(Qt.ItemDataRole.UserRole) + 8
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
