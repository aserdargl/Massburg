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


from ui.advanced_constants import (
    ADVANCED_COLOR_ALPHA,
    ADVANCED_EQUATION_COLORS,
    ADVANCED_EXAMPLE_DEFAULTS,
    ADVANCED_STATE_VERSION,
    ADVANCED_STEPPER_HEIGHT,
    EQ_COL_DOMAIN,
    EQ_COL_EXPRESSION,
    EQ_COL_MAX,
    EQ_COL_MAX_INCLUSIVE,
    EQ_COL_MIN,
    EQ_COL_MIN_INCLUSIVE,
    EQ_COL_NAME,
    EQ_COLORED_COLUMNS,
    EQ_ROLE_COLOR,
    EQ_ROLE_DOMAIN,
    EQ_ROLE_PRECISION,
    EQ_ROLE_RANGE_ENABLED,
    EQ_ROLE_STL_ROLE,
    EQ_ROLE_VISIBLE,
    EQUATION_TYPE_BUTTON_LABELS,
    EQUATION_TYPE_DEFINITIONS,
    IMPLICIT_RESOLUTION_PRESETS,
    SLIDER_STEPS,
    SURFACE_SAMPLE_COUNT,
    VAR_COL_MAX,
    VAR_COL_MAX_INCLUSIVE,
    VAR_COL_MIN,
    VAR_COL_MIN_INCLUSIVE,
    VAR_COL_NAME,
    VAR_COL_SLIDER,
    VAR_COL_VALUE,
    VAR_ROLE_PRECISION,
)
from ui.advanced_dialog_widgets import (
    AdvancedEquationDelegate,
    ButtonSettingsDialog,
    EquationColorDialog,
    EquationDomainDialog,
    EquationExamplesDialog,
)
from ui.advanced_stl_mixin import AdvancedSTLMixin
from ui.advanced_layout_mixin import AdvancedLayoutMixin
from ui.advanced_button_style_mixin import AdvancedButtonStyleMixin
from ui.advanced_style_mixin import AdvancedStyleMixin
from ui.advanced_equation_mixin import AdvancedEquationMixin
from ui.advanced_state_mixin import AdvancedStateMixin
from ui.advanced_variable_mixin import AdvancedVariableMixin
from ui.advanced_render_mixin import AdvancedRenderMixin


class AdvancedEquationDialog(
    QDialog,
    AdvancedLayoutMixin,
    AdvancedButtonStyleMixin,
    AdvancedStyleMixin,
    AdvancedEquationMixin,
    AdvancedStateMixin,
    AdvancedVariableMixin,
    AdvancedRenderMixin,
    AdvancedSTLMixin,
):
    def __init__(self, parent):
        super().__init__(parent)
        self.parent_window = parent
        self.setObjectName("AdvancedEquationDialog")
        self.setWindowTitle("Advanced")
        self._enable_standard_window_controls()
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
        self._graph_view_elev = 26
        self._graph_view_azim = -55
        self._stl_watertight = True
        self._stl_resolution = 70
        self._stl_fill_between = False
        self._show_infill_preview = False
        self._initial_view_fit_done = False
        self._build_ui()
        self._disable_button_default_activation()
        self._set_dialog_style()
        self._register_button_settings_targets()
        self._apply_button_settings()
        self._apply_advanced_state_payload(self._advanced_example_payload("Explicit"))
        self._active_equation_type = "Explicit"
        self._restore_dialog_user_layout()
        self._schedule_redraw()

    def _enable_standard_window_controls(self):
        flags = self.windowFlags()
        flags |= Qt.WindowType.Window
        flags |= Qt.WindowType.WindowMinimizeButtonHint
        flags |= Qt.WindowType.WindowMaximizeButtonHint
        flags |= Qt.WindowType.WindowCloseButtonHint
        flags &= ~Qt.WindowType.WindowContextHelpButtonHint
        self.setWindowFlags(flags)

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

    def showEvent(self, event):
        super().showEvent(event)
        if self._initial_view_fit_done:
            return
        self._initial_view_fit_done = True
        QTimer.singleShot(0, self._schedule_redraw)
        QTimer.singleShot(150, self._schedule_redraw)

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

