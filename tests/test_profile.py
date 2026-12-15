import os
import sys

import pytest

from tools.profile import ProfileError, preview_profile, update_profile


def test_profile_preview_does_not_write(tmp_path):
    profile = tmp_path / "profile.ps1"
    original = b"# user content\n"
    profile.write_bytes(original)
    proposed = preview_profile(profile, ". 'managed.ps1'")
    assert proposed.startswith(original)
    assert b"managed.ps1" in proposed
    assert profile.read_bytes() == original


def test_create_profile_when_missing(tmp_path):
    profile = tmp_path / "new-profile.ps1"
    update_profile(profile, ". 'managed.ps1'")
    assert ". 'managed.ps1'" in profile.read_text(encoding="utf-8")


@pytest.mark.skipif(not hasattr(os, "link"), reason="os.link unavailable")
def test_new_profile_does_not_overwrite_file_created_concurrently(tmp_path, monkeypatch):
    profile = tmp_path / "profile.ps1"
    real_link = os.link
    def competing_link(source, destination):
        Path(destination).write_text("concurrent user file", encoding="utf-8")
        return real_link(source, destination)
    from pathlib import Path
    monkeypatch.setattr(os, "link", competing_link)
    with pytest.raises(ProfileError, match="appeared"):
        update_profile(profile, ". 'managed.ps1'")
    assert profile.read_text(encoding="utf-8") == "concurrent user file"


def test_existing_profile_change_during_update_is_preserved(tmp_path, monkeypatch):
    from tools import profile as profile_module

    path = tmp_path / "profile.ps1"
    path.write_text("before", encoding="utf-8")
    real_prepare = profile_module._prepare_profile
    calls = 0
    def competing_prepare(target, line):
        nonlocal calls
        calls += 1
        if calls == 2:
            path.write_text("concurrent edit", encoding="utf-8")
        return real_prepare(target, line)
    monkeypatch.setattr(profile_module, "_prepare_profile", competing_prepare)
    with pytest.raises(ProfileError, match="changed"):
        update_profile(path, ". 'managed.ps1'")
    assert path.read_text(encoding="utf-8") == "concurrent edit"


def test_profile_append_is_idempotent_and_preserves_user_text(tmp_path):
    profile = tmp_path / "profile.ps1"
    profile.write_text("# user profile\nWrite-Host 'hello'\n", encoding="utf-8")
    original = profile.read_text(encoding="utf-8")
    update_profile(profile, ". 'managed.ps1'")
    result = profile.read_text(encoding="utf-8")
    assert result.startswith(original)
    assert ". 'managed.ps1'" in result
    update_profile(profile, ". 'managed.ps1'")
    assert profile.read_text(encoding="utf-8") == result


def test_refuse_conflicting_managed_block(tmp_path):
    profile = tmp_path / "profile.ps1"
    content = "# dev-environment begin\nmodified\n# dev-environment end\n"
    profile.write_text(content, encoding="utf-8")
    with pytest.raises(ProfileError):
        update_profile(profile, ". 'managed.ps1'")
    assert profile.read_text(encoding="utf-8") == content


def test_refuse_non_utf8_without_modifying_profile(tmp_path):
    profile = tmp_path / "profile.ps1"
    content = b"\xff\xfeW\x00"
    profile.write_bytes(content)
    with pytest.raises(ProfileError, match="UTF-8"):
        update_profile(profile, ". 'managed.ps1'")
    assert profile.read_bytes() == content


def test_preserve_crlf_and_utf8_bom(tmp_path):
    profile = tmp_path / "profile.ps1"
    original = b"\xef\xbb\xbf# existing\r\n"
    profile.write_bytes(original)
    update_profile(profile, ". 'managed.ps1'")
    result = profile.read_bytes()
    assert result.startswith(original)
    assert b"# dev-environment begin\r\n" in result
    assert b"\n" not in result.replace(b"\r\n", b"")


@pytest.mark.skipif(not hasattr(os, "setxattr"), reason="POSIX extended attributes unavailable")
def test_profile_with_extended_attributes_is_not_replaced(tmp_path):
    profile = tmp_path / "profile"
    profile.write_bytes(b"keep\n")
    try:
        os.setxattr(profile, b"user.dev-environment-test", b"metadata")
    except OSError:
        pytest.skip("filesystem does not permit user extended attributes")
    with pytest.raises(ProfileError, match="extended attributes"):
        update_profile(profile, "source managed")
    assert profile.read_bytes() == b"keep\n"


