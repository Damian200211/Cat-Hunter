"""Cross-platform text persistence for desktop filesystem and browser localStorage."""

from __future__ import annotations

from pathlib import Path
import sys


def is_web_runtime() -> bool:
    """Return True when running inside Pygbag / Emscripten WebAssembly."""
    return sys.platform == "emscripten"


def _get_local_storage():
    if not is_web_runtime():
        return None
    try:
        import platform

        return getattr(platform.window, "localStorage", None)
    except Exception:
        return None


def read_text(storage_key: str, file_path: Path, force_file: bool = False) -> str | None:
    """Read UTF-8 text from browser localStorage (on web) or `file_path` (on desktop)."""
    if not force_file and is_web_runtime():
        ls = _get_local_storage()
        if ls is None:
            return None
        try:
            val = ls.getItem(storage_key)
            return str(val) if val is not None else None
        except Exception:
            return None

    if not file_path.exists():
        return None
    try:
        return file_path.read_text(encoding="utf-8")
    except OSError:
        return None


def write_text(storage_key: str, file_path: Path, text: str, force_file: bool = False) -> None:
    """Persist UTF-8 text to browser localStorage (on web) or `file_path` (on desktop)."""
    if not force_file and is_web_runtime():
        ls = _get_local_storage()
        if ls is not None:
            try:
                ls.setItem(storage_key, text)
            except Exception:
                pass
        return

    try:
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(text, encoding="utf-8")
    except OSError:
        pass


def delete_entry(storage_key: str, file_path: Path, force_file: bool = False) -> bool:
    """Delete persisted data from browser localStorage or `file_path`."""
    if not force_file and is_web_runtime():
        ls = _get_local_storage()
        if ls is None:
            return False
        try:
            existed = ls.getItem(storage_key) is not None
            ls.removeItem(storage_key)
            return existed
        except Exception:
            return False

    try:
        if file_path.exists():
            file_path.unlink()
            return True
    except OSError:
        pass
    return False
