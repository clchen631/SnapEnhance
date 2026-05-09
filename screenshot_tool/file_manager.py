"""文件管理模块"""

import os
import shutil
from pathlib import Path
from typing import List, Tuple, Optional

from screenshot_tool.utils import list_numbered_images, is_file_locked


class FileManager:
    """管理 A/B 文件夹的文件操作"""

    def __init__(self, source_folder: str, enhanced_folder: str):
        self.source_folder = source_folder
        self.enhanced_folder = enhanced_folder

    def set_folders(self, source: str, enhanced: str):
        self.source_folder = source
        self.enhanced_folder = enhanced

    def list_source_images(self) -> List[Tuple[int, str]]:
        """列出 A 文件夹图片"""
        return list_numbered_images(self.source_folder)

    def list_enhanced_images(self) -> List[Tuple[int, str]]:
        """列出 B 文件夹图片"""
        return list_numbered_images(self.enhanced_folder)

    def get_source_path(self, filename: str) -> str:
        return os.path.join(self.source_folder, filename)

    def get_enhanced_path(self, filename: str) -> str:
        return os.path.join(self.enhanced_folder, filename)

    def check_enhanced_exists(self, filename: str) -> bool:
        return os.path.exists(self.get_enhanced_path(filename))

    def is_enhanced_locked(self, filename: str) -> bool:
        return is_file_locked(self.get_enhanced_path(filename))

    def save_enhanced(self, filename: str, data: bytes) -> bool:
        """保存增强后的图片到 B"""
        try:
            path = self.get_enhanced_path(filename)
            with open(path, "wb") as f:
                f.write(data)
            return True
        except Exception:
            return False

    def delete_source(self, filename: str, permanent: bool = False) -> bool:
        """删除 A 文件夹中的图片"""
        try:
            path = self.get_source_path(filename)
            if permanent:
                os.remove(path)
            else:
                # 尝试移到回收站
                try:
                    import winshell
                    winshell.delete_file(path)
                except ImportError:
                    os.remove(path)
            return True
        except Exception:
            return False
