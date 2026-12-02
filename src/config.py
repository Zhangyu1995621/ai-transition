from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    openai_api_key: SecretStr
    llm_base_url: str = "https://api.deepseek.com/v1"
    model_name: str = "deepseek-chat"
    request_timeout: float = Field(default=30, ge=1, le=120)
    env: Literal["dev", "test", "prod"] = "dev"
    debug: bool = False
    log_level: str = "INFO"
    max_concurrency: int = Field(default=5, ge=1, le=50)

    model_config = SettingsConfigDict(
        env_file=".env", env_prefix="APP_", env_nested_delimiter="__", extra="ignore"
    )

    @model_validator(mode="after")
    def no_debug_in_prod(self) -> "Settings":
        if self.env == "prod" and self.debug:
            raise ValueError("prod 环境禁止开启 debug")
        return self


@lru_cache
def get_settings() -> Settings:
    # 必填键 openai_api_key 由 .env / 环境变量在运行时注入，
    # 静态分析看不到这层来源，故显式忽略 call-arg；缺键仍会在运行时抛 ValidationError。
    return Settings()  # type: ignore[call-arg]


def settings_snapshot(s: Settings) -> dict:
    key = s.openai_api_key.get_secret_value()
    return {
        "llm_base_url": s.llm_base_url,
        "model_name": s.model_name,
        "request_timeout": s.request_timeout,
        "env": s.env,
        "debug": s.debug,
        "log_level": s.log_level,
        "max_concurrency": s.max_concurrency,
        "openai_api_key": f"****{key[-4:]}",
    }
