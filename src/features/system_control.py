"""
System control (cross-platform facade).

Historically this project only supported Windows and imported `pywin32` modules
unconditionally. On non-Windows platforms those imports fail at import-time.

This module selects the correct implementation based on the current platform.
"""

from __future__ import annotations

import sys


__all__ = ["SystemControl"]

if sys.platform == "win32":
    from .system_control_windows import SystemControl as SystemControl
else:
    from .system_control_linux import SystemControl as SystemControl

