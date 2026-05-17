from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtGui import QDoubleValidator, QIcon, QIntValidator, QWheelEvent
from PyQt6.QtWidgets import QDoubleSpinBox, QHBoxLayout, QLabel, QLineEdit, QSizePolicy, QSpinBox, QVBoxLayout, QWidget


def _selector_each(selector: str, suffix: str = "") -> str:
    return ", ".join(f"{part.strip()}{suffix}" for part in selector.split(",") if part.strip())


def plotter_stepper_style_sheet(selector: str = "QSpinBox, QDoubleSpinBox") -> str:
    hover_selector = _selector_each(selector, ":hover")
    focus_selector = _selector_each(selector, ":focus")
    line_edit_selector = _selector_each(selector, " QLineEdit")
    return f"""
        {selector} {{
            background: #EEF3F1;
            border: 1px solid #9FAEAA;
            border-radius: 5px;
            color: #1F2A2E;
            font-size: 11px;
            padding: 0;
            margin: 0;
            selection-background-color: #C9D8D2;
            min-height: 23px;
            max-height: 23px;
        }}
        {hover_selector} {{
            background: #E2EAE7;
            border-color: #829792;
        }}
        {focus_selector} {{
            background: #FAFAF7;
            border-color: #6E8491;
        }}
        {line_edit_selector} {{
            padding: 0;
            margin: 0;
            border: none;
            background: transparent;
        }}
    """


def _plotter_stepper_style_sheet() -> str:
    return plotter_stepper_style_sheet()


def _apply_dataprep_stepper_behavior(spinbox: QSpinBox | QDoubleSpinBox):
    spinbox.setFixedHeight(25)
    spinbox.setStyleSheet(plotter_stepper_style_sheet())
    spinbox.setKeyboardTracking(False)
    spinbox.setAccelerated(True)
    spinbox.lineEdit().setTextMargins(1, 0, 0, 1)


class _CompactStepperArrow(QLabel):
    clicked = pyqtSignal()

    def __init__(self, icon: QIcon, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self._icon = icon
        self._enabled = True
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedSize(13, 10)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet("background: transparent; border: none; padding: 0; margin: 0;")
        self._refresh_pixmap()

    def _refresh_pixmap(self):
        mode = QIcon.Mode.Normal if self._enabled else QIcon.Mode.Disabled
        self.setPixmap(self._icon.pixmap(QSize(9, 9), mode))

    def setEnabled(self, enabled: bool):
        self._enabled = bool(enabled)
        self.setCursor(
            Qt.CursorShape.PointingHandCursor
            if self._enabled else Qt.CursorShape.ArrowCursor
        )
        self._refresh_pixmap()
        super().setEnabled(self._enabled)

    def mousePressEvent(self, event):
        if self._enabled and event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
            event.accept()
            return
        super().mousePressEvent(event)


class CompactButtonStepper(QWidget):
    valueChanged = pyqtSignal(int)

    def __init__(self, minimum: int = 0, maximum: int = 99, value: int = 0, parent=None):
        super().__init__(parent)
        asset_dir = Path(__file__).resolve().parent / "assets"
        up_icon = QIcon(str(asset_dir / "spin-up-blue.svg"))
        down_icon = QIcon(str(asset_dir / "spin-down-blue.svg"))

        self.setObjectName("CompactStepper")
        self.setProperty("compactStepper", True)
        self._minimum = minimum
        self._maximum = maximum
        self._value = value
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setFixedWidth(45)
        self.setFixedHeight(25)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setStyleSheet(
            """
            QWidget[compactStepper="true"] {
                background: #EEF3F1;
                border: 1px solid #829792;
                border-radius: 5px;
                outline: none;
            }
            QWidget[compactStepper="true"]:hover {
                background: #E2EAE7;
                border-color: #6E8491;
            }
            QLineEdit#CompactStepperField {
                background: transparent;
                border: none;
                color: #1F2A2E;
                font-size: 11px;
                padding: 0 0 1px 1px;
                margin: 0;
                selection-background-color: #C9D8D2;
            }
            """
        )
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.field = QLineEdit(self)
        self.field.setObjectName("CompactStepperField")
        self.field.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.field.setFixedHeight(25)
        self.field.setTextMargins(1, 0, 0, 1)
        self.field.setValidator(QIntValidator(self._minimum, self._maximum, self))
        self.field.editingFinished.connect(self._commit_field)

        button_col = QWidget(self)
        button_col.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        button_col.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        button_col.setStyleSheet("background: transparent; border: none;")
        button_col.setFixedWidth(14)
        button_layout = QVBoxLayout(button_col)
        button_layout.setContentsMargins(0, 2, 1, 2)
        button_layout.setSpacing(0)

        self.btn_up = _CompactStepperArrow(up_icon, button_col)
        self.btn_up.clicked.connect(lambda: self._step_by(1))

        self.btn_down = _CompactStepperArrow(down_icon, button_col)
        self.btn_down.clicked.connect(lambda: self._step_by(-1))

        button_layout.addWidget(self.btn_up)
        button_layout.addWidget(self.btn_down)

        layout.addWidget(self.field, 1)
        layout.addWidget(button_col)

        self.setRange(minimum, maximum)
        self.setValue(value)

    def setRange(self, minimum: int, maximum: int):
        self._minimum = minimum
        self._maximum = maximum
        self.field.setValidator(QIntValidator(self._minimum, self._maximum, self))
        self.setValue(self._value)

    def value(self) -> int:
        return self._value

    def setValue(self, value: int):
        new_value = max(self._minimum, min(self._maximum, int(value)))
        changed = new_value != self._value
        self._value = new_value
        self.field.setText(str(self._value))
        self.btn_up.setEnabled(self._value < self._maximum)
        self.btn_down.setEnabled(self._value > self._minimum)
        if changed:
            self.valueChanged.emit(self._value)

    def _commit_field(self):
        text = self.field.text().strip()
        if not text:
            self.setValue(self._value)
            return
        try:
            self.setValue(int(text))
        except ValueError:
            self.setValue(self._value)

    def _step_by(self, delta: int):
        self.setValue(self._value + int(delta))

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Up, Qt.Key.Key_Right):
            self._step_by(1)
            event.accept()
            return
        if event.key() in (Qt.Key.Key_Down, Qt.Key.Key_Left):
            self._step_by(-1)
            event.accept()
            return
        super().keyPressEvent(event)

    def wheelEvent(self, event: QWheelEvent):
        event.ignore()


