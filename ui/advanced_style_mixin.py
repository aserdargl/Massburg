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
    QAbstractItemView, QButtonGroup, QCheckBox, QColorDialog, QDialog, QDialogButtonBox,
    QDoubleSpinBox, QFileDialog, QFormLayout, QFrame, QGraphicsDropShadowEffect, QGridLayout,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu,
    QMessageBox, QPushButton, QScrollArea, QSizePolicy, QSlider, QSpinBox, QSplitter,
    QStyle, QStyleOptionViewItem, QStyledItemDelegate, QStackedWidget, QTableWidget,
    QTableWidgetItem, QTextEdit, QVBoxLayout, QWidget,
)

from advanced_math_service import AdvancedVariable, advanced_equation_symbol, clean_advanced_variable, evaluate_advanced_implicit, evaluate_advanced_plot, evaluate_advanced_surface, expression_variable_names
from app_utils import attach_scientific_text_normalizer
from widgets import CompactButtonStepper, CompactDoubleButtonStepper, NoWheelDoubleSpinBox, NoWheelSpinBox, plotter_stepper_style_sheet
from ui.advanced_constants import *
from ui.advanced_dialog_widgets import AdvancedEquationDelegate, ButtonSettingsDialog, EquationColorDialog, EquationDomainDialog, EquationExamplesDialog


