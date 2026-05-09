"""PDF 生成模块"""

import os
from pathlib import Path
from typing import List, Tuple, Optional

from PIL import Image
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from screenshot_tool.utils import list_numbered_images, is_file_locked


def mm_to_pt(mm: float) -> float:
    return mm * 2.83465


class PDFGenerator:
    """PDF 生成器"""

    # adaptive 模式下最大页面尺寸限制（pt），防止某些阅读器打不开超大页面
    MAX_PAGE_SIZE_PT = 7200  # 100 英寸，PDF 规范允许的最大约 200 英寸

    def __init__(self, cancel_flag=None):
        self.cancel_flag = cancel_flag or (lambda: False)

    def generate(
        self,
        image_folder: str,
        output_path: str,
        page_mode: str = "adaptive",
        a4_orientation: str = "landscape",
        stretch_or_fit: str = "fit",
    ) -> Tuple[bool, str, List[str]]:
        """
        生成 PDF。
        返回: (成功, 消息, 被跳过的文件列表)
        """
        images = list_numbered_images(image_folder)
        if not images:
            return False, "文件夹中没有可处理的图片", []

        # 标准化 page_mode
        if page_mode not in ("adaptive", "a4"):
            page_mode = "adaptive"

        skipped: List[str] = []
        c = None
        try:
            c = canvas.Canvas(output_path)
            for num, name in images:
                if self.cancel_flag():
                    return False, "已取消", skipped

                img_path = os.path.join(image_folder, name)
                if is_file_locked(img_path):
                    skipped.append(name)
                    continue

                # 用 PIL 获取图片尺寸，同时验证图片是否可解码
                try:
                    with Image.open(img_path) as img:
                        img_w, img_h = img.size
                        img_format = img.format
                except Exception as e:
                    skipped.append(name)
                    continue

                if img_w <= 0 or img_h <= 0:
                    skipped.append(name)
                    continue

                if page_mode == "adaptive":
                    page_w_pt = min(img_w, self.MAX_PAGE_SIZE_PT)
                    page_h_pt = min(img_h, self.MAX_PAGE_SIZE_PT)
                else:
                    if a4_orientation == "landscape":
                        page_w_pt, page_h_pt = landscape(A4)
                    else:
                        page_w_pt, page_h_pt = A4

                c.setPageSize((page_w_pt, page_h_pt))

                # 使用 ImageReader 确保 reportlab 能正确解码图片
                try:
                    img_reader = ImageReader(img_path)
                except Exception as e:
                    skipped.append(name)
                    continue

                if page_mode == "a4":
                    if stretch_or_fit == "stretch":
                        draw_w, draw_h = page_w_pt, page_h_pt
                        x, y = 0, 0
                    else:
                        scale = min(page_w_pt / img_w, page_h_pt / img_h)
                        draw_w = img_w * scale
                        draw_h = img_h * scale
                        x = (page_w_pt - draw_w) / 2
                        y = (page_h_pt - draw_h) / 2
                    c.drawImage(img_reader, x, y, width=draw_w, height=draw_h)
                else:
                    c.drawImage(img_reader, 0, 0, width=page_w_pt, height=page_h_pt)

                c.showPage()

            c.save()
            page_count = len(images) - len(skipped)
            if page_count == 0:
                return False, "所有图片均无法处理，PDF 未生成有效内容", skipped
            return True, f"PDF 生成成功，共 {page_count} 页", skipped
        except Exception as e:
            # 即使异常也尝试保存已完成的页面
            try:
                if c is not None:
                    c.save()
            except Exception:
                pass
            return False, f"PDF 生成失败: {e}", skipped
