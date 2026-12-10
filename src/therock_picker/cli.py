"""Non-interactive (agent-friendly) listing and selection of builds."""

from __future__ import annotations

import http.client
import json
import sys
import tarfile
from dataclasses import asdict
from pathlib import Path
from typing import Callable, Iterable, Optional, TextIO

from therock_picker.install import install_build
from therock_picker.models import TheRockBuild
from therock_picker.remote import CHANNEL_INDEX_URLS, build_url, fetch_all_channels

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_USAGE = 2


class SelectionError(ValueError):
    """Raised when a version spec doesn't resolve to exactly one build."""


def filter_builds(
    builds: Iterable[TheRockBuild],
    channel: Optional[str] = None,
    gfx: Optional[str] = None,
    platform: Optional[str] = None,
    variant: Optional[str] = None,
) -> list[TheRockBuild]:
    """Keep builds matching every filter that is not None."""
    wanted = {
        "channel": channel,
        "gfx_target": gfx,
        "platform": platform,
        "variant": variant,
    }
    return [
        build
        for build in builds
        if all(
            value is None or getattr(build, field) == value
            for field, value in wanted.items()
        )
    ]


def resolve_build(builds: list[TheRockBuild], version: str) -> TheRockBuild:
    """Return the single build whose version is `version`.

    Raises:
        SelectionError: If none or several (e.g. different gfx targets or
            variants) match; the message lists the candidates so the
            caller can add filters.
    """
    matches = [build for build in builds if build.version == version]
    if len(matches) == 1:
        return matches[0]
    if not matches:
        raise SelectionError(f"No build with version {version!r} matches the filters.")
    candidates = "\n".join(
        f"  {b.channel} {b.gfx_target} {b.variant or '-'} {b.platform}"
        for b in matches
    )
    raise SelectionError(
        f"{len(matches)} builds match {version!r}; narrow with "
        f"--channel/--gfx/--platform/--variant:\n{candidates}"
    )


def _as_record(build: TheRockBuild) -> dict:
    record = asdict(build)
    record["url"] = build_url(build, CHANNEL_INDEX_URLS[build.channel])
    return record


def _format_builds(builds: list[TheRockBuild], as_json: bool) -> str:
    if as_json:
        return json.dumps([_as_record(build) for build in builds], indent=2)
    return "\n".join(
        "\t".join(
            (b.version, b.channel, b.gfx_target, b.variant or "-", b.platform)
        )
        for b in builds
    )


def run_list(
    builds: list[TheRockBuild], as_json: bool, out: Optional[TextIO] = None
) -> int:
    """Print `builds` (tab-separated, or JSON) and return an exit code."""
    text = _format_builds(builds, as_json)
    if text:
        print(text, file=out or sys.stdout)
    return EXIT_OK


class ProgressPrinter:
    """Console progress for one phase: `\\r`-updated on a tty, else every 10%."""

    def __init__(self, label: str, err: Optional[TextIO] = None) -> None:
        self._label = label
        self._err = err
        self._last = -1

    def __call__(self, read: int, total: int) -> None:
        err = self._err or sys.stderr
        mib = read / (1 << 20)
        if not total:
            if err.isatty():
                print(f"\r{self._label}: {mib:.0f} MiB", end="", file=err, flush=True)
            return
        percent = min(100, read * 100 // total)
        step = percent if err.isatty() else percent // 10 * 10
        if step == self._last:
            return
        self._last = step
        line = f"{self._label}: {percent:3d}% ({mib:.0f}/{total / (1 << 20):.0f} MiB)"
        if err.isatty():
            print(f"\r{line}", end="\n" if percent == 100 else "", file=err, flush=True)
        else:
            print(line, file=err)


def run_select(
    builds: list[TheRockBuild],
    version: str,
    root: Path,
    install: Callable[..., Path] = install_build,
    err: Optional[TextIO] = None,
) -> int:
    """Resolve `version`, install it under `root` and print its path."""
    try:
        build = resolve_build(builds, version)
        extracted = install(
            build,
            root,
            on_progress=ProgressPrinter("Download", err),
            on_status=lambda message: print(message, file=err or sys.stderr),
            on_extract_progress=ProgressPrinter("Extract ", err),
        )
    except SelectionError as exc:
        print(exc, file=err or sys.stderr)
        return EXIT_USAGE
    except (OSError, tarfile.TarError, http.client.IncompleteRead) as exc:
        print(f"Install failed: {exc}", file=err or sys.stderr)
        return EXIT_ERROR
    print(extracted)
    return EXIT_OK


def fetch_filtered(
    channel: Optional[str],
    gfx: Optional[str],
    platform: Optional[str],
    variant: Optional[str],
    err: Optional[TextIO] = None,
) -> Optional[list[TheRockBuild]]:
    """Fetch (only the needed channels) and filter; None if every fetch failed."""
    channels = [channel] if channel else list(CHANNEL_INDEX_URLS)
    builds, errors = fetch_all_channels(channels)
    for message in errors:
        print(f"Warning: {message}", file=err or sys.stderr)
    if errors and not builds:
        return None
    return filter_builds(builds, channel, gfx, platform, variant)
