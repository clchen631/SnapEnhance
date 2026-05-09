"""主窗口"""

import os
import time
import base64
from datetime import datetime

from PIL import Image
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QRect
from PyQt6.QtGui import QIcon, QAction, QKeySequence, QImage
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QListWidget, QMessageBox,
    QFileDialog, QSystemTrayIcon, QMenu, QProgressBar,
    QGroupBox, QSplitter, QCheckBox,
)


class ClickableLabel(QLabel):
    """可点击的 QLabel，单击时发射 clicked 信号"""
    clicked = pyqtSignal()

    def mousePressEvent(self, event):
        self.clicked.emit()

from screenshot_tool.config import get_config, deobfuscate, get_config_dir
from screenshot_tool.file_manager import FileManager
from screenshot_tool.pdf_generator import PDFGenerator
from screenshot_tool.region_selector import RegionSelector
from screenshot_tool.hotkey_manager import HotkeyManager
from screenshot_tool.worker import EnhancementWorker
from screenshot_tool.settings_dialog import SettingsDialog
from screenshot_tool.reprocess_dialog import ReprocessDialog
from screenshot_tool.first_run_wizard import FirstRunWizard
from screenshot_tool.utils import get_next_number, list_numbered_images, ensure_dir


class MainWindow(QMainWindow):
    """清晰截图主窗口"""

    def __init__(self):
        super().__init__()
        self._cfg = get_config()
        self.setWindowTitle("清晰截图")
        self.setMinimumSize(700, 500)

        self._fm = FileManager(
            self._cfg.get("folders.source", ""),
            self._cfg.get("folders.enhanced", ""),
        )

        self._selector: RegionSelector = RegionSelector()
        self._selector.closed.connect(self._on_selector_closed)

        self._hotkey = HotkeyManager()
        self._hotkey.triggered.connect(self._take_screenshot)
        self._hotkey.set_hotkey(self._cfg.get("screenshot.hotkey", "F9"))

        self._worker: EnhancementWorker = None
        self._tray: QSystemTrayIcon = None

        self._init_ui()
        self._init_tray()
        self._refresh_lists()

        # 初始化批量清晰开关状态
        self._on_batch_toggle()

        # 定时刷新列表
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh_lists)
        self._timer.start(2000)

    def _init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        # 左侧：控制面板
        left = QWidget()
        left_layout = QVBoxLayout(left)

        # 截图控制
        shot_group = QGroupBox("截图")
        shot_layout = QHBoxLayout()
        self._btn_show_selector = QPushButton("框选区域")
        self._btn_show_selector.clicked.connect(self._show_selector)
        self._btn_hide_selector = QPushButton("关闭框选")
        self._btn_hide_selector.clicked.connect(self._hide_selector)
        self._btn_hide_selector.setEnabled(False)
        shot_layout.addWidget(self._btn_show_selector)
        shot_layout.addWidget(self._btn_hide_selector)
        shot_group.setLayout(shot_layout)
        left_layout.addWidget(shot_group)

        # 批量处理
        batch_group = QGroupBox()
        batch_header = QHBoxLayout()
        batch_header.addWidget(QLabel("批量清晰"))
        self._chk_batch = QCheckBox("启用")
        self._chk_batch.setChecked(self._cfg.get("behavior.batch_enhance_enabled", True))
        self._chk_batch.stateChanged.connect(self._on_batch_toggle)
        batch_header.addWidget(self._chk_batch)
        batch_header.addStretch()

        batch_layout = QVBoxLayout()
        batch_layout.addLayout(batch_header)

        status_layout = QHBoxLayout()
        self._label_status = QLabel("就绪")
        status_layout.addWidget(self._label_status)
        batch_layout.addLayout(status_layout)

        self._progress = QProgressBar()
        self._progress.setRange(0, 100)
        self._progress.setValue(0)
        batch_layout.addWidget(self._progress)

        btn_row = QHBoxLayout()
        self._btn_start = QPushButton("开始批量清晰")
        self._btn_start.clicked.connect(self._start_batch)
        self._btn_pause = QPushButton("暂停")
        self._btn_pause.clicked.connect(self._toggle_pause)
        self._btn_pause.setEnabled(False)
        self._btn_reprocess = QPushButton("重新处理")
        self._btn_reprocess.clicked.connect(self._open_reprocess)
        btn_row.addWidget(self._btn_start)
        btn_row.addWidget(self._btn_pause)
        btn_row.addWidget(self._btn_reprocess)
        batch_layout.addLayout(btn_row)
        batch_group.setLayout(batch_layout)
        left_layout.addWidget(batch_group)

        # PDF
        pdf_group = QGroupBox("PDF")
        pdf_layout = QHBoxLayout()
        self._btn_pdf = QPushButton("生成 PDF")
        self._btn_pdf.clicked.connect(self._generate_pdf)
        pdf_layout.addWidget(self._btn_pdf)
        pdf_group.setLayout(pdf_layout)
        left_layout.addWidget(pdf_group)

        # 设置
        self._btn_settings = QPushButton("设置")
        self._btn_settings.clicked.connect(self._open_settings)
        left_layout.addWidget(self._btn_settings)

        left_layout.addStretch()
        splitter.addWidget(left)

        # 右侧：文件列表
        right = QWidget()
        right_layout = QVBoxLayout(right)

        lbl_a = ClickableLabel("A 文件夹（原图）：")
        lbl_a.clicked.connect(self._open_folder_a)
        right_layout.addWidget(lbl_a)
        self._list_a = QListWidget()
        self._list_a.doubleClicked.connect(self._open_folder_a)
        right_layout.addWidget(self._list_a)

        lbl_b = ClickableLabel("B 文件夹（增强图）：")
        lbl_b.clicked.connect(self._open_folder_b)
        right_layout.addWidget(lbl_b)
        self._list_b = QListWidget()
        self._list_b.doubleClicked.connect(self._open_folder_b)
        right_layout.addWidget(self._list_b)

        lbl_c = ClickableLabel("C 文件夹（PDF）：")
        lbl_c.clicked.connect(self._open_folder_c)
        right_layout.addWidget(lbl_c)
        self._list_c = QListWidget()
        self._list_c.doubleClicked.connect(self._open_folder_c)
        right_layout.addWidget(self._list_c)

        splitter.addWidget(right)
        splitter.setSizes([300, 400])

        main_layout.addWidget(splitter)

    def _init_tray(self):
        self._tray = QSystemTrayIcon(self)
        # 使用默认图标
        self._tray.setVisible(True)
        menu = QMenu(self)
        act_show = QAction("显示主窗口", self)
        act_show.triggered.connect(self.showNormal)
        act_shot = QAction("立即截图", self)
        act_shot.triggered.connect(self._take_screenshot)
        act_quit = QAction("退出", self)
        act_quit.triggered.connect(self._quit_app)
        menu.addAction(act_show)
        menu.addAction(act_shot)
        menu.addSeparator()
        menu.addAction(act_quit)
        self._tray.setContextMenu(menu)
        self._tray.activated.connect(self._on_tray_activated)

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.showNormal()
            self.raise_()

    def _show_selector(self):
        self._selector.restore_position()
        self._selector.set_color(self._cfg.get("screenshot.border_color", "#FF0000"))
        self._selector.set_pen_width(self._cfg.get("screenshot.border_width", 3))
        self._selector.show()
        self._btn_show_selector.setEnabled(False)
        self._btn_hide_selector.setEnabled(True)

    def _hide_selector(self):
        self._selector.hide()
        self._selector.save_position()
        self._btn_show_selector.setEnabled(True)
        self._btn_hide_selector.setEnabled(False)

    def _on_selector_closed(self):
        self._btn_show_selector.setEnabled(True)
        self._btn_hide_selector.setEnabled(False)

    def _on_batch_toggle(self):
        """批量清晰开关状态变化"""
        enabled = self._chk_batch.isChecked()
        self._cfg.set("behavior.batch_enhance_enabled", enabled)
        self._label_status.setVisible(enabled)
        self._progress.setVisible(enabled)
        self._btn_start.setVisible(enabled)
        self._btn_pause.setVisible(enabled)
        self._btn_reprocess.setVisible(enabled)
        if not enabled:
            self._label_status.setText("批量清晰已关闭，生成PDF将直接使用A文件夹原图")

    def _open_folder_a(self):
        folder = self._cfg.get("folders.source", "")
        if folder:
            try:
                os.startfile(folder)
            except Exception as e:
                QMessageBox.warning(self, "打开失败", f"无法打开 A 文件夹：{e}")

    def _open_folder_b(self):
        folder = self._cfg.get("folders.enhanced", "")
        if folder:
            try:
                os.startfile(folder)
            except Exception as e:
                QMessageBox.warning(self, "打开失败", f"无法打开 B 文件夹：{e}")

    def _open_folder_c(self):
        folder = self._cfg.get("folders.pdf_output", "")
        if folder:
            try:
                os.startfile(folder)
            except Exception as e:
                QMessageBox.warning(self, "打开失败", f"无法打开 C 文件夹：{e}")

    def _take_screenshot(self):
        """按 F9 截图：不管框选器是否显示，直接用保存的区域截图"""
        rect = QRect(self._selector.get_rect())  # 复制 QRect，避免引用被后续修改
        if rect.width() < 50 or rect.height() < 50:
            QMessageBox.warning(self, "选区过小", "选区小于 50×50 像素，请重新框选")
            return

        folder = self._cfg.get("folders.source", "")
        if not folder:
            QMessageBox.warning(self, "未配置", "未设置 A 文件夹路径")
            return
        ensure_dir(folder)

        was_visible = self._selector.isVisible()
        # 如果框选器显示，先隐藏它再截图
        if was_visible:
            self._selector.temporary_hide()
            QTimer.singleShot(50, lambda: self._do_screenshot(rect, folder, restore=True))
        else:
            QTimer.singleShot(0, lambda: self._do_screenshot(rect, folder, restore=False))

    def _do_screenshot(self, rect, folder, restore=False):
        try:
            screen = QApplication.primaryScreen()
            # 使用 Qt 原生截图，确保坐标系统与红框完全一致
            pixmap = screen.grabWindow(0, rect.x(), rect.y(), rect.width(), rect.height())
            # 转为 RGB888 格式以便直接提取字节
            qimage = pixmap.toImage().convertToFormat(QImage.Format.Format_RGB888)

            width = qimage.width()
            height = qimage.height()
            bytes_per_line = qimage.bytesPerLine()      # 每行实际字节数（含stride填充）
            pixel_bytes_per_line = width * 3             # 每行有效像素字节数

            bits = qimage.bits()
            raw_data = bits.asstring(qimage.sizeInBytes())

            # QImage 每行有 4 字节对齐的 stride 填充，不能直接用 frombytes（会导致图像斜着/扭曲）
            # 逐行提取有效像素数据，去掉行末填充字节
            clean_data = b"".join(
                raw_data[y * bytes_per_line : y * bytes_per_line + pixel_bytes_per_line]
                for y in range(height)
            )
            img = Image.frombytes("RGB", (width, height), clean_data)

            # 保存原始物理分辨率，不缩放、不重采样，实现无损像素级精确捕获
            num = get_next_number(folder)
            fmt = self._cfg.get("screenshot.format", "png")
            if fmt == "jpg":
                fname = f"{num}.jpg"
                path = os.path.join(folder, fname)
                quality = self._cfg.get("screenshot.jpg_quality", 95)
                img.save(path, "JPEG", quality=quality)
            else:
                fname = f"{num}.png"
                path = os.path.join(folder, fname)
                img.save(path, "PNG")
            self._tray.showMessage("清晰截图", f"已保存至 A：{fname}", QSystemTrayIcon.MessageIcon.Information, 1500)
            self._refresh_lists()
        except Exception as e:
            QMessageBox.warning(self, "截图失败", str(e))
        finally:
            if restore:
                self._selector.restore_if_hidden()

    def _start_batch(self):
        images = self._fm.list_source_images()
        if not images:
            QMessageBox.information(self, "无任务", "A 文件夹中没有待处理的图片")
            return
        names = [n for _, n in images]
        self._progress.setMaximum(len(names))
        self._progress.setValue(0)
        self._btn_start.setEnabled(False)
        self._btn_pause.setEnabled(True)

        self._worker = EnhancementWorker(self._fm)
        self._worker.set_tasks(names)
        self._worker.progress.connect(self._on_worker_progress)
        self._worker.finished_batch.connect(self._on_worker_finished)
        self._worker.error.connect(self._on_worker_error)
        self._worker.paused_state.connect(self._on_paused_state)
        self._worker.start()

    def _toggle_pause(self):
        if self._worker is None:
            return
        if self._worker.is_paused():
            self._worker.resume()
            self._btn_pause.setText("暂停")
        else:
            self._worker.pause()
            self._btn_pause.setText("继续")

    def _on_paused_state(self, paused: bool):
        self._btn_pause.setText("继续" if paused else "暂停")

    def _on_worker_progress(self, done: int, failed: int, current: str):
        total = self._progress.maximum()
        self._progress.setValue(done + failed)
        self._label_status.setText(f"处理中：{current}（{done + failed}/{total}，成功 {done}，失败 {failed}）")
        self._refresh_lists()

    def _on_worker_finished(self, success: int, failed: int, failed_files: list = None):
        self._label_status.setText(f"处理完成，成功 {success} 张，失败 {failed} 张")
        self._btn_start.setEnabled(True)
        self._btn_pause.setEnabled(False)
        self._btn_pause.setText("暂停")
        self._worker = None
        self._refresh_lists()

        # 如果有失败的图片，询问是否一键重新处理
        if failed > 0 and failed_files:
            reply = QMessageBox.question(
                self, "处理完成",
                f"批量处理完成\n成功：{success} 张\n失败：{failed} 张\n\n是否重新处理失败的图片？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply == QMessageBox.StandardButton.Yes:
                self._retry_failed(failed_files)
                return

        QMessageBox.information(self, "完成", f"批量处理完成\n成功：{success} 张\n失败：{failed} 张")

    def _on_worker_error(self, msg: str):
        QMessageBox.warning(self, "处理异常", msg)

    def _open_reprocess(self):
        dlg = ReprocessDialog(self._fm, self)
        dlg.accepted_reprocess.connect(self._on_reprocess_accepted)
        dlg.exec()

    def _on_reprocess_accepted(self, names: list):
        self._worker = EnhancementWorker(self._fm)
        self._worker.set_tasks(names)
        self._worker.progress.connect(self._on_worker_progress)
        self._worker.finished_batch.connect(self._on_worker_finished)
        self._worker.error.connect(self._on_worker_error)
        self._worker.paused_state.connect(self._on_paused_state)
        self._worker.start()

    def _retry_failed(self, filenames: list):
        """一键重新处理失败的图片"""
        if not filenames:
            return
        self._progress.setMaximum(len(filenames))
        self._progress.setValue(0)
        self._btn_start.setEnabled(False)
        self._btn_pause.setEnabled(True)

        self._worker = EnhancementWorker(self._fm)
        self._worker.set_tasks(filenames)
        self._worker.progress.connect(self._on_worker_progress)
        self._worker.finished_batch.connect(self._on_worker_finished)
        self._worker.error.connect(self._on_worker_error)
        self._worker.paused_state.connect(self._on_paused_state)
        self._worker.start()

    def _generate_pdf(self):
        folder_c = self._cfg.get("folders.pdf_output", "")
        if not folder_c:
            QMessageBox.warning(self, "未配置", "请先设置 C 文件夹路径")
            return

        # 根据批量清晰开关决定从 A 还是 B 读取图片
        if self._chk_batch.isChecked():
            folder_src = self._cfg.get("folders.enhanced", "")
            src_name = "B 文件夹（增强图）"
        else:
            folder_src = self._cfg.get("folders.source", "")
            src_name = "A 文件夹（原图）"

        if not folder_src:
            QMessageBox.warning(self, "未配置", f"请先设置 {src_name} 路径")
            return

        path, _ = QFileDialog.getSaveFileName(self, "保存 PDF", os.path.join(folder_c, "output.pdf"), "PDF 文件 (*.pdf)")
        if not path:
            return

        self._label_status.setText(f"正在从 {src_name} 生成 PDF...")
        gen = PDFGenerator()
        ok, msg, skipped = gen.generate(
            folder_src, path,
            page_mode=self._cfg.get("pdf.page_mode", "adaptive"),
            a4_orientation=self._cfg.get("pdf.a4_orientation", "landscape"),
            stretch_or_fit=self._cfg.get("pdf.stretch_or_fit", "fit"),
        )
        self._label_status.setText(msg)
        if ok:
            if skipped:
                QMessageBox.information(self, "完成", f"{msg}\n跳过文件：{', '.join(skipped)}")
            else:
                QMessageBox.information(self, "完成", msg)
            if QMessageBox.question(self, "打开", "是否打开 PDF？") == QMessageBox.StandardButton.Yes:
                os.startfile(path)
        else:
            QMessageBox.warning(self, "失败", msg)

    def _open_settings(self):
        dlg = SettingsDialog(self)
        dlg.hotkey_changed.connect(self._hotkey.set_hotkey)
        dlg.folders_changed.connect(self._update_folders)
        dlg.exec()

    def _update_folders(self):
        self._fm.set_folders(
            self._cfg.get("folders.source", ""),
            self._cfg.get("folders.enhanced", ""),
        )
        self._refresh_lists()

    def _refresh_lists(self):
        self._list_a.clear()
        for _, name in self._fm.list_source_images():
            self._list_a.addItem(name)
        self._list_b.clear()
        for _, name in self._fm.list_enhanced_images():
            self._list_b.addItem(name)
        self._list_c.clear()
        folder_c = self._cfg.get("folders.pdf_output", "")
        if folder_c and os.path.isdir(folder_c):
            try:
                files = sorted(
                    [f for f in os.listdir(folder_c) if not f.startswith(".")],
                    key=str.lower
                )
                for f in files:
                    self._list_c.addItem(f)
            except Exception:
                pass

    def closeEvent(self, event):
        close_action = self._cfg.get("behavior.close_action", "ask")
        if close_action == "exit":
            self._quit_app()
            event.accept()
            return
        if close_action == "tray":
            self.hide()
            self._tray.showMessage("清晰截图", "程序已最小化到托盘", QSystemTrayIcon.MessageIcon.Information, 1500)
            event.ignore()
            return
        # ask
        msg = QMessageBox(self)
        msg.setWindowTitle("关闭确认")
        msg.setText("您希望如何操作？")
        btn_exit = msg.addButton("退出程序", QMessageBox.ButtonRole.AcceptRole)
        btn_tray = msg.addButton("最小化到托盘", QMessageBox.ButtonRole.RejectRole)
        btn_cancel = msg.addButton("取消", QMessageBox.ButtonRole.NoRole)
        msg.exec()
        clicked = msg.clickedButton()
        if clicked == btn_exit:
            self._cfg.set("behavior.close_action", "exit")
            self._quit_app()
            event.accept()
        elif clicked == btn_tray:
            self._cfg.set("behavior.close_action", "tray")
            self.hide()
            event.ignore()
        else:
            event.ignore()

    def _quit_app(self):
        # 先隐藏托盘图标，避免托盘持有引用导致退出延迟
        if self._tray:
            self._tray.hide()
            self._tray.setVisible(False)
        self._selector.save_position()
        self._selector.close()
        # 异步停止热键监听，避免 pynput 阻塞 UI 线程
        self._hotkey.stop()
        if self._worker and self._worker.isRunning():
            self._worker.cancel()
            self._worker.wait(2000)
        QApplication.instance().quit()
