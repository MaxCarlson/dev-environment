import zipfile
from pathlib import Path

import pytest

from tools import safe_zip_for_llms


def test_packaging_excludes_common_secret_paths(tmp_path, monkeypatch):
    root = tmp_path / "project"
    root.mkdir()
    (root / "main.py").write_text("print('safe')\n", encoding="utf-8")
    (root / ".env").write_text("do not ship", encoding="utf-8")
    (root / ".ssh").mkdir()
    (root / ".ssh" / "id_rsa").write_text("do not ship", encoding="utf-8")
    (root / "nested").mkdir()
    (root / "nested" / ".env.local").write_text("do not ship", encoding="utf-8")
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1] / "upstream/scripts/pyscripts"))
    output = tmp_path / "bundle.zip"
    assert safe_zip_for_llms.main([str(root), "-z", "-o", str(output)]) == 0
    with zipfile.ZipFile(output) as archive:
        names = archive.namelist()
        assert "main.py" in names
        assert ".env" not in names
        assert not any(name.startswith(".ssh/") for name in names)
        assert "nested/.env.local" not in names


@pytest.mark.parametrize("option", ["-G", "--gemini", "--gem", "-I.env", "--include-file=.env", "--include-f", "-K*.key", "--keep-p", "-vG", "-F", "--flatten", "-N", "--name-by-path"])
def test_unsafe_upstream_options_are_rejected(tmp_path, option, monkeypatch):
    import sys
    from types import SimpleNamespace

    def must_not_run(_args):
        raise AssertionError("unsafe option reached upstream")
    monkeypatch.setitem(sys.modules, "zip_for_llms", SimpleNamespace(main=must_not_run))
    assert safe_zip_for_llms.main([str(tmp_path), "--preview", option]) != 0


def test_flatten_cannot_delete_existing_source_directory(tmp_path, monkeypatch):
    import sys
    from types import SimpleNamespace

    def must_not_run(_args):
        raise AssertionError("flatten reached unsafe upstream")
    monkeypatch.setitem(sys.modules, "zip_for_llms", SimpleNamespace(main=must_not_run))
    root = tmp_path / "project"
    root.mkdir()
    existing = root / "_flattened"
    existing.mkdir()
    sentinel = existing / "keep.txt"
    sentinel.write_text("keep", encoding="utf-8")
    assert safe_zip_for_llms.main([str(root), "-f", "-F", "-o", str(tmp_path / "out")]) != 0
    assert sentinel.read_text(encoding="utf-8") == "keep"


def test_symlinks_to_outside_are_rejected(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    secret = tmp_path / "outside"
    secret.write_text("private", encoding="utf-8")
    try:
        (root / "link").symlink_to(secret)
    except OSError:
        pytest.skip("creating a symlink is unavailable on this host")
    assert safe_zip_for_llms.main([str(root), "--preview"]) != 0


def test_link_discovery_fails_closed_even_if_link_creation_is_unavailable(tmp_path, monkeypatch):
    root = tmp_path / "project"
    root.mkdir()
    link = root / "link"
    link.write_text("placeholder", encoding="utf-8")
    original = Path.is_symlink
    monkeypatch.setattr(Path, "is_symlink", lambda path: path == link or original(path))
    assert safe_zip_for_llms.main([str(root), "--preview"]) != 0


def test_packaging_refuses_output_in_source(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    assert safe_zip_for_llms.main([str(root), "-o", str(root / "bundle.zip")]) != 0


def test_packaging_rejects_reserved_structure_filename(tmp_path, monkeypatch):
    import sys
    from types import SimpleNamespace

    def must_not_run(_args):
        raise AssertionError("reserved name reached upstream")
    monkeypatch.setitem(sys.modules, "zip_for_llms", SimpleNamespace(main=must_not_run))
    root = tmp_path / "project"
    root.mkdir()
    existing = root / "folder_structure.txt"
    existing.write_text("preserve", encoding="utf-8")
    assert safe_zip_for_llms.main([str(root), "--preview"]) != 0
    assert existing.read_text(encoding="utf-8") == "preserve"


def test_consolidated_text_excludes_secret_contents(tmp_path, monkeypatch):
    root = tmp_path / "project"
    root.mkdir()
    (root / "ok.py").write_text("safe text", encoding="utf-8")
    (root / ".env").write_text("private sentinel", encoding="utf-8")
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1] / "upstream/scripts/pyscripts"))
    output = tmp_path / "bundle.txt"
    assert safe_zip_for_llms.main([str(root), "-f", "-o", str(output)]) == 0
    result = output.read_text(encoding="utf-8")
    assert "safe text" in result
    assert "private sentinel" not in result


def test_packaging_refuses_to_overwrite_existing_output(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    output = tmp_path / "existing.zip"
    output.write_bytes(b"keep")
    assert safe_zip_for_llms.main([str(root), "-z", "-o", str(output)]) != 0
    assert output.read_bytes() == b"keep"
