from pathlib import Path
import zipfile

import pytest

from tools import release


def test_release_includes_only_explicit_files(tmp_path, monkeypatch):
    monkeypatch.setattr(release, "ROOT", tmp_path)
    monkeypatch.setattr(release, "FILES", {"a.txt": "a.txt"})
    (tmp_path / "a.txt").write_text("safe", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("secret", encoding="utf-8")
    archive = release.build(tmp_path / "out")
    with zipfile.ZipFile(archive) as bundle:
        assert bundle.namelist() == ["termux-lite/a.txt"]
    assert archive.with_suffix(".zip.sha256").is_file()


def test_release_fails_if_allowlisted_source_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(release, "ROOT", tmp_path)
    monkeypatch.setattr(release, "FILES", {"missing": "missing"})
    with pytest.raises(FileNotFoundError):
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
