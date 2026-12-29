"""阿里云百炼（DashScope）语音服务：Paraformer 录音转写 + CosyVoice 语音合成。

音频格式契约：候选人录音为 16kHz 单声道 16bit PCM WAV（前端 WebAudio 编码，
服务端零转码直传识别）；合成返回 mp3 bytes 由前端 <audio> 播放。

Key 未配置时抛 VoiceNotConfiguredError，调用方降级处理（不阻断文字面试）。
SDK 均为同步阻塞接口，统一 asyncio.to_thread 包裹避免卡事件循环。
"""
import asyncio
import logging
import tempfile
from http import HTTPStatus
from pathlib import Path

from ..config import settings

logger = logging.getLogger("app.voice")


class VoiceNotConfiguredError(RuntimeError):
    """DASHSCOPE_API_KEY 未配置时抛出；调用方须降级处理，不阻断服务。"""


class VoiceServiceError(RuntimeError):
    """上游语音接口调用失败（识别/合成异常）。"""


def _ensure_key():
    """校验并注入 API Key，返回 dashscope 模块。"""
    if not settings.voice_ready:
        raise VoiceNotConfiguredError(
            "DASHSCOPE_API_KEY 未配置：请在 server/.env 填入阿里云百炼 API Key 后重启"
            "（https://bailian.console.aliyun.com 申请）"
        )
    import dashscope

    dashscope.api_key = settings.dashscope_api_key.strip()
    return dashscope


def voice_for(persona: str) -> str:
    """面试官角色 → CosyVoice 音色（hr / tech / director）。"""
    return {
        "hr": settings.voice_hr,
        "tech": settings.voice_tech,
        "director": settings.voice_director,
    }.get(persona, settings.voice_hr)


async def transcribe_wav(wav_bytes: bytes) -> str:
    """录音 WAV → 文本（paraformer 非流式本地文件识别，中英自动识别）。"""

    def _run() -> str:
        _ensure_key()
        from dashscope.audio.asr import Recognition

        # Windows 下临时文件须先关闭再交给 SDK 读取（文件锁）
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            f.write(wav_bytes)
            path = f.name
        try:
            rec = Recognition(
                model=settings.voice_asr_model,
                format="wav",
                sample_rate=16000,
                language_hints=["zh", "en"],
                callback=None,
            )
            result = rec.call(path)
            if result.status_code != HTTPStatus.OK:
                raise VoiceServiceError(f"语音识别失败：{result.message}")
            sentences = result.get_sentence() or []
            return "".join(s.get("text", "") for s in sentences).strip()
        finally:
            Path(path).unlink(missing_ok=True)

    return await asyncio.to_thread(_run)


async def synthesize_speech(text: str, persona: str) -> bytes:
    """文本 → mp3 bytes（CosyVoice 非流式整段合成，每次调用新建实例）。"""

    def _run() -> bytes:
        _ensure_key()
        from dashscope.audio.tts_v2 import AudioFormat, SpeechSynthesizer

        synth = SpeechSynthesizer(
            model=settings.voice_tts_model,
            voice=voice_for(persona),
            format=AudioFormat.MP3_22050HZ_MONO_256KBPS,
        )
        audio = synth.call(text)
        if not audio:
            raise VoiceServiceError("语音合成返回空音频")
        return audio

    return await asyncio.to_thread(_run)
