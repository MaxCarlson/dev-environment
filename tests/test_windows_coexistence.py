"""Run the real DevEnv Windows installer and the real W11-powershell bootstrap installer together.

Everything happens in fixture homes with a file-backed User PATH store; the host registry,
profile, and backups are never touched.
"""

import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from tools import user_path, windows_install

ROOT = Path(__file__).resolve().parents[1]
W11 = ROOT / "upstream" / "W11-powershell"
W11_INSTALLER = W11 / "Profiles" / "Install-ProfileBootstrap.ps1"
PWSH = shutil.which("pwsh")
DEV_BEGIN, DEV_END = "# dev-environment begin", "# dev-environment end"
W11_BEGIN, W11_END = "# w11-powershell begin", "# w11-powershell end"
LAUNCHERS = ("c2c", "rwc", "gcb", "scb", "otc", "zip-for-llms")

pytestmark = pytest.mark.skipif(
    sys.platform != "win32" or PWSH is None or not W11_INSTALLER.is_file(),
    reason="Windows with pwsh and the W11-powershell submodule required",
)


def _env(home, extra_path=""):
    env = {k: v for k, v in os.environ.items() if k.upper() not in {"PWSH_REPO", "W11_ROOT"}}
    system = os.environ.get("SystemRoot", r"C:\Windows")
    env.update(
        USERPROFILE=str(home), HOME=str(home), LOCALAPPDATA=str(home / "AppData" / "Local"),
        APPDATA=str(home / "AppData" / "Roaming"),
        PATH=os.pathsep.join(p for p in (str(Path(PWSH).parent), rf"{system}\System32", system, extra_path) if p),
    )
    return env


def _pwsh(home, *args, extra_path=""):
    return subprocess.run([PWSH, "-NoProfile", "-NonInteractive", *args], env=_env(home, extra_path),
                          capture_output=True, text=True, check=False)


def _w11(home, action, profile, apply=True):
    args = ["-File", str(W11_INSTALLER), "-Action", action, "-ProfilePaths", str(profile),
            "-BackupDir", str(home / "w11-backups"), "-RepoRoot", str(W11)]
    if apply:
        args.append("-Apply")
    return _pwsh(home, *args)


@pytest.fixture
def lab(tmp_path):
    home = tmp_path / "user"
    docs = tmp_path / "OneDrive" / "Documents"  # redirected Documents location
    profile = docs / "PowerShell" / "Microsoft.PowerShell_profile.ps1"
    profile.parent.mkdir(parents=True)
    (home / "AppData" / "Local").mkdir(parents=True)
    store = user_path.FileStore(tmp_path / "env.json")
    return home, profile, store


def _devenv(home, profile, store):
    return windows_install.install(ROOT, home, profile_path=profile, python_exe=sys.executable, user_path_store=store)


def _write(path, text):
    Path(path).write_bytes(text.encode("utf-8"))


def _text(profile):
    return profile.read_bytes().decode("utf-8")


def _digest(profile):
    return hashlib.sha256(profile.read_bytes()).hexdigest()


def test_devenv_then_w11_preserves_both_blocks_and_user_content(lab):
    home, profile, store = lab
    _write(profile, "# user top\r\nSet-Alias ll Get-ChildItem\r\n")
    assert _devenv(home, profile, store) == 0
    result = _w11(home, "Install", profile)
    assert result.returncode == 0, result.stderr + result.stdout
    text = _text(profile)
    assert "Set-Alias ll Get-ChildItem" in text and text.startswith("# user top")
    for marker in (DEV_BEGIN, DEV_END, W11_BEGIN, W11_END):
        assert text.count(marker) == 1
    assert _devenv(home, profile, store) == 0  # DevEnv recognises its block after W11 ran
    assert _w11(home, "Install", profile).returncode == 0
    assert _text(profile) == text  # repeated installs in both orders are no-ops


def test_w11_then_devenv_preserves_both_blocks_and_is_idempotent(lab):
    home, profile, store = lab
    _write(profile, "# user top\r\n")
    assert _w11(home, "Install", profile).returncode == 0
    assert _devenv(home, profile, store) == 0
    first = _digest(profile)
    assert _devenv(home, profile, store) == 0
    assert _w11(home, "Install", profile).returncode == 0
    assert _digest(profile) == first
    text = _text(profile)
    for marker in (DEV_BEGIN, DEV_END, W11_BEGIN, W11_END):
        assert text.count(marker) == 1


def test_independent_uninstall_leaves_the_other_component(lab):
    home, profile, store = lab
    _write(profile, "# user top\r\n")
    _devenv(home, profile, store)
    _w11(home, "Install", profile)
    assert _w11(home, "Uninstall", profile).returncode == 0
    text = _text(profile)
    assert DEV_BEGIN in text and W11_BEGIN not in text and "# user top" in text
    _w11(home, "Install", profile)
    windows_install.uninstall(ROOT, home, profile_path=profile, python_exe=sys.executable, user_path_store=store)
    text = _text(profile)
    assert DEV_BEGIN not in text and W11_BEGIN in text and "# user top" in text
    assert store.get()[0] is None
    assert not list((home / ".local").rglob("*.cmd"))


