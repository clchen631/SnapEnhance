"""后台增强处理工作线程"""

import os
import time
import threading
from typing import List, Callable, Optional

from PyQt6.QtCore import QThread, pyqtSignal

from screenshot_tool.config import get_config, deobfuscate
from screenshot_tool.file_manager import FileManager
from screenshot_tool.quark_api import QuarkEnhancer, QuarkAPIError


class EnhancementWorker(QThread):
    """批量增强后台线程"""

    progress = pyqtSignal(int, int, str)  # 已完成, 失败数, 当前文件名
    finished_batch = pyqtSignal(int, int, list)  # 成功数, 失败数, 失败文件名列表
    error = pyqtSignal(str)
    paused_state = pyqtSignal(bool)

    def __init__(self, file_manager: FileManager):
        super().__init__()
        self.fm = file_manager
        self._pause = False
        self._cancel = False
        self._mutex = threading.Lock()
        self._tasks: List[str] = []
        self._consecutive_failures = 0
        self._paused_by_error = False

    def set_tasks(self, filenames: List[str]):
        self._tasks = filenames[:]

    def pause(self):
        with self._mutex:
            self._pause = True
        self.paused_state.emit(True)

    def resume(self):
        with self._mutex:
            self._pause = False
        self._paused_by_error = False
        self.paused_state.emit(False)

    def cancel(self):
        with self._mutex:
            self._cancel = True

    def is_paused(self) -> bool:
        with self._mutex:
            return self._pause

    def run(self):
        cfg = get_config()
        client_id = deobfuscate(cfg.get("api.quark.client_id", ""))
        client_secret = deobfuscate(cfg.get("api.quark.client_secret", ""))
        concurrent = cfg.get("api.concurrent", 2)

        if not client_id or not client_secret:
            self.error.emit("未配置夸克 API 密钥")
            return

        enhancer = QuarkEnhancer(client_id, client_secret)
        sem = threading.Semaphore(concurrent)
        success_count = 0
        fail_count = 0
        lock = threading.Lock()
        exceptions: List[str] = []
        failed_files: List[str] = []

        def process_one(filename: str):
            nonlocal success_count, fail_count, exceptions, failed_files
            with sem:
                if self._cancel:
                    return
                # 等待暂停解除（当前已获取信号量的任务会完成）
                while True:
                    with self._mutex:
                        if not self._pause:
                            break
                    time.sleep(0.2)

                if self._cancel:
                    return

                self.progress.emit(success_count, fail_count, filename)
                src_path = self.fm.get_source_path(filename)
                base_name = os.path.splitext(filename)[0]
                ext = ".png" if cfg.get("screenshot.format", "png") == "png" else ".jpg"
                out_name = base_name + ext
                out_path = self.fm.get_enhanced_path(out_name)

                # 检查覆盖
                if os.path.exists(out_path):
                    if is_file_locked(out_path):
                        with lock:
                            fail_count += 1
                            self._consecutive_failures += 1
                            failed_files.append(filename)
                        self.progress.emit(success_count, fail_count, filename)
                        return

                last_err = None
                for attempt in range(3):
                    try:
                        data = enhancer.enhance(src_path)
                        with open(out_path, "wb") as f:
                            f.write(data)
                        with lock:
                            success_count += 1
                            self._consecutive_failures = 0
                        self.progress.emit(success_count, fail_count, filename)
                        return
                    except QuarkAPIError as e:
                        last_err = e
                        if e.code in ("A0300",):
                            time.sleep(5)
                        else:
                            time.sleep(2 ** attempt)
                    except Exception as e:
                        last_err = e
                        time.sleep(2 ** attempt)

                with lock:
                    fail_count += 1
                    self._consecutive_failures += 1
                    exceptions.append(f"{filename}: {last_err}")
                    failed_files.append(filename)
                self.progress.emit(success_count, fail_count, filename)

                # 连续失败检测
                if self._consecutive_failures >= 3:
                    with self._mutex:
                        self._pause = True
                        self._paused_by_error = True
                    self.paused_state.emit(True)
                    self.error.emit("批量处理已暂停：连续 3 张处理失败，请检查网络或 API 配置")

        threads = []
        for name in self._tasks:
            t = threading.Thread(target=process_one, args=(name,))
            t.start()
            threads.append(t)

        for t in threads:
            t.join()

        self.finished_batch.emit(success_count, fail_count, failed_files)


def is_file_locked(path: str) -> bool:
    try:
        with open(path, "rb"):
            pass
        return False
    except (IOError, PermissionError):
        return True
