from pathlib import Path
import zipfile

import pytest

from tools import release


def test_release_includes_only_explicit_files(tmp_path, monkeypatch):
    import hashlib

    monkeypatch.setattr(release, "ROOT", tmp_path)
    monkeypatch.setattr(release, "FILES", {"a.txt": "a.txt"})
    (tmp_path / "a.txt").write_text("safe", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("secret", encoding="utf-8")
    archive = release.build(tmp_path / "out")
    with zipfile.ZipFile(archive) as bundle:
        assert bundle.namelist() == ["termux-lite/a.txt"]
    expected = hashlib.sha256(archive.read_bytes()).hexdigest()
    assert archive.with_suffix(".zip.sha256").read_text(encoding="ascii") == f"{expected}  termux-lite.zip\n"


def test_release_fails_if_allowlisted_source_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(release, "ROOT", tmp_path)
    monkeypatch.setattr(release, "FILES", {"missing": "missing"})
    with pytest.raises(FileNotFoundError):
        release.build(tmp_path / "out")


def test_release_rejects_duplicate_archive_paths(tmp_path, monkeypatch):
    monkeypatch.setattr(release, "ROOT", tmp_path)
    monkeypatch.setattr(release, "FILES", {"a": "Same", "b": "same"})
    (tmp_path / "a").write_text("one", encoding="utf-8")
    (tmp_path / "b").write_text("two", encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate"):
        release.build(tmp_path / "out")


def test_release_rejects_file_directory_conflict(tmp_path, monkeypatch):
    monkeypatch.setattr(release, "ROOT", tmp_path)
    monkeypatch.setattr(release, "FILES", {"a": "config", "b": "config/file"})
    (tmp_path / "a").write_text("one", encoding="utf-8")
    (tmp_path / "b").write_text("two", encoding="utf-8")
    with pytest.raises(ValueError, match="conflict"):
        release.build(tmp_path / "out")


def test_release_rejects_sources_outside_repo(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    root.mkdir()
    (tmp_path / "outside").write_text("private", encoding="utf-8")
    monkeypatch.setattr(release, "ROOT", root)
    monkeypatch.setattr(release, "FILES", {"../outside": "file"})
    with pytest.raises(ValueError, match="outside"):
        release.build(tmp_path / "out")


def test_release_bytes_do_not_depend_on_file_timestamp_or_crlf(tmp_path, monkeypatch):
    import os

    monkeypatch.setattr(release, "ROOT", tmp_path)
    monkeypatch.setattr(release, "FILES", {"a.txt": "a.txt"})
    source = tmp_path / "a.txt"
    source.write_bytes(b"first\r\nsecond\r\n")
    first = release.build(tmp_path / "one")
    source.write_bytes(b"first\nsecond\n")
    os.utime(source, (1_600_000_000, 1_600_000_000))
    second = release.build(tmp_path / "two")
    assert first.read_bytes() == second.read_bytes()
    with zipfile.ZipFile(second) as bundle:
        assert bundle.read("termux-lite/a.txt") == b"first\nsecond\n"


@pytest.mark.parametrize("target", ["../escape", "C:/escape", r"..\escape"])
def test_release_rejects_parent_traversal(tmp_path, monkeypatch, target):
    monkeypatch.setattr(release, "ROOT", tmp_path)
    monkeypatch.setattr(release, "FILES", {"a": target})
    (tmp_path / "a").write_text("safe", encoding="utf-8")
    with pytest.raises(ValueError, match="unsafe"):
        release.build(tmp_path / "out")


def test_ai_instructions_fit_limit():
    instructions = (release.ROOT / "config/termux-lite/AI_INSTRUCTIONS.md").read_text(encoding="utf-8")
    assert len(instructions) < 16000


def test_release_rejects_modified_pinned_upstream(tmp_path, monkeypatch):
    monkeypatch.setattr(release, "ROOT", tmp_path)
    monkeypatch.setattr(release, "FILES", {"source": "source"})
    monkeypatch.setattr(release, "UPSTREAM_HASHES", {"source": "0" * 64}, raising=False)
    (tmp_path / "source").write_text("modified", encoding="utf-8")
    with pytest.raises(ValueError, match="revision"):
        release.build(tmp_path / "out")


def test_archive_packager_uses_bundled_source(tmp_path, monkeypatch):
    import importlib.util
    import sys

    archive = release.build(tmp_path / "dist")
    extracted = tmp_path / "unpacked"
    with zipfile.ZipFile(archive) as bundle:
        bundle.extractall(extracted)
    tool_dir = extracted / "termux-lite" / "tools"
    monkeypatch.syspath_prepend(str(tool_dir))
    monkeypatch.delitem(sys.modules, "zip_for_llms", raising=False)
    spec = importlib.util.spec_from_file_location("bundled_safe_packager", tool_dir / "safe_zip_for_llms.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    source = tmp_path / "project"
    source.mkdir()
    (source / "ok.txt").write_text("ok", encoding="utf-8")
    output = tmp_path / "project.zip"
    assert module.main([str(source), "-o", str(output)]) == 0
    assert Path(sys.modules["zip_for_llms"].__file__).parent == tool_dir
    with zipfile.ZipFile(output) as result:
        assert "ok.txt" in result.namelist()


def test_termux_installer_uses_xz_utils_package():
    install_sh = (release.ROOT / "config/termux-lite/install.sh").read_text(encoding="utf-8")
    pkg_lines = [line for line in install_sh.splitlines() if line.startswith("pkg install ")]
    assert len(pkg_lines) == 1
    packages = pkg_lines[0].split()
    assert "xz-utils" in packages
    assert "xz" not in packages


def test_release_excludes_integration_lab():
    assert all("integration-lab" not in source and "integration-lab" not in target for source, target in release.FILES.items())
