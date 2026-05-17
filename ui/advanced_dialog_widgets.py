from PyQt6.QtCore import Qt
from PyQt6.QtGui import QBrush, QColor, QValidator
from PyQt6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QStyle,
    QStyleOptionViewItem,
    QStyledItemDelegate,
    QTextEdit,
    QVBoxLayout,
)

from app_utils import attach_scientific_text_normalizer
from widgets import CompactButtonStepper, CompactDoubleButtonStepper, NoWheelDoubleSpinBox, plotter_stepper_style_sheet


class AdvancedEquationDelegate(QStyledItemDelegate):
    def paint(self, painter, option, index):
        option = QStyleOptionViewItem(option)
        option.state &= ~QStyle.StateFlag.State_Selected
        option.state &= ~QStyle.StateFlag.State_HasFocus
        background = index.data(Qt.ItemDataRole.BackgroundRole)
        if isinstance(background, QBrush):
            painter.fillRect(option.rect, background)
            option.backgroundBrush = background
        super().paint(painter, option, index)

    def createEditor(self, parent, option, index):
        editor = super().createEditor(parent, option, index)
        if isinstance(editor, QLineEdit):
            attach_scientific_text_normalizer(editor)
        return editor


class AdvancedValueSpinBox(NoWheelDoubleSpinBox):
    def textFromValue(self, value: float) -> str:
        return f"{float(value):.12g}"

    def valueFromText(self, text: str) -> float:
        cleaned = str(text or "").strip().replace(",", ".")
        if cleaned in {"", "+", "-", ".", "+.", "-."}:
            return float(self.value())
        try:
            value = float(cleaned)
        except ValueError:
            return float(self.value())
        return min(max(value, float(self.minimum())), float(self.maximum()))

    def validate(self, text: str, pos: int):
        cleaned = str(text or "").strip().replace(",", ".")
        if cleaned in {"", "+", "-", ".", "+.", "-."}:
            return (QValidator.State.Intermediate, text, pos)
        try:
            value = float(cleaned)
        except ValueError:
            return (QValidator.State.Invalid, text, pos)
        if float(self.minimum()) <= value <= float(self.maximum()):
            return (QValidator.State.Acceptable, text, pos)
        return (QValidator.State.Intermediate, text, pos)


