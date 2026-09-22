param(
    [string]$UserDir = "$env:USERPROFILE/Documents/Paradox Interactive/Hearts of Iron IV"
)

$ErrorActionPreference = 'Stop'
$source = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$target = Join-Path $UserDir 'mod/Africa colonize'
$launcherMod = Join-Path $UserDir 'mod/Africa colonize.mod'
$directories = @('common', 'events', 'history', 'localisation', 'map', 'interface', 'gfx')

New-Item -ItemType Directory -Force -Path $target | Out-Null
foreach ($directory in $directories) {
    Copy-Item -Path (Join-Path $source $directory) -Destination $target -Recurse -Force
}
Copy-Item -LiteralPath (Join-Path $source 'descriptor.mod') -Destination (Join-Path $target 'descriptor.mod') -Force

$descriptor = [IO.File]::ReadAllText((Join-Path $source 'descriptor.mod'), [Text.Encoding]::UTF8)
$descriptor = ($descriptor -replace '(?m)^\s*path\s*=.*\r?\n?', '').TrimEnd() + "`r`npath=`"mod/Africa colonize`"`r`n"
[IO.File]::WriteAllText($launcherMod, $descriptor, [Text.UTF8Encoding]::new($false))

Write-Host "Synced launcher mod: $target"
Write-Host "Launcher descriptor: $launcherMod"
