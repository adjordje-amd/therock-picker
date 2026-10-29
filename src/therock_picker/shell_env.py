"""Generate a shell env file for the selected TheRock build and register it."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from therock_picker.local import selected_link

_RC_FILES = {"bash": ".bashrc", "zsh": ".zshrc"}


def rc_file_for(shell: str, home: Path) -> Optional[Path]:
    """Return the rc file for the `$SHELL` value, or None if unsupported."""
    name = _RC_FILES.get(Path(shell).name)
    return home / name if name else None


def render_env_script(therock_path: Path) -> str:
    """Return POSIX shell exports pointing at the `selected` symlink."""
    return (
        f'export ROCM_PATH="{selected_link(therock_path)}"\n'
        'export PATH="$ROCM_PATH/bin:$PATH"\n'
        'export LD_LIBRARY_PATH="$ROCM_PATH/lib:$ROCM_PATH/lib64'
        '${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"\n'
    )


def write_env_script(env_file: Path, therock_path: Path) -> None:
    """Write the env file for `therock_path`, creating parent dirs."""
    env_file.parent.mkdir(parents=True, exist_ok=True)
    env_file.write_text(render_env_script(therock_path))


def register_in_rc(rc_file: Path, env_file: Path) -> bool:
    """Append a `source` line for `env_file` to `rc_file` unless present.

    Returns:
        True if the line was added, False if it was already there.
    """
    line = f'source "{env_file}"'
    existing = rc_file.read_text() if rc_file.exists() else ""
    if line in existing:
        return False
    with rc_file.open("a") as handle:
        handle.write(f"\n# TheRock Picker\n{line}\n")
    return True
