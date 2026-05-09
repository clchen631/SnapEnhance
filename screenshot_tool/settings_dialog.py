"""设置对话框"""

import os
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QDialog, QTabWidget, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QComboBox, QSpinBox,
    QFileDialog, QMessageBox, QSlider, QCheckBox, QTextEdit,
    QGroupBox, QGridLayout, QColorDialog,
)

from screenshot_tool.config import get_config, obfuscate, deobfuscate
from screenshot_tool.quark_api import QuarkEnhancer
from screenshot_tool.utils import is_valid_hotkey
from screenshot_tool.hotkey_manager import HotkeyManager


class SettingsDialog(QDialog):
    """程序设置对话框"""

    hotkey_changed = pyqtSignal(str)
    folders_changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cfg = get_config()
        self.setWindowTitle("设置")
        self.setMinimumSize(600, 500)
        self._tabs = QTabWidget(self)
        self._init_ui()
        self._load_values()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.addWidget(self._tabs)

        # 路径设置
        self._tab_paths = QWidget()
        self._tabs.addTab(self._tab_paths, "路径")
        self._setup_paths_tab()

        # 截图设置
        self._tab_screenshot = QWidget()
        self._tabs.addTab(self._tab_screenshot, "截图")
        self._setup_screenshot_tab()

        # API 设置
        self._tab_api = QWidget()
        self._tabs.addTab(self._tab_api, "API")
        self._setup_api_tab()

        # 重处理设置
        self._tab_reprocess = QWidget()
        self._tabs.addTab(self._tab_reprocess, "重处理")
        self._setup_reprocess_tab()

        # 程序行为
        self._tab_behavior = QWidget()
        self._tabs.addTab(self._tab_behavior, "程序行为")
        self._setup_behavior_tab()

        # 系统设置
        self._tab_system = QWidget()
        self._tabs.addTab(self._tab_system, "系统")
        self._setup_system_tab()

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        self._btn_ok = QPushButton("确定")
        self._btn_cancel = QPushButton("取消")
        self._btn_ok.clicked.connect(self._on_ok)
        self._btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(self._btn_ok)
        btn_layout.addWidget(self._btn_cancel)
        layout.addLayout(btn_layout)

    def _setup_paths_tab(self):
        layout = QVBoxLayout(self._tab_paths)
        grid = QGridLayout()

        # 工作根目录
        grid.addWidget(QLabel("工作根目录:"), 0, 0)
        self._edit_root = QLineEdit()
        grid.addWidget(self._edit_root, 0, 1)
        btn_root = QPushButton("浏览...")
        btn_root.clicked.connect(self._browse_root)
        grid.addWidget(btn_root, 0, 2)

        layout.addLayout(grid)

        hint = QLabel("修改根目录将自动更新 A/B/C 三个子文件夹路径")
        hint.setStyleSheet("color: gray; font-size: 12px;")
        layout.addWidget(hint)

        # 子文件夹路径预览
        preview_grid = QGridLayout()
        self._preview_a = QLabel("A_原图: （未设置）")
        self._preview_b = QLabel("B_增强图: （未设置）")
        self._preview_c = QLabel("C_PDF输出: （未设置）")
        for i, lbl in enumerate([self._preview_a, self._preview_b, self._preview_c]):
            lbl.setStyleSheet("color: #555;")
            preview_grid.addWidget(lbl, i, 0, 1, 3)
        layout.addLayout(preview_grid)
        layout.addStretch()

        # 根目录变化时实时更新预览
        self._edit_root.textChanged.connect(self._update_path_preview)

    def _setup_screenshot_tab(self):
        layout = QVBoxLayout(self._tab_screenshot)
        grid = QGridLayout()

        grid.addWidget(QLabel("保存格式:"), 0, 0)
        self._combo_format = QComboBox()
        self._combo_format.addItems(["PNG", "JPG"])
        grid.addWidget(self._combo_format, 0, 1)

        grid.addWidget(QLabel("JPG 质量:"), 0, 2)
        self._spin_quality = QSpinBox()
        self._spin_quality.setRange(30, 100)
        self._spin_quality.setValue(95)
        grid.addWidget(self._spin_quality, 0, 3)

        grid.addWidget(QLabel("框选颜色:"), 1, 0)
        self._btn_color = QPushButton()
        self._btn_color.setFixedSize(40, 20)
        self._btn_color.clicked.connect(self._pick_color)
        grid.addWidget(self._btn_color, 1, 1)
        self._edit_color_hex = QLineEdit("#FF0000")
        self._edit_color_hex.setMaxLength(7)
        grid.addWidget(self._edit_color_hex, 1, 2, 1, 2)

        grid.addWidget(QLabel("快捷键:"), 2, 0)
        self._edit_hotkey = QLineEdit("F9")
        self._edit_hotkey.setReadOnly(True)
        grid.addWidget(self._edit_hotkey, 2, 1)
        self._btn_capture_hotkey = QPushButton("捕获新快捷键")
        self._btn_capture_hotkey.clicked.connect(self._capture_hotkey)
        grid.addWidget(self._btn_capture_hotkey, 2, 2, 1, 2)

        layout.addLayout(grid)
        layout.addStretch()

    def _setup_api_tab(self):
        layout = QVBoxLayout(self._tab_api)

        quark_group = QGroupBox("夸克画质增强")
        t_layout = QGridLayout()
        t_layout.addWidget(QLabel("ClientId:"), 0, 0)
        self._edit_secret_id = QLineEdit()
        self._edit_secret_id.setEchoMode(QLineEdit.EchoMode.Password)
        t_layout.addWidget(self._edit_secret_id, 0, 1)

        t_layout.addWidget(QLabel("ClientSecret:"), 1, 0)
        self._edit_secret_key = QLineEdit()
        self._edit_secret_key.setEchoMode(QLineEdit.EchoMode.Password)
        t_layout.addWidget(self._edit_secret_key, 1, 1)

        self._chk_show_key = QCheckBox("显示密钥")
        self._chk_show_key.toggled.connect(self._toggle_key_visibility)
        t_layout.addWidget(self._chk_show_key, 2, 1)

        t_layout.addWidget(QLabel("并发数:"), 3, 0)
        self._slider_concurrent = QSlider(Qt.Orientation.Horizontal)
        self._slider_concurrent.setRange(1, 5)
        self._slider_concurrent.setValue(2)
        self._label_concurrent = QLabel("2")
        self._slider_concurrent.valueChanged.connect(lambda v: self._label_concurrent.setText(str(v)))
        t_layout.addWidget(self._slider_concurrent, 4, 1)
        t_layout.addWidget(self._label_concurrent, 4, 2)

        self._btn_test = QPushButton("测试 API 连接")
        self._btn_test.clicked.connect(self._test_api)
        t_layout.addWidget(self._btn_test, 5, 1)

        quark_group.setLayout(t_layout)
        layout.addWidget(quark_group)

        adv_group = QGroupBox("高级选项")
        a_layout = QVBoxLayout()
        self._chk_prompt = QCheckBox("启用自定义提示词")
        a_layout.addWidget(self._chk_prompt)
        self._edit_prompt = QTextEdit()
        self._edit_prompt.setMaximumHeight(80)
        a_layout.addWidget(self._edit_prompt)
        adv_group.setLayout(a_layout)
        layout.addWidget(adv_group)
        layout.addStretch()

    def _setup_reprocess_tab(self):
        layout = QVBoxLayout(self._tab_reprocess)
        self._chk_confirm_overwrite = QCheckBox("覆盖前确认")
        layout.addWidget(self._chk_confirm_overwrite)
        layout.addStretch()

    def _setup_behavior_tab(self):
        layout = QVBoxLayout(self._tab_behavior)
        grid = QGridLayout()
        grid.addWidget(QLabel("关闭按钮行为:"), 0, 0)
        self._combo_close = QComboBox()
        self._combo_close.addItems(["退出程序", "最小化到托盘", "每次询问"])
        grid.addWidget(self._combo_close, 0, 1)

        grid.addWidget(QLabel("日志级别:"), 1, 0)
        self._combo_log = QComboBox()
        self._combo_log.addItems(["简略", "详细", "调试"])
        grid.addWidget(self._combo_log, 1, 1)
        layout.addLayout(grid)
        layout.addStretch()

    def _setup_system_tab(self):
        layout = QVBoxLayout(self._tab_system)
        self._btn_reset = QPushButton("一键恢复默认")
        self._btn_reset.clicked.connect(self._reset_default)
        layout.addWidget(self._btn_reset)

        self._btn_undo = QPushButton("撤销恢复")
        self._btn_undo.setEnabled(self._cfg.can_undo_reset())
        self._btn_undo.clicked.connect(self._undo_reset)
        layout.addWidget(self._btn_undo)

        layout.addWidget(QLabel(f"版本: 1.0.0"))
        layout.addWidget(QLabel(f"配置文件位置: {self._cfg.get_config_path() if hasattr(self._cfg, 'get_config_path') else '...'}"))
        warning = QLabel("警告：配置文件包含 API 密钥，请勿分享！")
        warning.setStyleSheet("color: red;")
        layout.addWidget(warning)
        layout.addStretch()

    def _load_values(self):
        c = self._cfg
        # 尝试从现有 A 路径推断根目录
        source = c.get("folders.source", "")
        root = ""
        if source:
            import os
            if source.endswith("A_原图") or source.endswith("A_原图"):
                root = os.path.dirname(source)
        self._edit_root.setText(root)
        self._update_path_preview()

        fmt = c.get("screenshot.format", "png")
        self._combo_format.setCurrentText(fmt.upper())
        self._spin_quality.setValue(c.get("screenshot.jpg_quality", 95))
        color = c.get("screenshot.border_color", "#FF0000")
        self._edit_color_hex.setText(color)
        self._btn_color.setStyleSheet(f"background-color: {color}")
        self._edit_hotkey.setText(c.get("screenshot.hotkey", "F9"))

        self._edit_secret_id.setText(deobfuscate(c.get("api.quark.client_id", "")))
        self._edit_secret_key.setText(deobfuscate(c.get("api.quark.client_secret", "")))
        self._slider_concurrent.setValue(c.get("api.concurrent", 2))
        self._label_concurrent.setText(str(c.get("api.concurrent", 2)))
        self._chk_prompt.setChecked(c.get("api.custom_prompt_enabled", False))
        self._edit_prompt.setPlainText(c.get("api.custom_prompt", ""))

        self._chk_confirm_overwrite.setChecked(c.get("reprocess.confirm_overwrite", True))

        close_act = c.get("behavior.close_action", "ask")
        self._combo_close.setCurrentText({"exit": "退出程序", "tray": "最小化到托盘", "ask": "每次询问"}.get(close_act, "每次询问"))
        log = c.get("behavior.log_level", "brief")
        self._combo_log.setCurrentText({"brief": "简略", "verbose": "详细", "debug": "调试"}.get(log, "简略"))

    def _browse_folder(self, edit: QLineEdit):
        path = QFileDialog.getExistingDirectory(self, "选择文件夹", edit.text())
        if path:
            edit.setText(path)

    def _browse_root(self):
        path = QFileDialog.getExistingDirectory(self, "选择工作根目录", self._edit_root.text())
        if path:
            self._edit_root.setText(path)
            self._update_path_preview()

    def _update_path_preview(self):
        root = self._edit_root.text().strip()
        if root:
            from screenshot_tool.utils import ensure_dir
            a = os.path.join(root, "A_原图")
            b = os.path.join(root, "B_增强图")
            c = os.path.join(root, "C_PDF输出")
            self._preview_a.setText(f"A_原图: {a}")
            self._preview_b.setText(f"B_增强图: {b}")
            self._preview_c.setText(f"C_PDF输出: {c}")
        else:
            self._preview_a.setText("A_原图: （保持现有路径不变）")
            self._preview_b.setText("B_增强图: （保持现有路径不变）")
            self._preview_c.setText("C_PDF输出: （保持现有路径不变）")

    def _pick_color(self):
        color = QColorDialog.getColor(QColor(self._edit_color_hex.text()), self)
        if color.isValid():
            hex_str = color.name().upper()
            self._edit_color_hex.setText(hex_str)
            self._btn_color.setStyleSheet(f"background-color: {hex_str}")

    def _toggle_key_visibility(self, show: bool):
        mode = QLineEdit.EchoMode.Normal if show else QLineEdit.EchoMode.Password
        self._edit_secret_id.setEchoMode(mode)
        self._edit_secret_key.setEchoMode(mode)

    def _capture_hotkey(self):
        self._edit_hotkey.setText("请按快捷键...")
        self._edit_hotkey.setFocus()
        self._edit_hotkey.keyPressEvent = self._on_hotkey_capture

    def _on_hotkey_capture(self, event):
        key = event.key()
        mods = []
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            mods.append("Ctrl")
        if event.modifiers() & Qt.KeyboardModifier.AltModifier:
            mods.append("Alt")
        if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            mods.append("Shift")

        key_map = {
            Qt.Key.Key_F1: "F1", Qt.Key.Key_F2: "F2", Qt.Key.Key_F3: "F3",
            Qt.Key.Key_F4: "F4", Qt.Key.Key_F5: "F5", Qt.Key.Key_F6: "F6",
            Qt.Key.Key_F7: "F7", Qt.Key.Key_F8: "F8", Qt.Key.Key_F9: "F9",
            Qt.Key.Key_F10: "F10", Qt.Key.Key_F11: "F11", Qt.Key.Key_F12: "F12",
        }
        if key in key_map:
            name = key_map[key]
        elif Qt.Key.Key_A <= key <= Qt.Key.Key_Z:
            name = chr(key - Qt.Key.Key_A + ord("A"))
        elif Qt.Key.Key_0 <= key <= Qt.Key.Key_9:
            name = chr(key - Qt.Key.Key_0 + ord("0"))
        else:
            self._edit_hotkey.setText("不支持该键")
            return
        hotkey_str = "+".join(mods + [name])
        if not is_valid_hotkey(hotkey_str):
            self._edit_hotkey.setText("无效组合")
            return
        self._edit_hotkey.setText(hotkey_str)
        # 恢复默认事件处理
        del self._edit_hotkey.keyPressEvent

    def _test_api(self):
        sid = self._edit_secret_id.text().strip()
        skey = self._edit_secret_key.text().strip()
        if not sid or not skey:
            QMessageBox.warning(self, "测试失败", "请先填写 SecretId 和 SecretKey")
            return
        enhancer = QuarkEnhancer(sid, skey)
        ok, msg = enhancer.test_connection()
        if ok:
            QMessageBox.information(self, "测试成功", msg)
        else:
            QMessageBox.warning(self, "测试失败", msg)

    def _reset_default(self):
        if QMessageBox.question(self, "确认", "确定要恢复所有默认设置吗？当前配置将被备份。") == QMessageBox.StandardButton.Yes:
            self._cfg.reset_to_default()
            self._load_values()
            self._btn_undo.setEnabled(True)
            QMessageBox.information(self, "已恢复", "设置已恢复为默认值。")

    def _undo_reset(self):
        if self._cfg.undo_reset():
            self._load_values()
            self._btn_undo.setEnabled(False)
            QMessageBox.information(self, "已撤销", "已恢复上次配置。")

    def _on_ok(self):
        c = self._cfg
        root = self._edit_root.text().strip()
        if root:
            from screenshot_tool.utils import ensure_dir
            a = os.path.join(root, "A_原图")
            b = os.path.join(root, "B_增强图")
            c_path = os.path.join(root, "C_PDF输出")
            for p in (a, b, c_path):
                ensure_dir(p)
            c.set("folders.source", a)
            c.set("folders.enhanced", b)
            c.set("folders.pdf_output", c_path)
        # 如果根目录为空，保持现有路径不变

        c.set("screenshot.format", self._combo_format.currentText().lower())
        c.set("screenshot.jpg_quality", self._spin_quality.value())
        c.set("screenshot.border_color", self._edit_color_hex.text().strip())
        hotkey = self._edit_hotkey.text().strip()
        if is_valid_hotkey(hotkey):
            old = c.get("screenshot.hotkey", "F9")
            c.set("screenshot.hotkey", hotkey)
            if old != hotkey:
                self.hotkey_changed.emit(hotkey)

        c.set("api.quark.client_id", obfuscate(self._edit_secret_id.text().strip()))
        c.set("api.quark.client_secret", obfuscate(self._edit_secret_key.text().strip()))
        c.set("api.concurrent", self._slider_concurrent.value())
        c.set("api.custom_prompt_enabled", self._chk_prompt.isChecked())
        c.set("api.custom_prompt", self._edit_prompt.toPlainText().strip())

        c.set("reprocess.confirm_overwrite", self._chk_confirm_overwrite.isChecked())

        close_map = {"退出程序": "exit", "最小化到托盘": "tray", "每次询问": "ask"}
        c.set("behavior.close_action", close_map[self._combo_close.currentText()])
        log_map = {"简略": "brief", "详细": "verbose", "调试": "debug"}
        c.set("behavior.log_level", log_map[self._combo_log.currentText()])

        self.folders_changed.emit()
        self.accept()
