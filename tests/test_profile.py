import os
import sys

import pytest

from tools.profile import ProfileError, update_profile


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


def test_refuse_multiple_hardlinks(tmp_path):
    profile, other = tmp_path / "profile.ps1", tmp_path / "other.ps1"
    profile.write_text("keep", encoding="utf-8")
    os.link(profile, other)
    with pytest.raises(ProfileError):
        update_profile(profile, ". 'managed.ps1'")
    assert other.read_text(encoding="utf-8") == "keep"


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
