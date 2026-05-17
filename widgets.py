from __future__ import annotations

from PyQt6.QtGui import QWheelEvent
from PyQt6.QtWidgets import QDoubleSpinBox, QSpinBox


def _selector_each(selector: str, suffix: str = "") -> str:
    return ", ".join(f"{part.strip()}{suffix}" for part in selector.split(",") if part.strip())


def plotter_stepper_style_sheet(selector: str = "QSpinBox, QDoubleSpinBox") -> str:
    hover_selector = _selector_each(selector, ":hover")
    focus_selector = _selector_each(selector, ":focus")
    up_button_selector = _selector_each(selector, "::up-button")
    down_button_selector = _selector_each(selector, "::down-button")
    up_arrow_selector = _selector_each(selector, "::up-arrow")
    down_arrow_selector = _selector_each(selector, "::down-arrow")
    line_edit_selector = _selector_each(selector, " QLineEdit")
    return f"""
        {selector} {{
            background: #E5E7EB;
            border: 1px solid #9CA3AF;
            border-radius: 5px;
            color: #111827;
            font-size: 10pt;
            padding: 0;
            margin: 0;
            selection-background-color: #BFDBFE;
            min-height: 23px;
            max-height: 23px;
        }}
        {hover_selector} {{
            background: #ECEFF1;
            border-color: #6B7280;
        }}
        {focus_selector} {{
            background: #F8FAFC;
            border-color: #2563EB;
        }}
        {up_button_selector} {{
            subcontrol-origin: border;
            subcontrol-position: top right;
            width: 14px;
            height: 11px;
            margin: 1px 1px 0 0;
            padding: 0;
            border: none;
            background: transparent;
        }}
        {down_button_selector} {{
            subcontrol-origin: border;
            subcontrol-position: bottom right;
            width: 14px;
            height: 11px;
            margin: 0 1px 1px 0;
            padding: 0;
            border: none;
            background: transparent;
        }}
        {up_arrow_selector} {{
            image: none;
            width: 0;
            height: 0;
            border-left: 4px solid transparent;
            border-right: 4px solid transparent;
            border-bottom: 5px solid #2563EB;
        }}
        {down_arrow_selector} {{
            image: none;
            width: 0;
            height: 0;
            border-left: 4px solid transparent;
            border-right: 4px solid transparent;
            border-top: 5px solid #2563EB;
        }}
        {line_edit_selector} {{
            padding: 0;
            margin: 0;
            border: none;
            background: #FFFFFF;
        }}
    """


def _plotter_stepper_style_sheet() -> str:
    return plotter_stepper_style_sheet()


class NoWheelSpinBox(QSpinBox):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setStyleSheet(plotter_stepper_style_sheet())
        self.setKeyboardTracking(False)

    def wheelEvent(self, event: QWheelEvent):
        event.ignore()


class NoWheelDoubleSpinBox(QDoubleSpinBox):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setStyleSheet(plotter_stepper_style_sheet())
        self.setKeyboardTracking(False)

    def validate(self, text, pos):
        return super().validate(text.replace(",", "."), pos)

    def valueFromText(self, text):
        return super().valueFromText(text.replace(",", "."))

    def wheelEvent(self, event: QWheelEvent):
        event.ignore()