def test_malformed_blocks_are_refused_without_modification(lab):
    home, profile, store = lab
    _write(profile, f"# user\r\n{DEV_BEGIN}\r\n# stale\r\n{DEV_END}\r\n")
    before = _digest(profile)
    with pytest.raises(Exception, match="differs or is malformed"):
        _devenv(home, profile, store)
    assert _digest(profile) == before and store.get()[0] is None
    _write(profile, f"# user\r\n{W11_BEGIN}\r\n# broken, no end\r\n")
    before = _digest(profile)
    result = _w11(home, "Install", profile)
    assert result.returncode != 0 and "malformed" in (result.stderr + result.stdout).lower()
    assert _digest(profile) == before


def test_legacy_unmarked_w11_bootstrap_is_migrated_without_losing_devenv_block(lab):
    home, profile, store = lab
    assert _w11(home, "Install", profile).returncode == 0
    lines = _text(profile).splitlines()
    # The pre-marker durable bootstrap is the exact same body without the begin/end markers.
    legacy = [line for line in lines if line not in (W11_BEGIN, W11_END)]
    profile.write_bytes(("\r\n".join(legacy) + "\r\n").encode("utf-8"))
    assert _devenv(home, profile, store) == 0
    result = _w11(home, "Install", profile)
    assert result.returncode == 0, result.stderr + result.stdout
    text = _text(profile)
    assert text.count(DEV_BEGIN) == 1 and text.count(DEV_END) == 1
    assert text.count(W11_BEGIN) == 1 and text.count(W11_END) == 1
    assert text.count("# W11-POWERSHELL DURABLE BOOTSTRAP PROFILE v1") == 1


def test_ambiguous_legacy_bootstrap_is_refused_without_modification(lab):
    home, profile, store = lab
    _write(profile, "# W11-POWERSHELL DURABLE BOOTSTRAP PROFILE v1\r\n# legacy body\r\n")
    before = _digest(profile)
    result = _w11(home, "Install", profile)
    assert result.returncode != 0 and "refusing" in (result.stderr + result.stdout).lower()
    assert _digest(profile) == before
    assert _devenv(home, profile, store) == 0  # DevEnv still appends; it does not own legacy W11 content
    assert _text(profile).startswith("# W11-POWERSHELL DURABLE BOOTSTRAP PROFILE v1")


def test_both_installers_resolve_the_same_default_profile_for_a_fixture_home(lab):
    home, _, _ = lab
    docs_profile = home / "Documents" / "PowerShell" / "Microsoft.PowerShell_profile.ps1"
    assert windows_install.default_profile_path(home) == docs_profile  # never the live Documents
    result = _pwsh(home, "-File", str(W11_INSTALLER), "-Action", "Install", "-Apply", "-RepoRoot", str(W11),
                   "-BackupDir", str(home / "w11-backups"))
    assert result.returncode == 0, result.stderr + result.stdout
    assert docs_profile.is_file() and W11_BEGIN in _text(docs_profile)


def test_noprofile_session_discovers_launchers_via_persisted_user_path(lab):
    home, profile, store = lab
    assert _devenv(home, profile, store) == 0
    # A fresh session's PATH is system PATH + persisted User PATH; .local\bin is not otherwise present.
    persisted = store.get()[0]
    # External launcher discovery only: PowerShell's native alias precedence (gcb/scb) is a
    # profile concern and cannot apply under -NoProfile, so the Application lookup is explicit.
    script = (
        "foreach ($c in 'c2c','rwc','gcb','scb','otc','zip-for-llms') { "
        "$m = Get-Command $c -CommandType Application -ErrorAction Stop | Select-Object -First 1; "
        "if (-not $m.Source.StartsWith((Join-Path $HOME '.local\\bin'), 'OrdinalIgnoreCase')) { throw $m.Source } }"
    )
    ok = _pwsh(home, "-Command", script, extra_path=persisted)
    assert ok.returncode == 0, ok.stderr + ok.stdout
    bare = _pwsh(home, "-Command", "Get-Command zip-for-llms -ErrorAction Stop")
    assert bare.returncode != 0  # control: without persisted PATH the launcher is not discoverable


def _alias_probe(home, profile, extra_path, preface=""):
    script = (
        f"{preface}. '{profile}'; "
        "foreach ($c in 'gcb','scb') { $x = Get-Command $c | Select-Object -First 1; "
        "\"$c=$($x.CommandType):$($x.Definition)\" }"
    )
    result = _pwsh(home, "-Command", script, extra_path=extra_path)
    assert result.returncode == 0, result.stderr + result.stdout
    return dict(line.split("=", 1) for line in result.stdout.split() if "=" in line)


