"""通用工具函数"""

import os
import re
import shutil
from pathlib import Path
from typing import List, Tuple, Optional
from PIL import Image


def get_next_number(folder: str) -> int:
    """从文件夹中获取下一个数字序号"""
    if not folder or not os.path.isdir(folder):
        return 1
    max_num = 0
    pattern = re.compile(r"^(\d+)\.(jpg|jpeg|png)$", re.IGNORECASE)
    for name in os.listdir(folder):
        m = pattern.match(name)
        if m:
            max_num = max(max_num, int(m.group(1)))
    return max_num + 1


def list_numbered_images(folder: str) -> List[Tuple[int, str]]:
    """列出文件夹中所有纯数字命名的图片，返回 [(数字, 完整文件名), ...] 按数字升序"""
    if not folder or not os.path.isdir(folder):
        return []
    result = []
    pattern = re.compile(r"^(\d+)\.(jpg|jpeg|png)$", re.IGNORECASE)
    for name in os.listdir(folder):
        m = pattern.match(name)
        if m:
            result.append((int(m.group(1)), name))
    result.sort(key=lambda x: x[0])
    return result


def is_file_locked(path: str) -> bool:
    """检查文件是否被占用"""
    if not os.path.exists(path):
        return False
    try:
        with open(path, "rb"):
            pass
        return False
    except (IOError, PermissionError):
        return True


def delete_to_recycle_bin(path: str) -> bool:
    """将文件移入回收站"""
    try:
        import winshell
        winshell.delete_file(path)
        return True
    except ImportError:
        # 没有 winshell 时直接删除
        try:
            os.remove(path)
            return True
        except Exception:
            return False
    except Exception:
        return False


def ensure_dir(path: str) -> bool:
    """确保目录存在且可写"""
    try:
        Path(path).mkdir(parents=True, exist_ok=True)
        test_file = Path(path) / ".write_test"
        test_file.write_text("test", encoding="utf-8")
        test_file.unlink()
        return True
    except Exception:
        return False


def is_valid_hotkey(key_str: str) -> bool:
    """简单校验热键字符串"""
    if not key_str:
        return False
    valid_keys = {
        "F1","F2","F3","F4","F5","F6","F7","F8","F9","F10","F11","F12",
        "A","B","C","D","E","F","G","H","I","J","K","L","M",
        "N","O","P","Q","R","S","T","U","V","W","X","Y","Z",
        "0","1","2","3","4","5","6","7","8","9",
    }
    parts = key_str.replace(" ", "").upper().split("+")
    if not parts:
        return False
    main = parts[-1]
    if main not in valid_keys:
        return False
    return True


def get_test_image_base64() -> str:
    """返回一个内置的100x100测试图Base64（PNG格式）"""
    import io
    import base64
    from PIL import Image
    img = Image.new("RGB", (100, 100), color=(255, 0, 0))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")
