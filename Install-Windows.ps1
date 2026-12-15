[CmdletBinding()]
param(
    [Alias('p')][ValidateSet('Lite', 'Full', 'Custom')][string]$Profile = 'Lite',
    [Alias('i')][string]$Include,
    [Alias('e')][string]$Exclude,
    [Alias('x')][switch]$Execute,
    [Alias('l')][switch]$List,
    [Alias('v')][switch]$VerboseOutput,
    [string]$Wheelhouse
)
$arguments = @((Join-Path $PSScriptRoot 'tools/install.py'), '--platform', 'windows', '--profile', $Profile)
if ($Include) { $arguments += @('--include', $Include) }
if ($Exclude) { $arguments += @('--exclude', $Exclude) }
if ($Execute) { $arguments += '--execute' }
if ($List) { $arguments += '--list' }
if ($VerboseOutput) { $arguments += '--verbose' }
if ($Wheelhouse) { $arguments += @('--wheelhouse', $Wheelhouse) }
& python @arguments
exit $LASTEXITCODE