def test_clipboard_aliases_follow_launcher_resolution_in_either_profile_order(lab):
    home, profile, store = lab
    # Native fallback preserved when no launchers are installed.
    bare = home / "bare.ps1"
    bare.write_text(Path(ROOT / "config" / "windows-lite" / "profile.ps1").read_text(encoding="utf-8"), encoding="utf-8")
    assert _alias_probe(home, bare, "")["gcb"].startswith("Alias:")
    assert _devenv(home, profile, store) == 0
    assert _w11(home, "Install", profile).returncode == 0
    persisted = store.get()[0]
    # DevEnv block alone, resolved purely via persisted PATH (profile adds nothing it did not already have).
    resolved = _alias_probe(home, home / ".local" / "share" / "dev-environment" / "windows-lite" / "config" / "profile.ps1", persisted)
    assert resolved["gcb"].startswith("Application:") and resolved["scb"].startswith("Application:")
    # A user-defined alias survives.
    custom = _alias_probe(home, home / ".local" / "share" / "dev-environment" / "windows-lite" / "config" / "profile.ps1",
                          persisted, preface="Remove-Item Alias:gcb -Force; Set-Alias gcb Write-Output; ")
    assert custom["gcb"].startswith("Alias:") and "Write-Output" in custom["gcb"]


# One preexisting entry is the shape of a clean Windows account (only WindowsApps); it once hid an
# acceptance-script bug where a one-element expected PATH collapsed to a string and compared by character.
@pytest.mark.parametrize("preexisting", [[r"C:\preexisting1", r"C:\preexisting2"], [r"C:\preexisting1"]], ids=["two-others", "one-other"])
@pytest.mark.parametrize("entry_initially_present", [False, True], ids=["entry-absent", "entry-unmanaged-present"])
def test_cli_install_and_shared_acceptance_script_end_to_end(lab, entry_initially_present, preexisting):
    """Actual `tools/install.py --execute` path plus the exact script the manifests run."""
    home, _, store = lab
    env = _env(home, extra_path=str(Path(sys.executable).parent))
    env["DEVENV_TEST_USER_ENV_STORE"] = str(store.path)
    entry = str(home / ".local" / "bin")
    initial = ";".join(preexisting[:1] + ([entry] if entry_initially_present else []) + preexisting[1:])
    store.set(initial)
    script = str(ROOT / "tools" / "windows_acceptance.ps1")
    expect = "Unmanaged" if entry_initially_present else "Owned"
    wrong = "Owned" if entry_initially_present else "Unmanaged"

    def run(*cmd, **extra):
        return subprocess.run(list(cmd), env={**env, **extra}, cwd=ROOT, capture_output=True, text=True, check=False)

    def check(name, *extra):
        return run(PWSH, "-NoProfile", "-File", script, "-Check", name, *extra)

    for _ in range(2):  # install, then repeated install
        install = run(sys.executable, "tools/install.py", "--platform", "windows", "--profile", "lite", "--execute")
        assert install.returncode == 0, install.stderr + install.stdout
        for extra in ((), ("-Expect", expect)):
            persisted = check("Persisted", *extra)
            assert persisted.returncode == 0, persisted.stderr + persisted.stdout
    after_install = store.get()[0]
    assert after_install.lower().count(entry.lower()) == 1
    assert after_install == initial if entry_initially_present else after_install == initial + ";" + entry
    # The ownership assertion is real: the wrong expectation must fail, not be skipped.
    assert check("Persisted", "-Expect", wrong).returncode != 0

    nop = check("NoProfile")
    assert nop.returncode == 0, nop.stderr + nop.stdout
    profile_ps1 = home / ".local" / "share" / "dev-environment" / "windows-lite" / "config" / "profile.ps1"
    prof = run(PWSH, "-NoProfile", "-Command", f". '{profile_ps1}'; & '{script}' -Check Profile")
    assert prof.returncode == 0, prof.stderr + prof.stdout
    func = run(PWSH, "-NoProfile", "-Command", f"$env:PATH='{home / '.local' / 'bin'};' + $env:PATH; & '{script}' -Check Functional")
    assert func.returncode == 0, func.stderr + func.stdout

    assert check("Rollback", "-Expect", wrong).returncode != 0
    assert store.get()[0] == after_install  # a failed expectation must not have rolled anything back
    rollback = check("Rollback", "-Expect", expect)
    assert rollback.returncode == 0, rollback.stderr + rollback.stdout
    # Unmanaged entry survives in its original position; an owned entry is removed.
    assert store.get()[0] == initial
    assert not (home / ".local" / "state" / "dev-environment" / "user-path-state.json").exists()
    assert not list((home / ".local" / "bin").glob("*.cmd"))
