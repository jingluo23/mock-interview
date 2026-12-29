"""全局配置：.env + Pydantic Settings（设计书 3.3 横切关注点）。

新增配置项无需改本文件：直接在 .env 写一行，代码里 settings.<键名> 即可读取（值均为字符串）。
"""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="allow")

    # ---- 数据库 ----
    db_host: str = "127.0.0.1"
    db_port: int = 3306
    db_user: str = "root"
    db_password: str = "123456"
    db_name: str = "mock_interview"

    # ---- Redis ----
    redis_url: str = "redis://127.0.0.1:6379/0"

    # ---- DeepSeek ----
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-v4-flash-vision-exp"

    # ---- 阿里云百炼（语音 ASR / TTS）----
    dashscope_api_key: str = ""
    voice_asr_model: str = "paraformer-realtime-v2"
    voice_tts_model: str = "cosyvoice-v2"
    voice_hr: str = "longwan_v2"        # 王姐 · 积极知性女
    voice_tech: str = "longcheng_v2"    # 李工 · 智慧青年男
    voice_director: str = "longshu_v2"      # 陈总 · 沉稳权威男

    # ---- 联网搜索 ----
    search_provider: str = "so"  # so(360,默认) / bing / tavily / searxng / none
    tavily_api_key: str = ""
    searxng_base_url: str = ""
    search_daily_quota: int = 100

    # ---- 服务 ----
    jwt_secret: str = "please-change-me"
    jwt_expire_hours: int = 72
    host: str = "0.0.0.0"
    port: int = 8000
    # CORS 允许来源：* = 放行任意域名/IP（配合 host=0.0.0.0）；
    # 需收紧时改为逗号分隔白名单，如 http://localhost:5173,http://127.0.0.1:5173
    cors_origins: str = "*"

    @property
    def db_url(self) -> str:
        """aiomysql 异步 DSN。"""
        return (
            f"mysql+aiomysql://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}?charset=utf8mb4"
        )

    @property
    def db_url_raw(self) -> str:
        """LangGraph checkpoint saver 用的裸 DSN（mysql:// 前缀）。"""
        return (
            f"mysql://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )

    @property
    def llm_ready(self) -> bool:
        return bool(self.deepseek_api_key.strip())

    @property
    def voice_ready(self) -> bool:
        return bool(self.dashscope_api_key.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
