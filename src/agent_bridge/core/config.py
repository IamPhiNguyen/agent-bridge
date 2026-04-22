"""Configuration management for AgentBridge"""

from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )

    # Server settings
    host: str = "0.0.0.0"
    port: int = 8787
    debug: bool = False

    # Database settings
    database_url: str = "sqlite+aiosqlite:///agent_bridge.db"

    # Security settings
    auth_enabled: bool = True
    auth_token: Optional[str] = None
    shared_secret: Optional[str] = None

    # Agent settings
    agent_timeout_minutes: int = 5
    agent_heartbeat_interval: int = 30  # seconds

    # Message settings
    max_message_size: int = 1024 * 1024  # 1MB
    message_retention_days: int = 7

    # Task settings
    default_task_timeout: int = 300  # 5 minutes
    max_concurrent_tasks: int = 10

    # WebSocket settings
    websocket_ping_interval: int = 30
    websocket_ping_timeout: int = 10

    @property
    def requires_auth(self) -> bool:
        """Check if authentication is required"""
        return self.auth_enabled and (self.auth_token or self.shared_secret)


# Global settings instance
settings = Settings()