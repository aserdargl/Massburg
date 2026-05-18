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


class AdvancedLayoutMixin:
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
        self.equation_table.horizontalHeader().sectionClicked.connect(self._on_equation_header_clicked)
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
        equation_buttons.addWidget(self._build_stl_control_cluster())
        self.btn_infill_preview = self._make_graph_toolbar_button("Infill", 52, "Show or hide internal fill preview lines for explicit filled volumes", checkable=True)
        self.btn_infill_preview.setChecked(bool(getattr(self, "_show_infill_preview", False)))
        self.btn_infill_preview.toggled.connect(self._set_infill_preview_enabled)
        equation_buttons.addWidget(self._make_equation_button_cluster("AdvancedEquationInfillCluster", self.btn_infill_preview))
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

        self.btn_export_stl = QPushButton("Export STL")
        self.btn_export_stl.setObjectName("ToolWarmButton")
        self.btn_export_stl.setProperty("buttonStyleId", "STLExportButton")
        self.btn_export_stl.setFixedSize(82, 25)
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

    def _build_stl_control_cluster(self) -> QFrame:
        cluster = QFrame()
        cluster.setObjectName("AdvancedEquationSTLCluster")
        cluster.setFrameShape(QFrame.Shape.StyledPanel)
        layout = QHBoxLayout(cluster)
        layout.setContentsMargins(6, 4, 6, 4)
        layout.setSpacing(4)

        thickness_label = self._make_stepper_label("Thick")
        thickness_label.setToolTip("STL shell thickness or single-surface fill thickness")
        self.stl_thickness_spin = CompactDoubleButtonStepper(0.0, 1.0e6, float(self._stl_thickness))
        self.stl_thickness_spin.setObjectName("STLCompactStepper")
        self.stl_thickness_spin.setDecimals(4)
        self.stl_thickness_spin.setSingleStep(0.1)
        self.stl_thickness_spin.setFixedSize(58, 25)
        self.stl_thickness_spin.valueChanged.connect(self._set_stl_thickness)

        resolution_label = self._make_stepper_label("Res")
        resolution_label.setToolTip("STL mesh/export resolution")
        self.stl_resolution_stepper = CompactButtonStepper(20, 180, int(self._stl_resolution))
        self.stl_resolution_stepper.setObjectName("STLCompactStepper")
        self.stl_resolution_stepper.setFixedSize(45, 25)
        self.stl_resolution_stepper.valueChanged.connect(self._set_stl_resolution)

        self.btn_stl_watertight = self._make_graph_toolbar_button("WT", 32, "Close/cap STL mesh when possible", checkable=True)
        self.btn_stl_watertight.setChecked(bool(self._stl_watertight))
        self.btn_stl_watertight.toggled.connect(self._set_stl_watertight)

        self.btn_stl_fill_between = self._make_graph_toolbar_button("Fill", 42, "Fill between paired explicit surfaces or use thickness", checkable=True)
        self.btn_stl_fill_between.setChecked(bool(self._stl_fill_between))
        self.btn_stl_fill_between.toggled.connect(self._set_stl_fill_between)

        for widget in (
            thickness_label,
            self.stl_thickness_spin,
            resolution_label,
            self.stl_resolution_stepper,
            self.btn_stl_watertight,
            self.btn_stl_fill_between,
            self.btn_export_stl,
        ):
            layout.addWidget(widget)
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

