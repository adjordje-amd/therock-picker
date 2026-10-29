"""Persist user settings (the TheRock root path)."""

from __future__ import annotations

import json
import os
from pathlib import Path

from therock_picker.shell_env import write_env_script

_APP_DIR_NAME = "therock-picker"
DEFAULT_THEROCK_PATH = str(Path.home() / "therock")


def _config_dir() -> Path:
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / _APP_DIR_NAME
    return Path.home() / ".config" / _APP_DIR_NAME


def _config_file() -> Path:
    return _config_dir() / "config.json"


def _load_config() -> dict:
    try:
        data = json.loads(_config_file().read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _save_config_key(key: str, value: object) -> None:
    config_file = _config_file()
    config_file.parent.mkdir(parents=True, exist_ok=True)
    data = _load_config()
    data[key] = value
    config_file.write_text(json.dumps(data))


def load_therock_path() -> str:
    """Return the configured TheRock root path (default ~/therock).

    Contains a `versions/` subdirectory (downloads are extracted there)
    and a `selected` symlink pointing at the active version.
    """
    path = _load_config().get("therock_path")
    return path.strip() if isinstance(path, str) and path.strip() else DEFAULT_THEROCK_PATH


def save_therock_path(path: str) -> None:
    """Persist `path` as the TheRock root path for future runs."""
    _save_config_key("therock_path", path.strip())
    env_file = env_script_path()
    if env_file.exists():
        write_env_script(env_file, Path(path.strip()).expanduser())


def load_channel() -> str:
    """Return the persisted build channel ("nightly", "rc" or "dev")."""
    config = _load_config()
    channel = config.get("channel")
    if isinstance(channel, str):
        return channel
    return "rc" if config.get("use_rc_builds") else "nightly"


def save_channel(channel: str) -> None:
    """Persist the build channel for future runs."""
    _save_config_key("channel", channel)


def env_script_path() -> Path:
    """Return where the generated shell env file lives."""
    return _config_dir() / "env.sh"


def load_shell_env_prompted() -> bool:
    """Return True if the first-run shell setup was already offered."""
    return _load_config().get("shell_env_prompted") is True


def save_shell_env_prompted() -> None:
    """Remember that the first-run shell setup was offered."""
    _save_config_key("shell_env_prompted", True)