class CompactDoubleButtonStepper(CompactButtonStepper):
    valueChanged = pyqtSignal(float)

    def __init__(self, minimum: float = 0.0, maximum: float = 99.0, value: float = 0.0, parent=None):
        self._decimals = 12
        self._single_step = 1.0
        super().__init__(0, 99, 0, parent)
        self.setRange(float(minimum), float(maximum))
        self.setValue(float(value))

    def setRange(self, minimum: float, maximum: float):
        self._minimum = float(minimum)
        self._maximum = float(maximum)
        validator = QDoubleValidator(self._minimum, self._maximum, self._decimals, self)
        validator.setNotation(QDoubleValidator.Notation.StandardNotation)
        self.field.setValidator(validator)
        self.setValue(float(self._value))

    def setDecimals(self, decimals: int):
        self._decimals = max(0, min(12, int(decimals)))
        self.setRange(self._minimum, self._maximum)

    def setSingleStep(self, step: float):
        self._single_step = max(1.0e-12, abs(float(step)))

    def value(self) -> float:
        return float(self._value)

    def setValue(self, value: float):
        new_value = max(self._minimum, min(self._maximum, float(value)))
        changed = float(new_value) != float(self._value)
        self._value = new_value
        self.field.setText(self._format_value(self._value))
        self.btn_up.setEnabled(self._value < self._maximum)
        self.btn_down.setEnabled(self._value > self._minimum)
        if changed:
            self.valueChanged.emit(float(self._value))

    def _format_value(self, value: float) -> str:
        if self._decimals <= 0:
            return f"{float(value):.0f}"
        return f"{float(value):.{self._decimals}f}".rstrip("0").rstrip(".")

    def _commit_field(self):
        text = self.field.text().strip().replace(",", ".")
        if not text:
            self.setValue(self._value)
            return
        try:
            self.setValue(float(text))
        except ValueError:
            self.setValue(self._value)

    def _step_by(self, delta: int):
        self.setValue(float(self._value) + int(delta) * self._single_step)


class NoWheelSpinBox(QSpinBox):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _apply_dataprep_stepper_behavior(self)

    def wheelEvent(self, event: QWheelEvent):
        event.ignore()


class NoWheelDoubleSpinBox(QDoubleSpinBox):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _apply_dataprep_stepper_behavior(self)

    def validate(self, text, pos):
        return super().validate(text.replace(",", "."), pos)

    def valueFromText(self, text):
        return super().valueFromText(text.replace(",", "."))

    def wheelEvent(self, event: QWheelEvent):
        event.ignore()
