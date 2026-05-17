from __future__ import annotations

from pathlib import Path
import traceback


def log_silent_exception(source: str, exc: BaseException) -> None:
    log_dir = Path(__file__).resolve().parent / "logs"
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        with (log_dir / "massburg_errors.log").open("a", encoding="utf-8") as handle:
            handle.write(f"[{source}] {exc}\n")
            handle.write("".join(traceback.format_exception(type(exc), exc, exc.__traceback__)))
            handle.write("\n")
    except Exception:
        pass
