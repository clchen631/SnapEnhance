"""清晰截图 - 程序入口"""

import sys
import os

# 高 DPI 感知
if sys.platform == "win32":
    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt

import screenshot_tool  # noqa: F401  强制 PyInstaller 收录整个包

from screenshot_tool.config import get_config
from screenshot_tool.main_window import MainWindow
from screenshot_tool.first_run_wizard import FirstRunWizard


def is_already_running() -> bool:
    """单实例检测（命名互斥体）"""
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        mutex = kernel32.CreateMutexW(None, False, "清晰截图_SingleInstance_Mutex")
        if ctypes.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            return True
    except Exception:
        pass
    return False


def activate_existing_window():
    """激活已有窗口"""
    try:
        import ctypes
        hwnd = ctypes.windll.user32.FindWindowW(None, "清晰截图")
        if hwnd:
            ctypes.windll.user32.ShowWindow(hwnd, 9)  # SW_RESTORE
            ctypes.windll.user32.SetForegroundWindow(hwnd)
    except Exception:
        pass


def main():
    if is_already_running():
        activate_existing_window()
        sys.exit(0)

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    cfg = get_config()
    if cfg.is_first_run():
        wizard = FirstRunWizard()
        if not wizard.exec():
            sys.exit(0)

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
