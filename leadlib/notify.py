"""桌面提醒（零依赖）：Windows 用 ctypes MessageBox 弹窗，其他平台退化为终端输出。"""
from __future__ import annotations

import sys


def notify(title: str, message: str) -> bool:
    """弹一个桌面提醒框。返回是否真的弹了窗（非 Windows 返回 False，仅打印）。"""
    if sys.platform != "win32":
        print(f"\n🔔 {title}\n{message}\n")
        return False
    try:
        import ctypes
        # MB_OK = 0x0, MB_ICONINFORMATION = 0x40
        ctypes.windll.user32.MessageBoxW(None, message, title, 0x40)
        return True
    except Exception:  # noqa: BLE001
        return False
