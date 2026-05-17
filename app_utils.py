from __future__ import annotations

import re

from PyQt6.QtWidgets import QAbstractSpinBox, QLineEdit


SUPERSCRIPT_TO_ASCII_TRANSLATION = str.maketrans({
    "\u2070": "0",
    "\u00b9": "1",
    "\u00b2": "2",
    "\u00b3": "3",
    "\u2074": "4",
    "\u2075": "5",
    "\u2076": "6",
    "\u2077": "7",
    "\u2078": "8",
    "\u2079": "9",
    "\u207a": "+",
    "\u207b": "-",
})
SUPERSCRIPT_TRANSLATION = str.maketrans({
    "0": "\u2070",
    "1": "\u00b9",
    "2": "\u00b2",
    "3": "\u00b3",
    "4": "\u2074",
    "5": "\u2075",
    "6": "\u2076",
    "7": "\u2077",
    "8": "\u2078",
    "9": "\u2079",
    "+": "\u207a",
    "-": "\u207b",
})
SUPERSCRIPT_CHARS = "\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207a\u207b"


def normalize_math_input_text(text: str) -> str:
    return re.sub(
        r"\^([-+]?\d+)",
        lambda match: match.group(1).translate(SUPERSCRIPT_TRANSLATION),
        str(text or ""),
    )


def pythonize_math_expression(text: str) -> str:
    expression = str(text or "")
    expression = re.sub(
        rf"(?<=[A-Za-z0-9_\)\]])[{SUPERSCRIPT_CHARS}]+",
        lambda match: "**" + match.group(0).translate(SUPERSCRIPT_TO_ASCII_TRANSLATION),
        expression,
    )
    expression = re.sub(r"\^([-+]?\d+)", r"**\1", expression)
    return expression


def attach_scientific_text_normalizer(editor: QLineEdit) -> None:
    if not isinstance(editor, QLineEdit) or bool(editor.property("scientificTextNormalizerConnected")):
        return
    parent = editor.parent()
    while parent is not None:
        if isinstance(parent, QAbstractSpinBox):
            return
        parent = parent.parent()
    current = editor.text()
    normalized_current = normalize_math_input_text(current)
    if normalized_current != current:
        signals_blocked = editor.signalsBlocked()
        editor.blockSignals(True)
        editor.setText(normalized_current)
        editor.blockSignals(signals_blocked)

    def normalize_text(text: str) -> None:
        if bool(editor.property("normalizingScientificText")):
            return
        normalized = normalize_math_input_text(text)
        if normalized == text:
            return
        cursor = editor.cursorPosition()
        editor.setProperty("normalizingScientificText", True)
        editor.setText(normalized)
        editor.setCursorPosition(min(cursor, len(normalized)))
        editor.setProperty("normalizingScientificText", False)

    editor.textEdited.connect(normalize_text)
    editor.setProperty("scientificTextNormalizerConnected", True)