class AdvancedStyleMixin:
    def _set_dialog_style(self):
        self.setStyleSheet(
            """
            QDialog#AdvancedEquationDialog {
                background: #EEF1F2;
                font-family: "Segoe UI";
                font-size: 10pt;
            }
            QFrame#AdvancedStudioHeader {
                background: #314247;
                border: 1px solid #73817E;
                border-radius: 5px;
            }
            QLabel#AdvancedStudioTitle {
                color: #FFFFFF;
                font-size: 17pt;
                font-weight: 700;
            }
            QLabel#AdvancedStudioSubtitle {
                color: #D7DFDE;
                font-size: 9pt;
            }
            QPushButton#HeaderWarmButton {
                background: #596F73;
                border: 1px solid rgba(255, 255, 255, 80);
                border-radius: 5px;
                color: #FFFFFF;
                padding: 0;
            }
            QPushButton#HeaderWarmButton:hover {
                background: #657D82;
            }
            QPushButton#HeaderWarmButton[buttonStyleId="NewButton"] {
                background: #5F7F75;
                border-color: rgba(255, 255, 255, 78);
            }
            QPushButton#HeaderWarmButton[buttonStyleId="NewButton"]:hover {
                background: #6B8A81;
            }
            QPushButton#HeaderWarmButton[buttonStyleId="OpenButton"] {
                background: #5B718C;
                border-color: rgba(255, 255, 255, 78);
            }
            QPushButton#HeaderWarmButton[buttonStyleId="OpenButton"]:hover {
                background: #677E99;
            }
            QPushButton#HeaderWarmButton[buttonStyleId="SaveButton"] {
                background: #6F8059;
                border-color: rgba(255, 255, 255, 78);
            }
            QPushButton#HeaderWarmButton[buttonStyleId="SaveButton"]:hover {
                background: #7B8D64;
            }
            QPushButton#HeaderWarmButton[buttonStyleId="SaveAsButton"] {
                background: #786A8A;
                border-color: rgba(255, 255, 255, 78);
            }
            QPushButton#HeaderWarmButton[buttonStyleId="SaveAsButton"]:hover {
                background: #857697;
            }
            QPushButton#HeaderWarmButton[buttonStyleId="HeaderScienceButton"] {
                background: #E9EFEA;
                border-color: #A8B7AD;
                color: #263A32;
            }
            QPushButton#HeaderWarmButton[buttonStyleId="HeaderScienceButton"]:hover {
                background: #DDE8E1;
                border-color: #8FA395;
            }
            QPushButton#HeaderWarmButton[buttonStyleId="HeaderAboutButton"] {
                background: #EFEAE2;
                border-color: #B8AD9A;
                color: #3C342A;
            }
            QPushButton#HeaderWarmButton[buttonStyleId="HeaderAboutButton"]:hover {
                background: #E5DED2;
                border-color: #A99C86;
            }
            QPushButton#HeaderWarmButton[buttonStyleId="HeaderEnglishButton"] {
                background: #9C4E4E;
                border-color: #C89494;
                color: #FFFFFF;
            }
            QPushButton#HeaderWarmButton[buttonStyleId="HeaderEnglishButton"]:hover {
                background: #AD5D5D;
            }
            QPushButton#HeaderWarmButton[buttonStyleId="HeaderTurkishButton"] {
                background: #4E648F;
                border-color: #9AA9C5;
                color: #FFFFFF;
            }
            QPushButton#HeaderWarmButton[buttonStyleId="HeaderTurkishButton"]:hover {
                background: #5B729F;
            }
            QFrame#AdvancedEquationTypePanel {
                background: #FAFAF7;
                border: 1px solid #B8C2BF;
                border-radius: 7px;
            }
            QFrame#AdvancedTopSettingsToolbar {
                background: #FAFAF7;
                border: 1px solid #B8C2BF;
                border-radius: 7px;
            }
            QFrame#AdvancedEquationTablePanel,
            QFrame#AdvancedVariablePanel,
            QFrame#AdvancedExamplesPanel {
                background: rgba(250, 250, 247, 218);
                border: 1px solid #B8C2BF;
                border-radius: 6px;
            }
            QFrame#AdvancedEquationEditCluster,
            QFrame#AdvancedEquationAngleCluster,
            QFrame#AdvancedImplicitGenerateCluster,
            QFrame#AdvancedEquationSTLCluster,
            QFrame#AdvancedEquationGenerateCluster {
                background: rgba(250, 250, 247, 198);
                border: 1px solid #B8C2BF;
                border-radius: 6px;
            }
            QScrollArea#AdvancedLeftScroll {
                background: transparent;
                border: none;
            }
            QScrollArea#AdvancedLeftScroll > QWidget > QWidget {
                background: transparent;
            }
            QSplitter#AdvancedContentSplitter::handle {
                background: #A7B5B0;
                border-radius: 3px;
            }
            QSplitter#AdvancedContentSplitter::handle:hover {
                background: #6D7C78;
            }
            QSplitter#AdvancedRightColumnSplitter::handle,
            QSplitter#AdvancedPlotEquationSplitter::handle {
                background: #B8C2BF;
                border-radius: 3px;
            }
            QSplitter#AdvancedRightColumnSplitter::handle:hover,
            QSplitter#AdvancedPlotEquationSplitter::handle:hover {
                background: #7A8884;
            }
            QScrollArea#EquationTypeButtonScroll {
                background: transparent;
                border: none;
            }
            QScrollArea#AdvancedEquationControlScroll {
                background: transparent;
                border: none;
            }
            QScrollArea#AdvancedEquationControlScroll > QWidget > QWidget,
            QWidget#EquationTypeButtonStrip {
                background: transparent;
                border: none;
            }
            QMenu {
                background: #FAFAF7;
                border: 1px solid #B8C2BF;
                border-radius: 5px;
                color: #1F2A2E;
                padding: 4px;
            }
            QMenu::item {
                min-height: 20px;
                padding: 3px 20px 3px 18px;
                border-radius: 4px;
            }
            QMenu::item:selected {
                background: #E2EAE7;
                color: #162428;
            }
            QMenu::indicator {
                width: 9px;
                height: 9px;
                left: 5px;
            }
            QMenu::indicator:checked {
                image: none;
                background: #5B7FA5;
                border: 1px solid #DCE8EF;
                border-radius: 4px;
            }
            QFrame#AdvancedPanel {
                background: #FAFAF7;
                border: 1px solid #B8C2BF;
                border-radius: 7px;
            }
            QPushButton#EquationTypeButton {
                min-height: 34px;
                max-height: 34px;
                border: 1px solid #9FAEAA;
                border-radius: 5px;
                padding: 0;
                background: #EEF3F1;
                color: #1F2A2E;
                font-size: 9.5pt;
            }
            QPushButton#EquationTypeButton:hover {
                background: #E2EAE7;
                border-color: #829792;
            }
            QPushButton#EquationTypeButton[buttonStyleId="EquationType_1_Explicit"] {
                background: #6E8491;
                border-color: #526A77;
                color: #FFFFFF;
            }
            QPushButton#EquationTypeButton[buttonStyleId="EquationType_2_Implicit"] {
                background: #79728F;
                border-color: #5F5874;
                color: #FFFFFF;
            }
            QPushButton#EquationTypeButton[buttonStyleId="EquationType_3_ParametricCurve"] {
                background: #718D73;
                border-color: #58705B;
                color: #FFFFFF;
            }
            QPushButton#EquationTypeButton[buttonStyleId="EquationType_4_ParametricSurface"] {
                background: #668D89;
                border-color: #4D706C;
                color: #FFFFFF;
            }
            QPushButton#EquationTypeButton[buttonStyleId="EquationType_5_PolarCylindrical"] {
                background: #A47E58;
                border-color: #80603F;
                color: #FFFFFF;
            }
            QPushButton#EquationTypeButton[buttonStyleId="EquationType_6_Spherical"] {
                background: #8C6F89;
                border-color: #6E526B;
                color: #FFFFFF;
            }
            QPushButton#EquationTypeButton[buttonStyleId="EquationType_7_InequalityRegion"] {
                background: #9A6967;
                border-color: #78504E;
                color: #FFFFFF;
            }
            QPushButton#EquationTypeButton[buttonStyleId="EquationType_8_SystemIntersection"] {
                background: #82769E;
                border-color: #655A7C;
                color: #FFFFFF;
            }
            QPushButton#EquationTypeButton[buttonStyleId="EquationType_9_DifferentialODE"] {
                background: #678EA0;
                border-color: #4D7181;
                color: #FFFFFF;
            }
            QPushButton#EquationTypeButton[buttonStyleId="EquationType_1_Explicit"]:checked {
                background: #435E6B;
                border: 2px solid #D7E4EA;
                color: #FFFFFF;
            }
            QPushButton#EquationTypeButton[buttonStyleId="EquationType_2_Implicit"]:checked {
                background: #554E6F;
                border: 2px solid #E0DBEF;
                color: #FFFFFF;
            }
            QPushButton#EquationTypeButton[buttonStyleId="EquationType_3_ParametricCurve"]:checked {
                background: #4C6A4F;
                border: 2px solid #DDEADC;
                color: #FFFFFF;
            }
            QPushButton#EquationTypeButton[buttonStyleId="EquationType_4_ParametricSurface"]:checked {
                background: #426C68;
                border: 2px solid #D8E9E6;
                color: #FFFFFF;
            }
            QPushButton#EquationTypeButton[buttonStyleId="EquationType_5_PolarCylindrical"]:checked {
                background: #7A5736;
                border: 2px solid #F0E0CC;
                color: #FFFFFF;
            }
            QPushButton#EquationTypeButton[buttonStyleId="EquationType_6_Spherical"]:checked {
                background: #674A64;
                border: 2px solid #EAD9E8;
                color: #FFFFFF;
            }
            QPushButton#EquationTypeButton[buttonStyleId="EquationType_7_InequalityRegion"]:checked {
                background: #724846;
                border: 2px solid #EBD6D5;
                color: #FFFFFF;
            }
            QPushButton#EquationTypeButton[buttonStyleId="EquationType_8_SystemIntersection"]:checked {
                background: #5D527B;
                border: 2px solid #E2DDEF;
                color: #FFFFFF;
            }
            QPushButton#EquationTypeButton[buttonStyleId="EquationType_9_DifferentialODE"]:checked {
                background: #416D80;
                border: 2px solid #D8E8EF;
                color: #FFFFFF;
            }
            QPushButton#EquationTypeButton:pressed {
                background: #32413E;
            }
            QLabel#AdvancedLabel,
            QLabel#AdvancedStatus {
                color: #3D4A4E;
                font-size: 10pt;
            }
            QLabel#AdvancedStepperLabel {
                color: #3D4A4E;
                font-size: 10pt;
                padding: 0;
                margin: 0;
            }
            QPushButton#GeometryPreviewObjectButton {
                background: #EEF3F1;
                border: 1px solid #9FAEAA;
                border-radius: 5px;
                color: #1F2A2E;
                padding: 0;
                font-size: 9pt;
            }
            QPushButton#GeometryPreviewObjectButton:hover {
                background: #E2EAE7;
                border-color: #829792;
            }
            QPushButton#GeometryPreviewObjectButton:pressed {
                background: #D3DDD9;
            }
            QPushButton#GeometryPreviewObjectButton:checked {
                background: #D7E3D1;
                border-color: #6F8F72;
                color: #244329;
            }
            QPushButton#EquationDomainButton {
                background: #F1F4F2;
                border: 1px solid #9FAEAA;
                border-radius: 4px;
                color: #2E3A3D;
                padding: 0;
                font-size: 8pt;
            }
            QPushButton#EquationDomainButton:hover {
                background: #E2EAE7;
                border-color: #829792;
            }
            QPushButton#EquationDomainButton:pressed {
                background: #D3DDD9;
                border-color: #687B76;
            }
            QPushButton#EquationDomainSameButton,
            QPushButton#EquationDomainDefButton {
                background: #EEF3F1;
                border: 1px solid #9FAEAA;
                border-radius: 4px;
                color: #2E3A3D;
                padding: 0;
                font-size: 8pt;
            }
            QPushButton#EquationDomainSameButton:hover,
            QPushButton#EquationDomainDefButton:hover {
                background: #E2EAE7;
                border-color: #829792;
            }
            QPushButton#EquationDomainSameButton:checked {
                background: #D7E3D1;
                border-color: #6F8F72;
                color: #244329;
            }
            QLabel#AdvancedVariableSectionTitle {
                color: #2E3A3D;
                font-size: 9pt;
                font-weight: 700;
                padding: 1px 2px;
            }
            QFrame#AdvancedVariableSeparator {
                color: #B8C2BF;
                background: #B8C2BF;
                border: none;
                min-height: 1px;
                max-height: 1px;
            }
            QWidget#AdvancedGraphViewCluster {
                background: rgba(250, 250, 247, 198);
                border: 1px solid #B8C2BF;
                border-radius: 6px;
            }
            QWidget#AdvancedGraphViewCluster QPushButton#GeometryPreviewObjectButton {
                background: rgba(238, 243, 241, 120);
            }
            QWidget#AdvancedGraphViewCluster QPushButton#GeometryPreviewObjectButton:hover {
                background: rgba(226, 234, 231, 175);
            }
            QWidget#AdvancedGraphViewCluster QPushButton#GeometryPreviewObjectButton:pressed {
                background: rgba(211, 221, 217, 185);
            }
            QWidget#AdvancedGraphViewCluster QPushButton#GeometryPreviewObjectButton:checked {
                background: rgba(215, 227, 209, 175);
                border-color: #6F8F72;
                color: #244329;
            }
            QTableWidget#AdvancedVariableTable,
            QTableWidget#AdvancedEquationVariableTable {
                border: 1px solid #111827;
                border-radius: 0;
                background: #FBFBF8;
                gridline-color: #A7B5B0;
                color: #1F2A2E;
                font-size: 10pt;
                padding: 0;
            }
            QTableWidget#AdvancedVariableTable::item,
            QTableWidget#AdvancedEquationVariableTable::item {
                padding: 0;
                margin: 0;
            }
            QTableWidget#AdvancedEquationTable {
                border: 1px solid #111827;
                border-radius: 0;
                background: #FBFBF8;
                gridline-color: #A7B5B0;
                color: #1F2A2E;
                font-size: 10pt;
                padding: 0;
            }
            QTableWidget#AdvancedEquationTable::item {
                padding: 0;
                margin: 0;
            }
            QTableWidget#AdvancedEquationTable::item:selected {
                background: #E7ECEA;
                color: #1F2A2E;
            }
            QTableWidget#AdvancedEquationTable QHeaderView::section {
                background: #DFE7E4;
                border: 0;
                border-right: 1px solid #A7B5B0;
                border-bottom: 1px solid #A7B5B0;
                padding: 0;
                color: #3D4A4E;
                font-size: 10pt;
                font-weight: 600;
            }
            QTableWidget#AdvancedVariableTable QHeaderView::section,
            QTableWidget#AdvancedEquationVariableTable QHeaderView::section {
                background: #DFE7E4;
                border: 0;
                border-right: 1px solid #A7B5B0;
                border-bottom: 1px solid #A7B5B0;
                padding: 0;
                color: #3D4A4E;
                font-size: 10pt;
                font-weight: 600;
            }
            QTextEdit#AdvancedHelpBox {
                border: 1px solid #C9D2CF;
                border-radius: 5px;
                background: #FBFBF8;
                color: #3D4A4E;
                font-size: 10pt;
                padding: 4px 6px;
            }
            QSlider::groove:horizontal {
                height: 5px;
                border-radius: 2px;
                background: #C9D2CF;
            }
            QSlider::handle:horizontal {
                width: 12px;
                height: 12px;
                margin: -4px 0;
                border-radius: 5px;
                background: #6E8491;
            }
            QPushButton#ToolWarmButton {
                min-height: 25px;
                max-height: 25px;
                border: 1px solid #9FAEAA;
                border-radius: 5px;
                padding: 0;
                background: #EEF3F1;
                color: #1F2A2E;
                font-size: 9pt;
            }
            QPushButton#ToolWarmButton:hover {
                background: #E2EAE7;
                border-color: #829792;
            }
            QPushButton#ToolWarmButton:pressed {
                background: #D3DDD9;
            }
            """
        )

