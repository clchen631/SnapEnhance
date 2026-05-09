"""夸克画质增强 API 封装"""

import base64
import hashlib
import json
import time
import uuid
from typing import Optional

import requests


class QuarkAPIError(Exception):
    """夸克 API 错误"""

    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message
        super().__init__(f"[{code}] {message}")


class QuarkEnhancer:
    """夸克画质增强客户端"""

    URL = "https://scan-business.quark.cn/vision"
    DEFAULT_SIGN_METHOD = "SHA3-256"

    def __init__(self, client_id: str, client_secret: str, sign_method: Optional[str] = None):
        self.client_id = client_id
        self.client_secret = client_secret
        self.sign_method = sign_method or self.DEFAULT_SIGN_METHOD
        self._session = requests.Session()

    def enhance(self, image_path: str) -> bytes:
        """
        增强单张图片，返回图片二进制数据。
        失败时抛出 QuarkAPIError。
        """
        with open(image_path, "rb") as f:
            image_b64 = base64.b64encode(f.read()).decode("utf-8")

        payload = self._build_payload(image_b64)
        resp = self._session.post(
            self.URL,
            headers={"Content-Type": "application/json"},
            data=json.dumps(payload),
            timeout=60,
        )
        resp.raise_for_status()
        return self._parse_response(resp.json())

    def test_connection(self, image_b64: Optional[str] = None) -> tuple[bool, str]:
        """
        测试连接，返回 (成功, 消息)。
        """
        payload = self._build_payload(image_b64 or self._default_test_image())
        try:
            start = time.time()
            resp = self._session.post(
                self.URL,
                headers={"Content-Type": "application/json"},
                data=json.dumps(payload),
                timeout=30,
            )
            resp.raise_for_status()
            elapsed = int((time.time() - start) * 1000)
            data = resp.json()
            code = data.get("code", "")
            if code != "00000":
                return False, f"API 错误: [{code}] {data.get('message') or '未知错误'}"
            resp_data = data.get("data", {})
            if "ImageInfo" not in resp_data or not resp_data["ImageInfo"]:
                return False, "响应中缺少 ImageInfo 字段"
            return True, f"连接正常，耗时 {elapsed}ms"
        except requests.RequestException as e:
            return False, f"网络错误: {e}"
        except Exception as e:
            return False, f"测试失败: {e}"

    def _build_payload(self, image_b64: str) -> dict:
        sign_nonce = uuid.uuid4().hex
        timestamp = str(int(time.time() * 1000))
        signature = self._sign(sign_nonce, timestamp)

        return {
            "serviceOption": "scan",
            "inputConfigs": '{"function_option":"nature_high_definition"}',
            "outputConfigs": '{"need_return_image":"True"}',
            "dataType": "image",
            "dataBase64": image_b64,
            "clientId": self.client_id,
            "signMethod": self.sign_method,
            "signNonce": sign_nonce,
            "timestamp": timestamp,
            "signature": signature,
            "reqId": uuid.uuid4().hex,
        }

    def _sign(self, sign_nonce: str, timestamp: str) -> str:
        raw = (
            f"{self.client_id}_vision_{self.sign_method}_{sign_nonce}_{timestamp}_"
            f"{self.client_secret}"
        )
        method = self.sign_method.lower()
        if method == "sha3-256":
            return hashlib.sha3_256(raw.encode("utf-8")).hexdigest()
        elif method == "sha256":
            return hashlib.sha256(raw.encode("utf-8")).hexdigest()
        elif method == "md5":
            return hashlib.md5(raw.encode("utf-8")).hexdigest()
        else:
            raise ValueError(f"不支持的签名算法: {self.sign_method}")

    def _parse_response(self, data: dict) -> bytes:
        code = data.get("code", "")
        if code != "00000":
            raise QuarkAPIError(code, data.get("message") or "未知错误")
        resp_data = data.get("data", {})
        image_info = resp_data.get("ImageInfo", [])
        if not image_info:
            raise QuarkAPIError("EmptyImage", "API 返回的 ImageInfo 为空")
        image_b64 = image_info[0].get("ImageBase64", "")
        if not image_b64:
            raise QuarkAPIError("EmptyImage", "API 返回的图片数据为空")
        return base64.b64decode(image_b64)

    @staticmethod
    def _default_test_image() -> str:
        """默认 100x100 测试图（红色方块）"""
        import io
        from PIL import Image
        img = Image.new("RGB", (100, 100), color=(255, 0, 0))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return base64.b64encode(buf.getvalue()).decode("ascii")
