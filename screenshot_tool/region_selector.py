"""屏幕框选器模块 - 浮动红框，无遮罩，仅在边框/手柄附近可交互"""

import sys
from typing import Optional, Callable

from PyQt6.QtCore import Qt, QPoint, QRect, QTimer, pyqtSignal
from PyQt6.QtGui import QPainter, QPen, QColor, QCursor, QPixmap, QScreen
from PyQt6.QtWidgets import QApplication, QWidget, QRubberBand

from screenshot_tool.config import get_config


class RegionSelector(QWidget):
    """浮动红框框选器 - 无全屏遮罩，鼠标穿透，仅在边框/手柄附近可交互"""

    region_changed = pyqtSignal(QRect)
    closed = pyqtSignal()

    HANDLE_SIZE = 10
    MIN_SIZE = 50

    def __init__(self):
        super().__init__(None)
        self._cfg = get_config()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        # 默认鼠标穿透，不影响下方窗口操作
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setCursor(Qt.CursorShape.ArrowCursor)

        self._rect = QRect(100, 100, 400, 300)
        self._dragging = False
        self._resizing = False
        self._drag_offset = QPoint()
        self._active_handle = -1
        self._color = QColor(self._cfg.get("screenshot.border_color", "#FF0000"))
        self._pen_width = self._cfg.get("screenshot.border_width", 3)
        self._hidden_for_shot = False

        # 定时器：动态检测鼠标位置，切换穿透状态
        self._mouse_timer = QTimer(self)
        self._mouse_timer.timeout.connect(self._update_mouse_transparency)
        self._mouse_timer.start(50)

        self.restore_position()

    def restore_position(self):
        """恢复上次保存的位置"""
        x = self._cfg.get("region.x", -1)
        y = self._cfg.get("region.y", -1)
        w = max(self.MIN_SIZE, self._cfg.get("region.width", 400))
        h = max(self.MIN_SIZE, self._cfg.get("region.height", 300))
        screen = QApplication.primaryScreen().geometry()
        if x < 0 or y < 0 or x + w > screen.width() or y + h > screen.height():
            x = (screen.width() - w) // 2
            y = (screen.height() - h) // 2
        self._rect = QRect(x, y, w, h)
        self.setGeometry(screen)

    def save_position(self):
        """保存当前位置"""
        self._cfg.set("region.x", self._rect.x())
        self._cfg.set("region.y", self._rect.y())
        self._cfg.set("region.width", self._rect.width())
        self._cfg.set("region.height", self._rect.height())

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # 仅绘制边框（无遮罩、无挖空）
        pen = QPen(self._color, self._pen_width)
        painter.setPen(pen)
        painter.drawRect(self._rect)

        # 绘制8个调整手柄
        painter.setBrush(self._color)
        for rect in self._handle_rects():
            painter.drawRect(rect)

        # 关闭按钮（右上角）
        close_rect = self._close_button_rect()
        painter.setBrush(QColor(200, 0, 0))
        painter.drawRect(close_rect)
        painter.setPen(QPen(Qt.GlobalColor.white, 2))
        margin = 4
        painter.drawLine(
            close_rect.topLeft() + QPoint(margin, margin),
            close_rect.bottomRight() - QPoint(margin, margin),
        )
        painter.drawLine(
            close_rect.topRight() + QPoint(-margin, margin),
            close_rect.bottomLeft() + QPoint(margin, -margin),
        )

    def _handle_rects(self):
        r = self._rect
        hs = self.HANDLE_SIZE
        hs2 = hs // 2
        return [
            QRect(r.left() - hs2, r.top() - hs2, hs, hs),  # 左上
            QRect(r.center().x() - hs2, r.top() - hs2, hs, hs),  # 上中
            QRect(r.right() - hs2, r.top() - hs2, hs, hs),  # 右上
            QRect(r.right() - hs2, r.center().y() - hs2, hs, hs),  # 右中
            QRect(r.right() - hs2, r.bottom() - hs2, hs, hs),  # 右下
            QRect(r.center().x() - hs2, r.bottom() - hs2, hs, hs),  # 下中
            QRect(r.left() - hs2, r.bottom() - hs2, hs, hs),  # 左下
            QRect(r.left() - hs2, r.center().y() - hs2, hs, hs),  # 左中
        ]

    def _close_button_rect(self):
        return QRect(self._rect.right() - 20, self._rect.top() - 20, 20, 20)

    def _hit_test(self, pos: QPoint) -> int:
        """返回命中区域：
        -2=关闭按钮, -1=无(穿透), 0-7=手柄, 8=边框线(可拖动), 9=内部(穿透)
        """
        if self._close_button_rect().contains(pos):
            return -2
        for i, rect in enumerate(self._handle_rects()):
            if rect.contains(pos):
                return i
        # 边框线附近（边框宽度 + 4px 范围内）
        margin = self._pen_width + 4
        outer = self._rect.adjusted(-margin, -margin, margin, margin)
        inner = self._rect.adjusted(margin, margin, -margin, -margin)
        if outer.contains(pos) and not inner.contains(pos):
            return 8  # 边框线，可拖动
        if self._rect.contains(pos):
            return 9  # 内部，穿透
        return -1  # 外部，穿透

    def _update_mouse_transparency(self):
        """定时器回调：根据鼠标位置动态切换鼠标穿透状态"""
        if not self.isVisible():
            return
        # 拖动/缩放过程中保持可交互，不切换穿透
        if self._dragging or self._resizing:
            return
        pos = self.mapFromGlobal(QCursor.pos())
        hit = self._hit_test(pos)
        # 可操作区域：关闭按钮、边框线、手柄
        interactive = hit in (-2, 8, 0, 1, 2, 3, 4, 5, 6, 7)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, not interactive)
        if interactive:
            cursors = [
                Qt.CursorShape.SizeFDiagCursor,   # 0 左上
                Qt.CursorShape.SizeVerCursor,     # 1 上中
                Qt.CursorShape.SizeBDiagCursor,   # 2 右上
                Qt.CursorShape.SizeHorCursor,     # 3 右中
                Qt.CursorShape.SizeFDiagCursor,   # 4 右下
                Qt.CursorShape.SizeVerCursor,     # 5 下中
                Qt.CursorShape.SizeBDiagCursor,   # 6 左下
                Qt.CursorShape.SizeHorCursor,     # 7 左中
                Qt.CursorShape.SizeAllCursor,     # 8 边框线(拖动)
                Qt.CursorShape.ArrowCursor,       # 9 内部
            ]
            if 0 <= hit <= 9:
                self.setCursor(cursors[hit])
            else:
                self.setCursor(Qt.CursorShape.ArrowCursor)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        hit = self._hit_test(event.pos())
        if hit == -2:
            self.hide()
            self.save_position()
            self.closed.emit()
            return
        if hit == -1 or hit == 9:
            # 框外或框内：穿透，不处理
            return
        # 进入交互模式，停止穿透
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        if hit == 8:
            self._dragging = True
            self._drag_offset = event.pos() - self._rect.topLeft()
        elif 0 <= hit <= 7:
            self._resizing = True
            self._active_handle = hit
        self.update()

    def mouseMoveEvent(self, event):
        pos = event.pos()
        if self._dragging:
            new_tl = pos - self._drag_offset
            screen = self.geometry()
            new_tl.setX(max(0, min(new_tl.x(), screen.width() - self._rect.width())))
            new_tl.setY(max(0, min(new_tl.y(), screen.height() - self._rect.height())))
            self._rect.moveTopLeft(new_tl)
            self.update()
        elif self._resizing:
            self._do_resize(pos)
            self.update()

    def mouseReleaseEvent(self, event):
        self._dragging = False
        self._resizing = False
        self._active_handle = -1
        self.save_position()
        self.region_changed.emit(self._rect)
        # 恢复定时器控制穿透

    def _do_resize(self, pos: QPoint):
        screen = self.geometry()
        r = self._rect
        hs = self.HANDLE_SIZE // 2
        if self._active_handle in (0, 1, 2):  # 上
            new_top = min(pos.y(), r.bottom() - self.MIN_SIZE)
            new_top = max(0, new_top)
            r.setTop(new_top)
        if self._active_handle in (2, 3, 4):  # 右
            new_right = max(pos.x(), r.left() + self.MIN_SIZE)
            new_right = min(screen.width(), new_right)
            r.setRight(new_right)
        if self._active_handle in (4, 5, 6):  # 下
            new_bottom = max(pos.y(), r.top() + self.MIN_SIZE)
            new_bottom = min(screen.height(), new_bottom)
            r.setBottom(new_bottom)
        if self._active_handle in (6, 7, 0):  # 左
            new_left = min(pos.x(), r.right() - self.MIN_SIZE)
            new_left = max(0, new_left)
            r.setLeft(new_left)
        self._rect = r

    def get_rect(self) -> QRect:
        return self._rect

    def set_color(self, color: str):
        self._color = QColor(color)
        self.update()

    def set_pen_width(self, width: int):
        self._pen_width = width
        self.update()

    def temporary_hide(self):
        """截图前临时隐藏"""
        if self.isVisible():
            self._hidden_for_shot = True
            self.hide()

    def restore_if_hidden(self):
        """截图后恢复"""
        if self._hidden_for_shot:
            self._hidden_for_shot = False
            self.show()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
            self.save_position()
            self.closed.emit()
        else:
            super().keyPressEvent(event)

    def showEvent(self, event):
        screen = QApplication.primaryScreen().geometry()
        self.setGeometry(screen)
        self.activateWindow()  # 获取焦点以接收 ESC 键盘事件
        super().showEvent(event)
