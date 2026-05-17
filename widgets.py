from __future__ import annotations

from PyQt6.QtGui import QWheelEvent
from PyQt6.QtWidgets import QDoubleSpinBox, QSpinBox


def _selector_each(selector: str, suffix: str = "") -> str:
    return ", ".join(f"{part.strip()}{suffix}" for part in selector.split(",") if part.strip())


def plotter_stepper_style_sheet(selector: str = "QSpinBox, QDoubleSpinBox") -> str:
    hover_selector = _selector_each(selector, ":hover")
    focus_selector = _selector_each(selector, ":focus")
    line_edit_selector = _selector_each(selector, " QLineEdit")
    return f"""
        {selector} {{
            background: #F3F7FC;
            border: 1px solid #A8B6C8;
            border-radius: 5px;
            color: #111827;
            font-size: 11px;
            padding: 0;
            margin: 0;
            selection-background-color: #BFDBFE;
            min-height: 23px;
            max-height: 23px;
        }}
        {hover_selector} {{
            background: #EAF4FF;
            border-color: #7EA6D9;
        }}
        {focus_selector} {{
            background: #F8FAFC;
            border-color: #2563EB;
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


class NoWheelSpinBox(QSpinBox):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setFixedHeight(25)
        self.setStyleSheet(plotter_stepper_style_sheet())
        self.setKeyboardTracking(False)
        self.setAccelerated(True)
        self.lineEdit().setTextMargins(1, 0, 0, 1)

    def wheelEvent(self, event: QWheelEvent):
        event.ignore()


class NoWheelDoubleSpinBox(QDoubleSpinBox):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setFixedHeight(25)
        self.setStyleSheet(plotter_stepper_style_sheet())
        self.setKeyboardTracking(False)
        self.setAccelerated(True)
        self.lineEdit().setTextMargins(1, 0, 0, 1)

    def validate(self, text, pos):
        return super().validate(text.replace(",", "."), pos)

    def valueFromText(self, text):
        return super().valueFromText(text.replace(",", "."))

    def wheelEvent(self, event: QWheelEvent):
        event.ignore()