@pytest.mark.skipif(not hasattr(os, "link"), reason="os.link unavailable")
def test_refuse_multiple_hardlinks(tmp_path):
    profile, other = tmp_path / "profile.ps1", tmp_path / "other.ps1"
    profile.write_text("keep", encoding="utf-8")
    try:
        os.link(profile, other)
    except PermissionError:
        pytest.skip("platform does not permit hardlinks")
    with pytest.raises(ProfileError):
        update_profile(profile, ". 'managed.ps1'")
    assert other.read_text(encoding="utf-8") == "keep"


def test_new_profile_fallback_without_os_link(tmp_path, monkeypatch):
    import builtins

    monkeypatch.delattr(os, "link", raising=False)
    profile = tmp_path / "new-profile.ps1"
    update_profile(profile, ". 'managed.ps1'")
    assert ". 'managed.ps1'" in profile.read_text(encoding="utf-8")

    racing = tmp_path / "racing.ps1"
    real_open = builtins.open

    def competing_open(file, mode="r", *args, **kwargs):
        if file == racing and mode == "xb":
            racing.write_text("concurrent user file", encoding="utf-8")
        return real_open(file, mode, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", competing_open)
    with pytest.raises(ProfileError, match="appeared"):
        update_profile(racing, ". 'managed.ps1'")
    assert racing.read_text(encoding="utf-8") == "concurrent user file"


@pytest.mark.skipif(not hasattr(os, "link"), reason="os.link unavailable")
def test_new_profile_fallback_when_os_link_permission_denied(tmp_path, monkeypatch):
    def denied_link(source, destination):
        raise PermissionError("SELinux link denied")

    monkeypatch.setattr(os, "link", denied_link)
    profile = tmp_path / "profile.ps1"
    update_profile(profile, ". 'managed.ps1'")
    assert ". 'managed.ps1'" in profile.read_text(encoding="utf-8")


def test_existing_profile_when_listxattr_unavailable(tmp_path, monkeypatch):
    from tools import profile as profile_module

    monkeypatch.delattr(os, "listxattr", raising=False)
    profile = tmp_path / "profile"
    profile.write_text("# user\n", encoding="utf-8")
    update_profile(profile, "source managed")
    assert "source managed" in profile.read_text(encoding="utf-8")
    assert profile_module.remove_profile(profile) is True
    assert profile.read_text(encoding="utf-8") == "# user\n"


@pytest.mark.skipif(sys.platform != "win32", reason="Windows ACL contract")
def test_windows_profile_retains_explicit_acl(tmp_path):
    import ctypes
    import getpass
    import subprocess
    from ctypes import wintypes

    profile = tmp_path / "profile.ps1"
    profile.write_text("# user profile\n", encoding="utf-8")
    subprocess.run(["icacls", str(profile), "/inheritance:r", "/grant:r", f"{getpass.getuser()}:(F)"],
                   check=True, capture_output=True, text=True)
    get_security = ctypes.WinDLL("advapi32", use_last_error=True).GetFileSecurityW
    get_security.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    def dacl():
        required = wintypes.DWORD()
        get_security(str(profile), 4, None, 0, ctypes.byref(required))
        buffer = ctypes.create_string_buffer(required.value)
        if not get_security(str(profile), 4, buffer, required.value, ctypes.byref(required)):
            raise ctypes.WinError(ctypes.get_last_error())
        return buffer.raw
    before = dacl()
    update_profile(profile, ". 'managed.ps1'")
    assert dacl() == before


def test_remove_profile_restores_unmanaged_content(tmp_path):
    from tools.profile import remove_profile

    profile = tmp_path / "profile.ps1"
    profile.write_bytes(b"# user line 1\r\n# user line 2\r\n")
    update_profile(profile, ". 'managed.ps1'")
    assert b"# dev-environment begin" in profile.read_bytes()
    assert remove_profile(profile) is True
    assert profile.read_bytes() == b"# user line 1\r\n# user line 2\r\n"
    assert remove_profile(profile) is False
