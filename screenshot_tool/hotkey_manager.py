"""全局热键管理"""

import threading
from typing import Callable, Optional

from pynput import keyboard
from PyQt6.QtCore import QObject, pyqtSignal


class HotkeyManager(QObject):
    """基于 pynput 的全局热键管理"""

    triggered = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._hotkey_str = "<f9>"
        self._listener: Optional[keyboard.Listener] = None
        self._handler: Optional[Callable] = None
        self._lock = threading.Lock()

    def set_hotkey(self, hotkey_str: str) -> bool:
        """设置新的热键，返回是否成功"""
        try:
            self.stop()
            self._hotkey_str = self._normalize_hotkey(hotkey_str)
            self.start()
            return True
        except Exception:
            return False

    @staticmethod
    def _normalize_hotkey(hotkey_str: str) -> str:
        """将用户输入的热键格式化为 pynput 能识别的格式
        
        例如: F9 -> <f9>, Ctrl+F9 -> <ctrl>+<f9>
        """
        s = hotkey_str.lower().replace(" ", "").replace("_", "-")
        parts = s.split("+")
        
        # 需要加尖括号的特殊键
        bracket_keys = {
            "f1", "f2", "f3", "f4", "f5", "f6", "f7", "f8", "f9", "f10", "f11", "f12",
            "esc", "tab", "space", "enter", "return", "backspace", "delete", "insert",
            "home", "end", "pageup", "pagedown", "up", "down", "left", "right",
            "printscreen", "scrolllock", "pause", "break", "capslock", "numlock",
            "ctrl", "alt", "shift", "cmd",
        }
        
        normalized = []
        for part in parts:
            if part in bracket_keys:
                normalized.append(f"<{part}>")
            else:
                normalized.append(part)
        return "+".join(normalized)

    def start(self):
        """启动监听"""
        with self._lock:
            if self._listener is not None:
                return
            try:
                self._listener = keyboard.GlobalHotKeys(
                    {self._hotkey_str: self._on_trigger}
                )
                self._listener.start()
            except Exception:
                self._listener = None

    def stop(self):
        """停止监听"""
        with self._lock:
            if self._listener:
                self._listener.stop()
                self._listener = None

    def _on_trigger(self):
        self.triggered.emit()
