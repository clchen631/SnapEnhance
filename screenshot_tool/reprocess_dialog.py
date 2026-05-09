"""重处理选择对话框"""

import os
from typing import List, Optional

from PyQt6.QtCore import Qt, QSize, pyqtSignal
from PyQt6.QtGui import QIcon, QPixmap, QKeyEvent
from PyQt6.QtWidgets import (
    QDialog, QListWidget, QListWidgetItem, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QMessageBox, QDialogButtonBox, QApplication,
)

from screenshot_tool.config import get_config
from screenshot_tool.file_manager import FileManager
from screenshot_tool.utils import list_numbered_images, is_file_locked


class ReprocessDialog(QDialog):
    """从 A 文件夹选择图片进行重处理"""

    accepted_reprocess = pyqtSignal(list)  # 文件名列表

    def __init__(self, file_manager: FileManager, parent=None):
        super().__init__(parent)
        self.fm = file_manager
        self.setWindowTitle("重新处理")
        self.setMinimumSize(500, 400)
        self._selected: List[str] = []
        self._temp_task_type: Optional[int] = None
        self._all_overwrite = False
        self._init_ui()
        self._load_images()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("从 A 文件夹选择要重新处理的图片（Ctrl+点击多选，Shift+连选，Ctrl+A 全选）："))

        self._list = QListWidget()
        self._list.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self._list.setIconSize(QSize(64, 64))
        layout.addWidget(self._list)

        btn_layout = QHBoxLayout()
        self._btn_select_all = QPushButton("全选 (Ctrl+A)")
        self._btn_select_all.clicked.connect(self._select_all)
        self._btn_delete = QPushButton("删除 (Del)")
        self._btn_delete.clicked.connect(self._delete_selected)
        self._btn_reprocess = QPushButton("重新处理选中图片")
        self._btn_reprocess.clicked.connect(self._on_reprocess)
        btn_layout.addWidget(self._btn_select_all)
        btn_layout.addWidget(self._btn_delete)
        btn_layout.addStretch()
        btn_layout.addWidget(self._btn_reprocess)
        layout.addLayout(btn_layout)

    def _load_images(self):
        self._list.clear()
        for num, name in self.fm.list_source_images():
            item = QListWidgetItem(name)
            path = self.fm.get_source_path(name)
            pixmap = QPixmap(path)
            if not pixmap.isNull():
                icon = pixmap.scaled(64, 64, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                item.setIcon(QIcon(icon))
            self._list.addItem(item)

    def _select_all(self):
        self._list.selectAll()

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() == Qt.Key.Key_Escape:
            self._list.clearSelection()
        elif event.key() == Qt.Key.Key_A and event.modifiers() == Qt.KeyboardModifier.ControlModifier:
            self._select_all()
        elif event.key() == Qt.Key.Key_Delete:
            self._delete_selected()
        else:
            super().keyPressEvent(event)

    def _delete_selected(self):
        items = self._list.selectedItems()
        if not items:
            return
        permanent = bool(QApplication.keyboardModifiers() & Qt.KeyboardModifier.ShiftModifier)
        action = "永久删除" if permanent else "移入回收站"
        if QMessageBox.question(self, "确认", f"确定要将选中的 {len(items)} 项{action}吗？") != QMessageBox.StandardButton.Yes:
            return
        for item in items:
            name = item.text()
            self.fm.delete_source(name, permanent=permanent)
        self._load_images()

    def _on_reprocess(self):
        items = self._list.selectedItems()
        if not items:
            QMessageBox.information(self, "提示", "请先选择至少一张图片")
            return
        names = [item.text() for item in items]

        cfg = get_config()
        # 覆盖确认
        confirm = cfg.get("reprocess.confirm_overwrite", True)
        to_process = []
        for name in names:
            base = os.path.splitext(name)[0]
            ext = ".png" if cfg.get("screenshot.format", "png") == "png" else ".jpg"
            out_name = base + ext
            out_path = self.fm.get_enhanced_path(out_name)
            if os.path.exists(out_path):
                if is_file_locked(out_path):
                    QMessageBox.information(self, "跳过", f"{out_name} 被占用，已跳过")
                    continue
                if confirm and not self._all_overwrite:
                    r = QMessageBox.question(
                        self, "覆盖确认",
                        f"B 文件夹已存在 {out_name}，是否覆盖？",
                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.YesToAll,
                    )
                    if r == QMessageBox.StandardButton.No:
                        continue
                    if r == QMessageBox.StandardButton.YesToAll:
                        self._all_overwrite = True
            to_process.append(name)

        if to_process:
            self.accepted_reprocess.emit(to_process)
        self.accept()
