"""语音 API：候选人录音转写（ASR）+ 面试官话语合成（TTS），设计书 8.x 语音对话补充。

无状态代理：音频不落库（转写只回文本，合成直接回 audio/mpeg 二进制）；
Key 未配置时回 503 + 提示，前端降级为纯文字面试，不阻断流程。
"""
import logging

from fastapi import APIRouter, Depends, UploadFile
from fastapi.responses import Response

from ..models import User
from ..schemas import TTSRequest
from ..services import voice
from . import err, ok
from .auth_api import current_user

logger = logging.getLogger("app.api.voice")

router = APIRouter(prefix="/api/voice", tags=["voice"])

MAX_AUDIO_BYTES = 10 * 1024 * 1024  # 10MB ≈ 5 分钟 16kHz WAV，超长录音直接拒绝


@router.post("/transcribe")
async def transcribe(file: UploadFile, user: User = Depends(current_user)):
    """录音 WAV（16kHz 单声道）→ 文本：语音输入草稿，前端填入输入框可编辑后发送。"""
    data = await file.read()
    if not data:
        return err("录音内容为空", code=40001)
    if len(data) > MAX_AUDIO_BYTES:
        return err("录音过长（上限 10MB），请分段表述", code=40002)
    try:
        text = await voice.transcribe_wav(data)
    except voice.VoiceNotConfiguredError as exc:
        return err(str(exc), code=50003, status_code=503)
    except voice.VoiceServiceError as exc:
        logger.warning("transcribe failed: %s", exc)
        return err(f"语音识别失败：{exc}", code=50004, status_code=502)
    if not text:
        return err("未识别到语音内容，请靠近麦克风重试", code=40003)
    return ok({"text": text})


@router.post("/tts")
async def tts(body: TTSRequest, user: User = Depends(current_user)):
    """文本 + 面试官角色 → mp3 音频（成功回二进制流，失败回统一 JSON 错误体）。"""
    try:
        audio = await voice.synthesize_speech(body.text.strip(), body.persona)
    except voice.VoiceNotConfiguredError as exc:
        return err(str(exc), code=50003, status_code=503)
    except voice.VoiceServiceError as exc:
        logger.warning("tts failed: %s", exc)
        return err(f"语音合成失败：{exc}", code=50005, status_code=502)
    return Response(content=audio, media_type="audio/mpeg")
