"""Entry point for the TheRock Picker."""

import argparse
import os
import sys
from pathlib import Path

from therock_picker.app import TheRockApp
from therock_picker.cli import EXIT_ERROR, fetch_filtered, run_list, run_select
from therock_picker.config import (
    env_script_path,
    load_shell_env_prompted,
    load_therock_path,
    save_shell_env_prompted,
)
from therock_picker.remote import CHANNEL_INDEX_URLS
from therock_picker.shell_env import register_in_rc, rc_file_for, write_env_script
from therock_picker.update import current_version, fetch_latest_version, is_newer, perform_update


def _run_update() -> int:
    """Check for and apply an update; print progress and return an exit code."""
    print(f"Current version: {current_version()}")
    latest = fetch_latest_version()
    if latest is None:
        print("Could not check for updates (network error).")
        return 1
    if not is_newer(latest, current_version()):
        print("Already up to date.")
        return 0

    print(f"Updating to v{latest}...")
    success, output = perform_update()
    if not success:
        print(f"Update failed: {output}")
        return 1
    print(f"Updated to v{latest}.")
    return 0


def _write_env_script() -> Path:
    """Write the env file for the configured TheRock path; return its location."""
    env_file = env_script_path()
    write_env_script(env_file, Path(load_therock_path()).expanduser())
    return env_file


def _setup_shell_env(force: bool = False) -> None:
    """Offer once (or when `force`) to source the env file from the shell rc."""
    if not force and (load_shell_env_prompted() or not sys.stdin.isatty()):
        return
    env_file = _write_env_script()
    save_shell_env_prompted()
    rc_file = rc_file_for(os.environ.get("SHELL", ""), Path.home())
    if rc_file is None:
        print(f"Unsupported shell. Add this to your shell rc file:\n  source {env_file}")
        return
    answer = input(
        f"Add 'source {env_file}' to {rc_file} so ROCM_PATH, PATH and "
        "LD_LIBRARY_PATH follow the selected build? [Y/n] "
    )
    if answer.strip().lower() not in ("", "y", "yes"):
        print("Skipped. Run `therock-picker --setup-env` to set it up later.")
        return
    added = register_in_rc(rc_file, env_file)
    print(f"{'Added to' if added else 'Already in'} {rc_file}. Restart your shell to apply.")


def _run_cli(args: argparse.Namespace) -> int:
    """Handle --list / --select without starting the TUI."""
    builds = fetch_filtered(args.channel, args.gfx, args.platform, args.variant)
    if builds is None:
        print("Could not fetch the remote build list.", file=sys.stderr)
        return EXIT_ERROR
    if args.select:
        root = Path(load_therock_path()).expanduser()
        code = run_select(builds, args.select, root)
        _write_env_script()
        return code
    return run_list(builds, args.json)


def main() -> None:
    """Launch the TheRock Picker application, or handle --update."""
    parser = argparse.ArgumentParser(prog="therock-picker")
    parser.add_argument(
        "--update", action="store_true", help="Check for and install an update, then exit."
    )
    parser.add_argument(
        "--setup-env", action="store_true", help="Set up shell environment variables, then exit."
    )
    parser.add_argument(
        "--list", action="store_true", help="List available remote builds, then exit."
    )
    parser.add_argument(
        "--select",
        metavar="VERSION",
        help="Download (if needed) and select the build with this exact version, then exit.",
    )
    parser.add_argument("--channel", choices=list(CHANNEL_INDEX_URLS), help="Filter by channel.")
    parser.add_argument("--gfx", help="Filter by GPU target, e.g. gfx110X.")
    parser.add_argument("--platform", help="Filter by platform, e.g. linux.")
    parser.add_argument("--variant", help="Filter by variant, e.g. dgpu.")
    parser.add_argument("--json", action="store_true", help="With --list: print JSON.")
    args = parser.parse_args()

    if args.update:
        sys.exit(_run_update())

    if args.list or args.select:
        sys.exit(_run_cli(args))

    if args.setup_env:
        _setup_shell_env(force=True)
        return

    _setup_shell_env()
    TheRockApp().run()


if __name__ == "__main__":
    main()
