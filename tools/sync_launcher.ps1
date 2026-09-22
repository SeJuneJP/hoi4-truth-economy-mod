param(
    [string]$UserDir = "$env:USERPROFILE/Documents/Paradox Interactive/Hearts of Iron IV",
    [switch]$Portable
)

$ErrorActionPreference = 'Stop'
$source = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$launcherMod = Join-Path $UserDir 'mod/Africa colonize.mod'
New-Item -ItemType Directory -Force -Path (Split-Path $launcherMod) | Out-Null

$descriptor = [IO.File]::ReadAllText((Join-Path $source 'descriptor.mod'), [Text.Encoding]::UTF8)
$path = if ($Portable) { 'mod/Africa colonize' } else { $source.Replace('\', '/') }
$descriptor = ($descriptor -replace '(?m)^\s*path\s*=.*\r?\n?', '').TrimEnd() + "`r`npath=`"$path`"`r`n"
[IO.File]::WriteAllText($launcherMod, $descriptor, [Text.UTF8Encoding]::new($false))

if ($Portable) {
    Write-Host "Launcher descriptor points to portable runtime: $path"
    Write-Host "Use tools/runtime_package.py --sync-userdir to install that runtime."
} else {
    Write-Host "Launcher descriptor points to development source: $path"
}
Write-Host "Launcher descriptor: $launcherMod"
