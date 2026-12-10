import json

import pytest

from therock_picker.cli import (
    EXIT_OK,
    EXIT_USAGE,
    ProgressPrinter,
    SelectionError,
    filter_builds,
    resolve_build,
    run_list,
    run_select,
)
from therock_picker.install import install_build
from therock_picker.models import TheRockBuild
from therock_picker.remote import extract_build


def _build(version="7.1.0", channel="nightly", gfx="gfx110X", variant="", platform="linux"):
    name = f"therock-dist-{platform}-{gfx}-{version}.tar.gz"
    return TheRockBuild(platform, gfx, variant, version, name, channel=channel)


BUILDS = [
    _build("1", "nightly"),
    _build("1", "rc", gfx="gfx94X"),
    _build("2", "rc"),
]


def test_filter_builds_by_channel_and_gfx():
    assert filter_builds(BUILDS, channel="rc", gfx="gfx94X") == [BUILDS[1]]


def test_filter_builds_no_filters_keeps_all():
    assert filter_builds(BUILDS) == BUILDS


def test_resolve_build_unique():
    assert resolve_build(BUILDS, "2") is BUILDS[2]


def test_resolve_build_ambiguous_lists_candidates():
    with pytest.raises(SelectionError, match=r"(?s)2 builds match.*gfx94X"):
        resolve_build(BUILDS, "1")


def test_resolve_build_missing():
    with pytest.raises(SelectionError, match="No build"):
        resolve_build(BUILDS, "9")


def test_run_list_json():
    import io

    out = io.StringIO()
    assert run_list(BUILDS[:1], as_json=True, out=out) == EXIT_OK
    record = json.loads(out.getvalue())[0]
    assert record["version"] == "1"
    assert record["url"].startswith("https://nightly.repo.amd.com/")


def test_run_select_prints_path(tmp_path, capsys):
    result = run_select(BUILDS, "2", tmp_path, install=lambda b, r, **kwargs: tmp_path / "x")
    assert result == EXIT_OK
    assert capsys.readouterr().out.strip() == str(tmp_path / "x")


def test_run_select_ambiguous_is_usage_error(tmp_path, capsys):
    assert run_select(BUILDS, "1", tmp_path) == EXIT_USAGE
    assert "narrow with" in capsys.readouterr().err


def test_install_build_reuses_extracted(tmp_path):
    build = _build("3")
    extracted = tmp_path / "versions" / build.filename[: -len(".tar.gz")]
    extracted.mkdir(parents=True)
    assert install_build(build, tmp_path) == extracted
    assert (tmp_path / "selected").resolve() == extracted.resolve()


def test_progress_printer_non_tty_prints_every_ten_percent():
    import io

    err = io.StringIO()
    printer = ProgressPrinter("Download", err)
    for read in range(0, 101, 1):
        printer(read, 100)
    assert err.getvalue().count("\n") == 11


def test_extract_build_reports_progress(tmp_path):
    import tarfile

    src = tmp_path / "f.txt"
    src.write_text("x" * 100000)
    archive = tmp_path / "therock-dist-linux-gfx110X-1.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        tar.add(src, arcname="f.txt")
    calls = []
    out = extract_build(archive, tmp_path / "out", lambda r, t: calls.append((r, t)))
    assert (out / "f.txt").exists()
    assert calls and calls[-1][0] == calls[-1][1] == archive.stat().st_size