class EquationColorDialog(QDialog):
    def __init__(self, current: QColor, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Equation color")
        self.setObjectName("EquationColorDialog")
        self._apply_to_all = False
        self._syncing_alpha = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        self.color_dialog = QColorDialog(current, self)
        self.color_dialog.setOptions(
            QColorDialog.ColorDialogOption.DontUseNativeDialog
            | QColorDialog.ColorDialogOption.NoButtons
            | QColorDialog.ColorDialogOption.ShowAlphaChannel
        )
        self.color_dialog.currentColorChanged.connect(self._sync_alpha_from_color)
        layout.addWidget(self.color_dialog)

        alpha_row = QHBoxLayout()
        alpha_row.setContentsMargins(0, 0, 0, 0)
        alpha_row.setSpacing(5)
        alpha_label = QLabel("Opacity")
        alpha_label.setObjectName("AdvancedLabel")
        self.alpha_spin = QSpinBox()
        self.alpha_spin.setObjectName("WarmSpinBox")
        self.alpha_spin.setRange(0, 100)
        self.alpha_spin.setSuffix("%")
        self.alpha_spin.setValue(round(current.alpha() / 255 * 100))
        self.alpha_spin.setFixedSize(62, 25)
        self.alpha_spin.setStyleSheet(plotter_stepper_style_sheet("QSpinBox#WarmSpinBox"))
        self.alpha_spin.lineEdit().setStyleSheet("QLineEdit { padding: 0; margin: 0; border: none; background: transparent; }")
        self.alpha_spin.valueChanged.connect(self._sync_alpha_to_color)
        self.apply_all_check = QCheckBox("Apply to all")
        self.apply_all_check.setObjectName("AdvancedLabel")
        alpha_row.addWidget(alpha_label)
        alpha_row.addWidget(self.alpha_spin)
        alpha_row.addStretch(1)
        alpha_row.addWidget(self.apply_all_check)
        layout.addLayout(alpha_row)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.apply_all_button = buttons.addButton("Apply to all", QDialogButtonBox.ButtonRole.ActionRole)
        self.apply_all_button.clicked.connect(self._accept_apply_to_all)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _sync_alpha_to_color(self, value: int):
        if self._syncing_alpha:
            return
        self._syncing_alpha = True
        color = self.color_dialog.currentColor()
        color.setAlpha(round(max(0, min(100, int(value))) / 100 * 255))
        self.color_dialog.setCurrentColor(color)
        self._syncing_alpha = False

    def _sync_alpha_from_color(self, color: QColor):
        if self._syncing_alpha:
            return
        self._syncing_alpha = True
        self.alpha_spin.setValue(round(color.alpha() / 255 * 100))
        self._syncing_alpha = False

    def _accept_apply_to_all(self):
        self._apply_to_all = True
        self.accept()

    def selected_color(self) -> QColor:
        color = self.color_dialog.currentColor()
        color.setAlpha(round(self.alpha_spin.value() / 100 * 255))
        return color

    def apply_to_all(self) -> bool:
        return bool(self._apply_to_all or self.apply_all_check.isChecked())


class ButtonSettingsDialog(QDialog):
    def __init__(self, button: QPushButton, entry: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Button Settings")
        self.setObjectName("ButtonSettingsDialog")
        self._bg_color = str(entry.get("bg_color") or "#E5E7EB")
        self._text_color = str(entry.get("text_color") or "#111827")
        self._border_color = str(entry.get("border_color") or "#9CA3AF")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(5)
        self.text_edit = QLineEdit(str(entry.get("text") if entry.get("text") is not None else button.text()))
        self.width_spin = QSpinBox()
        self.width_spin.setRange(20, 220)
        self.width_spin.setValue(int(entry.get("width") or button.width() or 70))
        self.height_spin = QSpinBox()
        self.height_spin.setRange(20, 80)
        self.height_spin.setValue(int(entry.get("height") or button.height() or 25))
        self.border_width_spin = QSpinBox()
        self.border_width_spin.setRange(0, 8)
        self.border_width_spin.setValue(int(entry.get("border_width", 1)))
        self.effect_3d = QCheckBox("3D effect")
        self.effect_3d.setChecked(bool(entry.get("effect_3d_enabled", False)))
        self.bg_button = QPushButton("Background")
        self.bg_button.clicked.connect(self._choose_bg_color)
        self.text_button = QPushButton("Text")
        self.text_button.clicked.connect(self._choose_text_color)
        self.border_button = QPushButton("Border")
        self.border_button.clicked.connect(self._choose_border_color)
        form.addRow("Name", self.text_edit)
        form.addRow("Width", self.width_spin)
        form.addRow("Height", self.height_spin)
        form.addRow("Color", self.bg_button)
        form.addRow("Text color", self.text_button)
        form.addRow("Border color", self.border_button)
        form.addRow("Border width", self.border_width_spin)
        form.addRow("", self.effect_3d)
        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._refresh_color_buttons()

    def _refresh_color_buttons(self):
        for button, color in ((self.bg_button, self._bg_color), (self.text_button, self._text_color), (self.border_button, self._border_color)):
            qcolor = QColor(color)
            if not qcolor.isValid():
                qcolor = QColor("#E5E7EB")
            text = "#111827" if 0.299 * qcolor.red() + 0.587 * qcolor.green() + 0.114 * qcolor.blue() > 150 else "#FFFFFF"
            button.setStyleSheet(f"QPushButton {{ background: {qcolor.name()}; color: {text}; }}")

    def _choose_bg_color(self):
        color = QColorDialog.getColor(QColor(self._bg_color), self, "Button color")
        if color.isValid():
            self._bg_color = color.name()
            self._refresh_color_buttons()

    def _choose_text_color(self):
        color = QColorDialog.getColor(QColor(self._text_color), self, "Button text color")
        if color.isValid():
            self._text_color = color.name()
            self._refresh_color_buttons()

    def _choose_border_color(self):
        color = QColorDialog.getColor(QColor(self._border_color), self, "Button border color")
        if color.isValid():
            self._border_color = color.name()
            self._refresh_color_buttons()

    def style_entry(self) -> dict:
        return {
            "text": self.text_edit.text(),
            "width": int(self.width_spin.value()),
            "height": int(self.height_spin.value()),
            "bg_color": self._bg_color,
            "text_color": self._text_color,
            "border_color": self._border_color,
            "border_width": int(self.border_width_spin.value()),
            "effect_3d_enabled": bool(self.effect_3d.isChecked()),
        }


class STLSettingsDialog(QDialog):
    def __init__(self, thickness: float, watertight: bool, resolution: int, fill_between: bool, parent=None):
        super().__init__(parent)
        self.setWindowTitle("STL Settings")
        self.setObjectName("STLSettingsDialog")
        self.setFixedWidth(260)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        form_panel = QFrame()
        form_panel.setObjectName("STLSettingsPanel")
        form_layout = QGridLayout(form_panel)
        form_layout.setContentsMargins(8, 8, 8, 8)
        form_layout.setHorizontalSpacing(8)
        form_layout.setVerticalSpacing(7)

        self.thickness_spin = CompactDoubleButtonStepper(0.0, 1.0e6, max(0.0, float(thickness)))
        self.thickness_spin.setObjectName("STLCompactStepper")
        self.thickness_spin.setRange(0.0, 1.0e6)
        self.thickness_spin.setDecimals(4)
        self.thickness_spin.setSingleStep(0.1)
        self.thickness_spin.setFixedSize(82, 25)
        self.watertight_check = QCheckBox("Close/cap mesh when possible")
        self.watertight_check.setObjectName("STLWatertightCheck")
        self.watertight_check.setChecked(bool(watertight))
        self.fill_between_check = QCheckBox("Fill between / thickness volume")
        self.fill_between_check.setObjectName("STLFillBetweenCheck")
        self.fill_between_check.setChecked(bool(fill_between))
        self.fill_between_check.setToolTip("For 3D surfaces: use Lower/Upper row roles when set; otherwise use Thickness to create a closed volume.")
        self.resolution_spin = CompactButtonStepper(20, 180, max(20, min(180, int(resolution))))
        self.resolution_spin.setObjectName("STLCompactStepper")
        self.resolution_spin.setRange(20, 180)
        self.resolution_spin.setFixedSize(70, 25)

        for row, text in enumerate(("Thickness", "Resolution")):
            label = QLabel(text)
            label.setObjectName("STLSettingsLabel")
            label.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight)
            form_layout.addWidget(label, row, 0)
        form_layout.addWidget(self.thickness_spin, 0, 1)
        form_layout.addWidget(self.resolution_spin, 1, 1)
        form_layout.addWidget(self.watertight_check, 2, 0, 1, 2)
        form_layout.addWidget(self.fill_between_check, 3, 0, 1, 2)
        form_layout.setColumnStretch(0, 1)
        form_layout.setColumnStretch(1, 0)
        layout.addWidget(form_panel)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.setObjectName("STLSettingsButtons")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.setStyleSheet(
            """
            QDialog#STLSettingsDialog {
                background: #F4F6F3;
            }
            QFrame#STLSettingsPanel {
                background: #FAFAF7;
                border: 1px solid #B8C2BF;
                border-radius: 7px;
            }
            QLabel#STLSettingsLabel {
                color: #24312E;
                font-size: 9pt;
            }
            QCheckBox#STLWatertightCheck,
            QCheckBox#STLFillBetweenCheck {
                color: #24312E;
                font-size: 9pt;
                spacing: 6px;
                padding-top: 2px;
            }
            QCheckBox#STLWatertightCheck::indicator,
            QCheckBox#STLFillBetweenCheck::indicator {
                width: 14px;
                height: 14px;
                border: 1px solid #829792;
                border-radius: 3px;
                background: #EEF3F1;
            }
            QCheckBox#STLWatertightCheck::indicator:checked,
            QCheckBox#STLFillBetweenCheck::indicator:checked {
                background: #7EA184;
                border-color: #667E6B;
            }
            QDialogButtonBox#STLSettingsButtons QPushButton {
                min-width: 70px;
                min-height: 25px;
                border: 1px solid #9FAEAA;
                border-radius: 5px;
                background: #EEF3F1;
                color: #1F2A2E;
                padding: 0 10px;
            }
            QDialogButtonBox#STLSettingsButtons QPushButton:hover {
                background: #E2EAE7;
                border-color: #6E8491;
            }
            """
        )

    def values(self) -> tuple[float, bool, int, bool]:
        return (
            float(self.thickness_spin.value()),
            bool(self.watertight_check.isChecked()),
            int(self.resolution_spin.value()),
            bool(self.fill_between_check.isChecked()),
        )


class EquationExamplesDialog(QDialog):
    def __init__(self, examples: list[tuple[str, str, str]], parent=None):
        super().__init__(parent)
        self.setWindowTitle("Equation Examples")
        self.setObjectName("EquationExamplesDialog")
        self.resize(620, 520)
        self._examples = examples

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        self.search_edit = QLineEdit()
        self.search_edit.setObjectName("EquationExampleSearch")
        self.search_edit.setPlaceholderText("Search examples")
        self.search_edit.textChanged.connect(self._refresh_examples)
        layout.addWidget(self.search_edit)

        self.example_list = QListWidget()
        self.example_list.setObjectName("EquationExampleList")
        self.example_list.currentItemChanged.connect(lambda _current, _previous: self._sync_preview())
        self.example_list.itemDoubleClicked.connect(lambda _item: self.accept())
        layout.addWidget(self.example_list, 1)

        self.preview = QTextEdit()
        self.preview.setObjectName("EquationExamplePreview")
        self.preview.setReadOnly(True)
        self.preview.setFixedHeight(72)
        layout.addWidget(self.preview)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.use_button = buttons.addButton("Use Example", QDialogButtonBox.ButtonRole.AcceptRole)
        self.use_button.clicked.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._refresh_examples()

    def _refresh_examples(self):
        query = self.search_edit.text().strip().casefold()
        self.example_list.clear()
        for category, label, expression in self._examples:
            haystack = f"{category} {label} {expression}".casefold()
            if query and query not in haystack:
                continue
            item = QListWidgetItem(f"{category} | {label}    {expression}")
            item.setData(Qt.ItemDataRole.UserRole, (label, expression))
            self.example_list.addItem(item)
        if self.example_list.count() > 0:
            self.example_list.setCurrentRow(0)
        self._sync_preview()

    def _sync_preview(self):
        label, expression = self.selected_example()
        self.preview.setPlainText(f"{label}\n{expression}" if expression else "")
        self.use_button.setEnabled(bool(expression))

    def selected_example(self) -> tuple[str, str]:
        item = self.example_list.currentItem()
        if item is None:
            return "", ""
        value = item.data(Qt.ItemDataRole.UserRole)
        if isinstance(value, tuple) and len(value) == 2:
            return str(value[0]), str(value[1])
        return "", ""


class EquationDomainDialog(QDialog):
    def __init__(
        self,
        domain: dict | None,
        precision: int = 0,
        parent=None,
        default_domain: dict | None = None,
        same_axes: set[str] | None = None,
    ):
        super().__init__(parent)
        self.setWindowTitle("Equation Min-Max")
        self.setObjectName("EquationDomainDialog")
        self.setWindowFlag(Qt.WindowType.Tool, True)
        self._precision = max(0, min(12, int(precision)))
        self._default_domain = default_domain or {}
        self._fields: dict[tuple[str, str], QLineEdit] = {}
        self._same_buttons: dict[str, QPushButton] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)
        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(5)
        for axis in ("x", "y", "z"):
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(4)
            for side in ("min", "max"):
                edit = QLineEdit()
                edit.setObjectName("EquationDomainEdit")
                edit.setPlaceholderText(side)
                edit.setFixedWidth(72)
                value = (domain or {}).get(axis, {}).get(side)
                if value is not None:
                    edit.setText(self._format_value(float(value)))
                self._fields[(axis, side)] = edit
                row.addWidget(edit)
            same_button = QPushButton("Same")
            same_button.setObjectName("EquationDomainSameButton")
            same_button.setCheckable(True)
            same_button.setChecked(axis in (same_axes or set()))
            same_button.setFixedSize(52, 24)
            same_button.setToolTip(f"Apply {axis.upper()} min/max to all equations and future equations")
            self._same_buttons[axis] = same_button
            row.addWidget(same_button)
            default_button = QPushButton("Def")
            default_button.setObjectName("EquationDomainDefButton")
            default_button.setFixedSize(42, 24)
            default_button.setToolTip(f"Reset {axis.upper()} min/max to default values")
            default_button.clicked.connect(lambda _checked=False, selected_axis=axis: self._set_axis_defaults(selected_axis))
            row.addWidget(default_button)
            form.addRow(axis.upper(), row)
        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        clear_button = buttons.addButton("Clear", QDialogButtonBox.ButtonRole.ResetRole)
        clear_button.clicked.connect(self._clear_fields)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _format_value(self, value: float) -> str:
        if self._precision <= 0:
            return f"{float(value):.0f}"
        return f"{float(value):.{self._precision}f}".rstrip("0").rstrip(".")

    def _clear_fields(self):
        for edit in self._fields.values():
            edit.clear()

    def _set_axis_defaults(self, axis: str):
        self._set_axis_fields(axis, (self._default_domain or {}).get(axis) or {})

    def _set_axis_fields(self, axis: str, values: dict):
        for side in ("min", "max"):
            edit = self._fields.get((axis, side))
            if edit is None:
                continue
            value = values.get(side) if isinstance(values, dict) else None
            edit.setText("" if value is None else self._format_value(float(value)))

    def same_axes(self) -> set[str]:
        return {axis for axis, button in self._same_buttons.items() if button.isChecked()}

    def selected_domain(self) -> dict:
        domain: dict[str, dict[str, float]] = {}
        for axis in ("x", "y", "z"):
            axis_domain: dict[str, float] = {}
            for side in ("min", "max"):
                text = self._fields[(axis, side)].text().strip().replace(",", ".")
                if not text:
                    continue
                axis_domain[side] = float(text)
            if axis_domain:
                if "min" in axis_domain and "max" in axis_domain and axis_domain["min"] > axis_domain["max"]:
                    axis_domain["min"], axis_domain["max"] = axis_domain["max"], axis_domain["min"]
                domain[axis] = axis_domain
        return domain

    def accept(self):
        try:
            self.selected_domain()
        except ValueError:
            QMessageBox.warning(self, "Min-Max", "Use blank or numeric values.")
            return
        super().accept()
