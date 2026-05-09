"""首次运行向导"""

import os
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QFileDialog, QMessageBox, QComboBox,
)

from screenshot_tool.config import get_config, obfuscate
from screenshot_tool.utils import ensure_dir


class FirstRunWizard(QDialog):
    """首次启动强制设置"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("欢迎使用清晰截图")
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowCloseButtonHint)
        self.setMinimumSize(500, 350)
        self._cfg = get_config()
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("首次使用，请完成以下基础设置："))

        grid = QVBoxLayout()

        # 工作根目录
        h_root = QHBoxLayout()
        h_root.addWidget(QLabel("工作根目录:"))
        self._edit_root = QLineEdit()
        h_root.addWidget(self._edit_root)
        btn_root = QPushButton("浏览...")
        btn_root.clicked.connect(self._browse_root)
        h_root.addWidget(btn_root)
        grid.addLayout(h_root)

        hint = QLabel("程序将自动在该目录下创建：A_原图、B_增强图、C_PDF输出 三个子文件夹")
        hint.setStyleSheet("color: gray; font-size: 12px;")
        grid.addWidget(hint)

        # 子文件夹路径预览（只读）
        self._label_a = QLabel("A_原图: （未选择）")
        self._label_b = QLabel("B_增强图: （未选择）")
        self._label_c = QLabel("C_PDF输出: （未选择）")
        for lbl in (self._label_a, self._label_b, self._label_c):
            lbl.setStyleSheet("color: #555;")
            grid.addWidget(lbl)

        grid.addSpacing(10)

        # API
        h4 = QHBoxLayout()
        h4.addWidget(QLabel("夸克 ClientId:"))
        self._edit_id = QLineEdit()
        h4.addWidget(self._edit_id)
        grid.addLayout(h4)

        h5 = QHBoxLayout()
        h5.addWidget(QLabel("夸克 ClientSecret:"))
        self._edit_key = QLineEdit()
        self._edit_key.setEchoMode(QLineEdit.EchoMode.Password)
        h5.addWidget(self._edit_key)
        grid.addLayout(h5)

        # 关闭行为
        h6 = QHBoxLayout()
        h6.addWidget(QLabel("关闭按钮行为:"))
        self._combo_close = QComboBox()
        self._combo_close.addItems(["退出程序", "最小化到托盘"])
        h6.addWidget(self._combo_close)
        grid.addLayout(h6)

        layout.addLayout(grid)
        layout.addStretch()

        self._btn_start = QPushButton("开始使用")
        self._btn_start.clicked.connect(self._on_start)
        layout.addWidget(self._btn_start)

    def _browse_root(self):
        path = QFileDialog.getExistingDirectory(self, "选择工作根目录", self._edit_root.text())
        if path:
            self._edit_root.setText(path)
            self._update_preview(path)

    def _update_preview(self, root: str):
        a = os.path.join(root, "A_原图")
        b = os.path.join(root, "B_增强图")
        c = os.path.join(root, "C_PDF输出")
        self._label_a.setText(f"A_原图: {a}")
        self._label_b.setText(f"B_增强图: {b}")
        self._label_c.setText(f"C_PDF输出: {c}")

    def _on_start(self):
        root = self._edit_root.text().strip()
        if not root:
            QMessageBox.warning(self, "缺少路径", "请选择工作根目录")
            return
        if not ensure_dir(root):
            QMessageBox.warning(self, "路径无效", "工作根目录路径无效或不可写")
            return

        a = os.path.join(root, "A_原图")
        b = os.path.join(root, "B_增强图")
        c = os.path.join(root, "C_PDF输出")

        for path, name in [(a, "A_原图"), (b, "B_增强图"), (c, "C_PDF输出")]:
            if not ensure_dir(path):
                QMessageBox.warning(self, "创建失败", f"无法创建子文件夹 {name}")
                return

        sid = self._edit_id.text().strip()
        skey = self._edit_key.text().strip()

        self._cfg.set("folders.source", a)
        self._cfg.set("folders.enhanced", b)
        self._cfg.set("folders.pdf_output", c)
        self._cfg.set("api.quark.client_id", obfuscate(sid))
        self._cfg.set("api.quark.client_secret", obfuscate(skey))
        close_map = {"退出程序": "exit", "最小化到托盘": "tray"}
        self._cfg.set("behavior.close_action", close_map[self._combo_close.currentText()])
        self.accept()

    def closeEvent(self, event):
        event.ignore()
        if QMessageBox.question(self, "退出", "是否退出程序？") == QMessageBox.StandardButton.Yes:
            import sys
            sys.exit(0)
