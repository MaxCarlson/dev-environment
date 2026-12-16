$__devEnvBin = Join-Path $HOME '.local\bin'
if (Test-Path -LiteralPath $__devEnvBin -PathType Container) {
    $__pathParts = @($env:PATH -split ';' | Where-Object { $_ })
    if (-not ($__pathParts | Where-Object { [StringComparer]::OrdinalIgnoreCase.Equals($_.TrimEnd('\', '/'), $__devEnvBin) })) {
        $env:PATH = "$__devEnvBin;$env:PATH"
    }
}
# Clipboard command ownership (same rule as W11-powershell CustomProfile.ps1, so either managed
# profile may load first): drop the built-in gcb/scb aliases only while they still point at
# Get-Clipboard/Set-Clipboard AND a launcher actually resolves. User-defined aliases and the
# native fallback on a host without launchers are preserved.
foreach ($__clip in @{ gcb = 'Get-Clipboard'; scb = 'Set-Clipboard' }.GetEnumerator()) {
    $__alias = Get-Alias -Name $__clip.Key -ErrorAction SilentlyContinue
    if ($__alias -and [StringComparer]::OrdinalIgnoreCase.Equals([string]$__alias.Definition, $__clip.Value)) {
        $__launcher = Get-Command -Name $__clip.Key -CommandType Application, ExternalScript -ErrorAction SilentlyContinue |
            Where-Object { -not $_.Source -or (Test-Path -LiteralPath $_.Source -PathType Leaf) } |
            Select-Object -First 1
        if ($__launcher) { Remove-Item -Path "Alias:$($__clip.Key)" -Force -ErrorAction SilentlyContinue }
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
Remove-Variable -Name __devEnvBin, __pathParts, __clip, __alias, __launcher, __devEnvModules, __modParts -ErrorAction SilentlyContinue
