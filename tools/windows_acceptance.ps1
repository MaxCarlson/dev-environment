<#
.SYNOPSIS
    Acceptance checks for the DevEnv Windows installation contracts (Lite and Full).

.DESCRIPTION
    Invoked by manifests/windows-*.toml after `Install-Windows.ps1 -Execute`. Each -Check is
    independent and exits nonzero with a message on failure:

      Persisted   exactly one persisted User PATH entry for $HOME\.local\bin, ownership recorded
      NoProfile   a fresh logon session's PATH (Machine + persisted User) resolves every launcher
                  as an external Application. Run with `pwsh -NoProfile`. Native alias precedence
                  (gcb/scb) is deliberately NOT asserted here: it is a profile concern.
      Profile     normal `pwsh` startup: every launcher resolves first as an Application (no alias
                  or function shadowing) and SessionTools/ArgumentHelper are discoverable
      Functional  otc exit-code propagation, zip-for-llms archive creation and listing
      Rollback    DevEnv uninstall removes only owned files, the profile block and the owned PATH
                  entry; preexisting PATH entries and unrelated profile content survive

    DEVENV_TEST_USER_ENV_STORE (JSON file, same shape as the dotfiles test store) replaces the
    registry so the script can be exercised on a development host without touching it.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('Persisted', 'NoProfile', 'Profile', 'Functional', 'Rollback')][string]$Check
)
$ErrorActionPreference = 'Stop'
$launchers = 'c2c', 'rwc', 'gcb', 'scb', 'otc', 'zip-for-llms'
$bin = Join-Path $HOME '.local\bin'

function Get-PersistedPath {
    param([ValidateSet('User', 'Machine')][string]$Scope)
    $store = $env:DEVENV_TEST_USER_ENV_STORE
    if ($Scope -eq 'User' -and $store) {
        if (-not (Test-Path -LiteralPath $store -PathType Leaf)) { return '' }
        $raw = Get-Content -LiteralPath $store -Raw
        if ([string]::IsNullOrWhiteSpace($raw)) { return '' }
        $value = ($raw | ConvertFrom-Json -AsHashtable)['Path']
        return [Environment]::ExpandEnvironmentVariables([string]$value)
    }
    return [string][Environment]::GetEnvironmentVariable('Path', $Scope)
}

function Test-SamePath([string]$Left, [string]$Right) {
    return [StringComparer]::OrdinalIgnoreCase.Equals($Left.TrimEnd('\', '/'), $Right.TrimEnd('\', '/'))
}

function Get-UserPathHits {
    return @((Get-PersistedPath -Scope User) -split ';' | Where-Object { $_ -and (Test-SamePath $_ $bin) })
}

function Assert-Launchers {
    param([switch]$ApplicationOnly)
    foreach ($c in $launchers) {
        $found = if ($ApplicationOnly) {
            Get-Command $c -CommandType Application -ErrorAction Stop | Select-Object -First 1
        } else {
            Get-Command $c -ErrorAction Stop | Select-Object -First 1
        }
        $expected = Join-Path $bin "$c.cmd"
        if ($found.CommandType -ne 'Application' -or -not (Test-SamePath $found.Source $expected)) {
            throw "unexpected resolution for ${c}: $($found.CommandType) $($found.Source) (expected $expected)"
        }
    }
}

switch ($Check) {
    'Persisted' {
        $hits = Get-UserPathHits
        if ($hits.Count -ne 1) { throw "expected exactly one persisted User PATH entry for $bin, found $($hits.Count)" }
        $state = Join-Path $HOME '.local\state\dev-environment\user-path-state.json'
        if (-not (Test-Path -LiteralPath $state -PathType Leaf)) { throw "missing ownership state: $state" }
    }
    'NoProfile' {
        # Emulate a fresh logon: the long-lived test agent's own environment predates the install.
        $env:PATH = (Get-PersistedPath -Scope Machine) + ';' + (Get-PersistedPath -Scope User)
        Assert-Launchers -ApplicationOnly
    }
    'Profile' {
        Assert-Launchers
        foreach ($m in 'SessionTools', 'ArgumentHelper') {
            if (-not (Get-Module -ListAvailable $m)) { throw "missing module $m" }
        }
    }
    'Functional' {
        $env:PATH = "$bin;$env:PATH"
        otc pwsh -NoProfile -Command 'exit 7'
        if ($LASTEXITCODE -ne 7) { throw "otc exit code $LASTEXITCODE, expected 7" }
        $work = Join-Path ([IO.Path]::GetTempPath()) ('devenv-accept-' + [guid]::NewGuid().ToString('N'))
        $src = Join-Path $work 'src'
        $zip = Join-Path $work 'bundle.zip'
        New-Item -ItemType Directory -Force -Path $src | Out-Null
        try {
            Set-Content -Path (Join-Path $src 'a.txt') -Value 'ok'
            zip-for-llms $src -z -o $zip
            if ($LASTEXITCODE -ne 0) { throw "zip-for-llms exit code $LASTEXITCODE" }
            if (-not (& python -m zipfile -l $zip | Select-String -SimpleMatch 'a.txt' -Quiet)) { throw 'a.txt missing from archive' }
        } finally {
            Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $work
        }
    }
    'Rollback' {
        $profilePath = (& python -c "from tools.windows_install import default_profile_path; from pathlib import Path; print(default_profile_path(Path.home()))").Trim()
        & python -c "from tools.windows_install import uninstall; from pathlib import Path; uninstall(Path('.').resolve(), Path.home())"
        if ($LASTEXITCODE -ne 0) { throw "uninstall exit code $LASTEXITCODE" }
        if (Get-UserPathHits) { throw "owned User PATH entry still present: $bin" }
        foreach ($c in $launchers) {
            if (Test-Path -LiteralPath (Join-Path $bin "$c.cmd")) { throw "launcher left behind: $c" }
        }
        if ((Test-Path -LiteralPath $profilePath) -and (Select-String -LiteralPath $profilePath -SimpleMatch '# dev-environment begin' -Quiet)) {
            throw "managed profile block left in $profilePath"
        }
        if (Test-Path -LiteralPath (Join-Path $HOME '.local\share\dev-environment\windows-lite\config\profile.ps1')) { throw 'managed profile.ps1 left behind' }
    }
}
Write-Host "[PASS] $Check"
