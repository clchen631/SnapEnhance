"""配置管理模块"""

import json
import os
import base64
from pathlib import Path
from typing import Any, Optional
from PyQt6.QtCore import QObject, pyqtSignal

APP_NAME = "清晰截图"
APP_VERSION = "1.0.0"
CONFIG_VERSION = "1.0"

DEFAULT_CONFIG = {
    "config_version": CONFIG_VERSION,
    "folders": {
        "source": "",
        "enhanced": "",
        "pdf_output": "",
    },
    "screenshot": {
        "format": "png",
        "jpg_quality": 95,
        "border_color": "#FF0000",
        "border_width": 3,
        "hotkey": "F9",
    },
    "api": {
        "provider": "quark",
        "quark": {
            "client_id": "",
            "client_secret": "",
            "sign_method": "SHA3-256",
        },
        "concurrent": 2,
        "custom_prompt_enabled": False,
        "custom_prompt": "",
    },
    "reprocess": {
        "confirm_overwrite": True,
    },
    "pdf": {
        "page_mode": "adaptive",
        "a4_orientation": "landscape",
        "stretch_or_fit": "fit",
    },
    "behavior": {
        "close_action": "ask",
        "log_level": "brief",
        "batch_enhance_enabled": True,
    },
    "region": {
        "x": -1,
        "y": -1,
        "width": 400,
        "height": 300,
    },
    "queue": {
        "breakpoint": None,
    },
}


def get_config_dir() -> Path:
    """获取配置目录"""
    config_dir = Path(os.environ.get("APPDATA", Path.home() / "AppData/Roaming")) / APP_NAME
    config_dir.mkdir(parents=True, exist_ok=True)
    return config_dir


def get_config_path() -> Path:
    """获取配置文件路径"""
    return get_config_dir() / "config.json"


def get_log_dir() -> Path:
    """获取日志目录"""
    log_dir = get_config_dir() / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    return log_dir


def obfuscate(s: str) -> str:
    """简单混淆字符串（Base64）"""
    if not s:
        return ""
    return base64.b64encode(s.encode("utf-8")).decode("ascii")


def deobfuscate(s: str) -> str:
    """解混淆字符串"""
    if not s:
        return ""
    try:
        return base64.b64decode(s.encode("ascii")).decode("utf-8")
    except Exception:
        return ""


class Config(QObject):
    """配置管理类"""

    changed = pyqtSignal(str, object)

    def __init__(self):
        super().__init__()
        self._data: dict = {}
        self._backup: Optional[dict] = None
        self.load()

    def load(self) -> bool:
        """加载配置"""
        path = get_config_path()
        if path.exists():
            try:
                with open(path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                file_version = loaded.get("config_version", "0.0")
                if self._is_newer_version(file_version, CONFIG_VERSION):
                    # 配置文件来自更新版本
                    self._data = self._merge(DEFAULT_CONFIG.copy(), loaded)
                    self._data["config_version"] = file_version
                    return True
                else:
                    self._data = self._merge(DEFAULT_CONFIG.copy(), loaded)
                    self._data["config_version"] = CONFIG_VERSION
                    return True
            except Exception:
                pass
        self._data = DEFAULT_CONFIG.copy()
        return False

    def save(self) -> bool:
        """保存配置"""
        path = get_config_path()
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False, indent=2)
            return True
        except Exception:
            return False

    def get(self, key: str, default: Any = None) -> Any:
        """获取配置项，支持点号路径如 'api.quark.client_id'"""
        keys = key.split(".")
        val = self._data
        for k in keys:
            if isinstance(val, dict) and k in val:
                val = val[k]
            else:
                return default
        return val

    def set(self, key: str, value: Any) -> None:
        """设置配置项，支持点号路径"""
        keys = key.split(".")
        d = self._data
        for k in keys[:-1]:
            if k not in d or not isinstance(d[k], dict):
                d[k] = {}
            d = d[k]
        old = d.get(keys[-1])
        d[keys[-1]] = value
        if old != value:
            self.changed.emit(key, value)
        self.save()

    def reset_to_default(self) -> None:
        """恢复默认设置"""
        self._backup = json.loads(json.dumps(self._data))
        self._data = DEFAULT_CONFIG.copy()
        self.save()

    def undo_reset(self) -> bool:
        """撤销恢复默认"""
        if self._backup is not None:
            self._data = self._backup
            self._backup = None
            self.save()
            return True
        return False

    def can_undo_reset(self) -> bool:
        return self._backup is not None

    def is_first_run(self) -> bool:
        """检查是否首次运行"""
        return not all(
            [
                self.get("folders.source"),
                self.get("folders.enhanced"),
                self.get("folders.pdf_output"),
            ]
        )

    def set_breakpoint(self, name: str, index: int) -> None:
        self.set("queue.breakpoint", {"name": name, "index": index})

    def clear_breakpoint(self) -> None:
        self.set("queue.breakpoint", None)

    @staticmethod
    def _merge(default: dict, override: dict) -> dict:
        """递归合并配置"""
        for key, val in override.items():
            if key in default and isinstance(default[key], dict) and isinstance(val, dict):
                default[key] = Config._merge(default[key], val)
            else:
                default[key] = val
        return default

    @staticmethod
    def _is_newer_version(v1: str, v2: str) -> bool:
        """比较版本号，v1 > v2 返回True"""
        try:
            parts1 = [int(x) for x in v1.split(".")]
            parts2 = [int(x) for x in v2.split(".")]
            return parts1 > parts2
        except Exception:
            return False


# 全局配置实例
_config: Optional[Config] = None


def get_config() -> Config:
    global _config
    if _config is None:
        _config = Config()
    return _config
