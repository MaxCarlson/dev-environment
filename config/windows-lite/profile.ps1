$__devEnvBin = Join-Path $HOME '.local\bin'
if (Test-Path -LiteralPath $__devEnvBin -PathType Container) {
    Remove-Item -Path Alias:gcb, Alias:scb -Force -ErrorAction SilentlyContinue
    $__pathParts = @($env:PATH -split ';' | Where-Object { $_ })
    if (-not ($__pathParts | Where-Object { [StringComparer]::OrdinalIgnoreCase.Equals($_, $__devEnvBin) })) {
        $env:PATH = "$__devEnvBin;$env:PATH"
    }
}
$__devEnvModules = Join-Path $HOME '.local\share\dev-environment\windows-lite\modules'
if (Test-Path -LiteralPath $__devEnvModules -PathType Container) {
    $__modParts = @($env:PSModulePath -split ';' | Where-Object { $_ })
    if (-not ($__modParts | Where-Object { [StringComparer]::OrdinalIgnoreCase.Equals($_, $__devEnvModules) })) {
        $env:PSModulePath = "$__devEnvModules;$env:PSModulePath"
    }
}
if (Get-Command zoxide -ErrorAction SilentlyContinue) {
    Invoke-Expression (& { (zoxide init powershell | Out-String) })
}
Remove-Variable -Name __devEnvBin, __pathParts, __devEnvModules, __modParts -ErrorAction SilentlyContinue
