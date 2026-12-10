"""Download, extract and activate a TheRock build."""

from __future__ import annotations

import contextlib
from pathlib import Path
from typing import Callable, Optional

from therock_picker.local import selected_link, update_symlink, versions_dir
from therock_picker.models import TheRockBuild
from therock_picker.remote import CHANNEL_INDEX_URLS, download_build, extract_build

_ARCHIVE_SUFFIX = ".tar.gz"


def install_build(
    build: TheRockBuild,
    root: Path,
    on_progress: Optional[Callable[[int, int], None]] = None,
    on_status: Optional[Callable[[str], None]] = None,
    on_extract_progress: Optional[Callable[[int, int], None]] = None,
) -> Path:
    """Make `build` the selected build under `root`, fetching it if needed.

    An already-extracted build is reused; otherwise it is downloaded,
    extracted and the tarball removed.

    Args:
        build: Remote build (its `channel` picks the download index).
        root: TheRock root directory.
        on_progress: Download progress callback `(bytes_read, total)`.
        on_status: Callback receiving a human-readable step message.
        on_extract_progress: Extraction progress callback `(bytes_read, total)`.

    Returns:
        Path of the extracted build the `selected` symlink now points at.

    Raises:
        OSError, tarfile.TarError: If download or extraction fails.
    """
    status = on_status or (lambda _message: None)
    dest_dir = versions_dir(root)
    extracted = dest_dir / build.filename[: -len(_ARCHIVE_SUFFIX)]
    if not extracted.is_dir():
        status(f"Downloading {build.filename}...")
        archive = download_build(
            build, dest_dir, CHANNEL_INDEX_URLS[build.channel], on_progress
        )
        status(f"Extracting {archive.name}...")
        extracted = extract_build(archive, dest_dir, on_extract_progress)
        with contextlib.suppress(OSError):
            archive.unlink()
    update_symlink(extracted, selected_link(root))
    return extracted
