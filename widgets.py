from __future__ import annotations

from PyQt6.QtCore import QPoint
from PyQt6.QtGui import QColor, QPolygon, QWheelEvent
from PyQt6.QtWidgets import QDoubleSpinBox, QProxyStyle, QSpinBox, QStyle


class BlueSpinArrowStyle(QProxyStyle):
    def drawPrimitive(self, element, option, painter, widget=None):
        if element in (
            QStyle.PrimitiveElement.PE_IndicatorSpinUp,
            QStyle.PrimitiveElement.PE_IndicatorSpinDown,
        ):
            rect = option.rect
            center = rect.center()
            if element == QStyle.PrimitiveElement.PE_IndicatorSpinUp:
                points = [
                    QPoint(center.x(), center.y() - 3),
                    QPoint(center.x() - 4, center.y() + 2),
                    QPoint(center.x() + 4, center.y() + 2),
                ]
            else:
                points = [
                    QPoint(center.x() - 4, center.y() - 2),
                    QPoint(center.x() + 4, center.y() - 2),
                    QPoint(center.x(), center.y() + 3),
                ]
            painter.save()
            painter.setPen(QColor("#2563EB"))
            painter.setBrush(QColor("#2563EB"))
            painter.drawPolygon(QPolygon(points))
            painter.restore()
            return
        super().drawPrimitive(element, option, painter, widget)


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


def _apply_dataprep_stepper_behavior(spinbox: QSpinBox | QDoubleSpinBox):
    spinbox.setFixedHeight(25)
    spinbox.setStyleSheet(plotter_stepper_style_sheet())
    spinbox.setKeyboardTracking(False)
    spinbox.setAccelerated(True)
    spinbox._blue_spin_arrow_style = BlueSpinArrowStyle(spinbox.style())
    spinbox.setStyle(spinbox._blue_spin_arrow_style)
    spinbox.lineEdit().setTextMargins(1, 0, 0, 1)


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
