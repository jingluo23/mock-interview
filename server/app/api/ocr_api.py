"""图片识别端点：简历/JD 截图直接走 deepseek-v4-flash-vision-exp 多模态能力。"""
import base64
import logging

from fastapi import APIRouter, Depends, File, Form, UploadFile

from ..models import User
from ..services.llm import LLMNotConfiguredError, recognize_image
from .auth_api import current_user
from . import err, ok

logger = logging.getLogger("app.api.ocr")

router = APIRouter(prefix="/api/ocr", tags=["ocr"])

ALLOWED_MIME = {"image/png", "image/jpeg", "image/webp", "image/gif"}
MIME_BY_EXT = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
}
MAX_IMAGE_BYTES = 10 * 1024 * 1024  # base64 后约 13MB，远低于 48MiB 请求上限


@router.post("")
async def ocr_image(
    file: UploadFile = File(...),
    purpose: str = Form("resume"),
    user: User = Depends(current_user),
):
    if purpose not in ("resume", "jd"):
        purpose = "resume"
    image = await file.read()
    if not image:
        return err("图片内容为空", code=40001)
    if len(image) > MAX_IMAGE_BYTES:
        return err("图片过大（上限 10MB）", code=40002)

    mime = (file.content_type or "").split(";")[0].strip().lower()
    if mime not in ALLOWED_MIME:
        ext = "." + (file.filename or "").rsplit(".", 1)[-1].lower()
        mime = MIME_BY_EXT.get(ext, "")
    if mime not in ALLOWED_MIME:
        return err("仅支持 PNG / JPEG / WebP / GIF 图片", code=40003)

    try:
        text = await recognize_image(base64.b64encode(image).decode("ascii"), mime, purpose)
    except LLMNotConfiguredError as exc:
        return err(str(exc), code=50002, status_code=503)
    except Exception as exc:  # noqa: BLE001
        logger.warning("image recognize failed: %s", exc)
        return err(f"图片识别失败：{str(exc)[:150]}", code=50001, status_code=500)

    if not text:
        return err("未能识别出有效文本，请改用 PDF 或直接粘贴", code=40004)
    return ok({"text": text, "purpose": purpose})
