"""Tests for shell_env.py: rc detection, env script, rc registration."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import pytest

from therock_picker import shell_env


@pytest.mark.parametrize(
    "shell,expected",
    [
        ("/bin/bash", ".bashrc"),
        ("/usr/bin/zsh", ".zshrc"),
        ("/usr/bin/fish", None),
        ("", None),
    ],
)
def test_rc_file_for(shell: str, expected: Optional[str], tmp_path: Path) -> None:
    result = shell_env.rc_file_for(shell, tmp_path)

    assert result == (tmp_path / expected if expected else None)


def test_render_env_script_points_at_selected(tmp_path: Path) -> None:
    script = shell_env.render_env_script(tmp_path / "therock")

    assert f'export ROCM_PATH="{tmp_path / "therock" / "selected"}"' in script
    assert "$ROCM_PATH/bin:$PATH" in script
    assert "LD_LIBRARY_PATH" in script


def test_write_env_script_creates_parent_dirs(tmp_path: Path) -> None:
    env_file = tmp_path / "a" / "env.sh"

    shell_env.write_env_script(env_file, tmp_path)

    assert "ROCM_PATH" in env_file.read_text()


def test_register_in_rc_is_idempotent(tmp_path: Path) -> None:
    rc_file = tmp_path / ".zshrc"
    rc_file.write_text("export FOO=1\n")
    env_file = tmp_path / "env.sh"

    assert shell_env.register_in_rc(rc_file, env_file) is True
    assert shell_env.register_in_rc(rc_file, env_file) is False
    assert rc_file.read_text().count(f'source "{env_file}"') == 1
    assert rc_file.read_text().startswith("export FOO=1\n")
