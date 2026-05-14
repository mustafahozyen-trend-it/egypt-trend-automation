"""Configuration manager for the Egypt Daily Trend Automation System.

Handles loading configuration from YAML files and environment variables,
with clean separation between config (config.yaml) and secrets (.env).
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Optional

import yaml
from dotenv import load_dotenv


class ConfigError(Exception):
    """Raised when configuration is invalid or missing."""
    pass


class ConfigManager:
    """Manages application configuration from YAML and environment variables.

    Config hierarchy:
    1. Environment variables (highest priority)
    2. .env file
    3. config.yaml
    4. config.example.yaml (defaults)
    """

    _instance: Optional[ConfigManager] = None
    _config: dict[str, Any] = {}

    def __new__(cls) -> ConfigManager:
        """Singleton pattern for configuration."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self) -> None:
        if not self._config:
            self._load()

    def _load(self) -> None:
        """Load configuration from all sources."""
        project_root = self._find_project_root()

        # Load .env file first
        env_path = project_root / ".env"
        if env_path.exists():
            load_dotenv(env_path)

        # Load YAML config
        config_path = project_root / "config.yaml"
        example_path = project_root / "config.example.yaml"

        if config_path.exists():
            with open(config_path, "r", encoding="utf-8") as f:
                self._config = yaml.safe_load(f) or {}
        elif example_path.exists():
            with open(example_path, "r", encoding="utf-8") as f:
                self._config = yaml.safe_load(f) or {}
        else:
            self._config = {}

        # Resolve environment variable references in config
        self._resolve_env_vars(self._config)

    def _find_project_root(self) -> Path:
        """Find the project root directory."""
        # Check for common markers
        current = Path.cwd()
        markers = ["config.yaml", "config.example.yaml", "pyproject.toml", "main.py"]
        for _ in range(5):
            if any((current / marker).exists() for marker in markers):
                return current
            parent = current.parent
            if parent == current:
                break
            current = parent
        return Path.cwd()

    def _resolve_env_vars(self, config: dict[str, Any]) -> None:
        """Recursively resolve ${VAR} references in config values."""
        for key, value in config.items():
            if isinstance(value, str) and value.startswith("${") and value.endswith("}"):
                env_var = value[2:-1]
                config[key] = os.environ.get(env_var, "")
            elif isinstance(value, dict):
                self._resolve_env_vars(value)

    def get(self, key_path: str, default: Any = None) -> Any:
        """Get a configuration value using dot-notation path.

        Args:
            key_path: Dot-separated path like 'telegram.bot_token'.
            default: Default value if key not found.

        Returns:
            Configuration value or default.

        Example:
            config.get('telegram.bot_token')
            config.get('scoring.weights.virality', 0.25)
        """
        keys = key_path.split(".")
        value = self._config
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
                if value is None:
                    return default
            else:
                return default
        return value if value is not None else default

    def get_required(self, key_path: str) -> Any:
        """Get a required configuration value. Raises if missing.

        Args:
            key_path: Dot-separated path.

        Returns:
            Configuration value.

        Raises:
            ConfigError: If the key is not found or empty.
        """
        value = self.get(key_path)
        if value is None or value == "":
            raise ConfigError(
                f"Required configuration '{key_path}' is missing or empty. "
                f"Check config.yaml and .env files."
            )
        return value

    def get_section(self, section: str) -> dict[str, Any]:
        """Get an entire configuration section.

        Args:
            section: Top-level section name.

        Returns:
            Section dict or empty dict.
        """
        return self._config.get(section, {})

    @property
    def telegram_bot_token(self) -> str:
        """Get Telegram bot token."""
        return self.get_required("telegram.bot_token")

    @property
    def telegram_chat_id(self) -> str:
        """Get Telegram chat ID."""
        return self.get_required("telegram.chat_id")

    @property
    def gemini_api_key(self) -> str:
        """Get Gemini API key."""
        return self.get_required("gemini.api_key")

    @property
    def video_api_key(self) -> str:
        """Get video generation API key."""
        return self.get_required("video.api_key")

    @property
    def approval_mode(self) -> bool:
        """Check if approval mode is enabled."""
        return bool(self.get("approval.mode", False))

    @property
    def safety_strictness(self) -> str:
        """Get safety strictness level."""
        return self.get("safety.strictness", "high")

    @property
    def scoring_weights(self) -> dict[str, float]:
        """Get scoring weights."""
        return self.get("scoring.weights", {
            "virality": 0.25,
            "egypt_relevance": 0.25,
            "visual_potential": 0.15,
            "safety": 0.15,
            "memeability": 0.10,
            "audience_fit": 0.10,
        })

    @property
    def storage_base_path(self) -> Path:
        """Get base storage path."""
        return Path(self.get("storage.base_path", "./artifacts"))

    @property
    def retry_config(self) -> dict[str, Any]:
        """Get retry configuration."""
        return {
            "max_attempts": self.get("retry.max_attempts", 3),
            "base_delay": self.get("retry.base_delay_seconds", 5),
            "max_delay": self.get("retry.max_delay_seconds", 60),
            "exponential": self.get("retry.exponential_backoff", True),
        }

    def is_platform_enabled(self, platform: str) -> bool:
        """Check if a social platform is enabled.

        Args:
            platform: Platform name (facebook, instagram, tiktok).

        Returns:
            True if platform is enabled in config.
        """
        return bool(self.get(f"social_platforms.{platform}.enabled", False))

    def reload(self) -> None:
        """Force reload configuration from disk."""
        self._config = {}
        self._load()

    def to_dict(self) -> dict[str, Any]:
        """Export configuration as dict (redacting secrets)."""
        import copy
        redacted = copy.deepcopy(self._config)
        self._redact_secrets(redacted)
        return redacted

    def _redact_secrets(self, config: dict[str, Any]) -> None:
        """Redact sensitive values in config dict."""
        secret_keys = {"token", "key", "secret", "password", "access_token", "api_key"}
        for key, value in config.items():
            if isinstance(value, dict):
                self._redact_secrets(value)
            elif isinstance(value, str) and any(sk in key.lower() for sk in secret_keys):
                if value and len(value) > 4:
                    config[key] = value[:4] + "****"


def get_config() -> ConfigManager:
    """Get the global configuration instance.

    Returns:
        ConfigManager singleton instance.
    """
    return ConfigManager()
