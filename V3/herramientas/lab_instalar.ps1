<#
.SYNOPSIS
  Instala el laboratorio TSW6Lab (V3) en el juego y cambia mods.txt entre laboratorio y V2 (H.11).

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File V3\herramientas\lab_instalar.ps1            # modo lab
  powershell -ExecutionPolicy Bypass -File V3\herramientas\lab_instalar.ps1 -Modo v2   # vuelve a V2

.NOTES
  -Modo lab : copia el lab, TSW6Lab : 1, TelemetryProbeMod : 0, ApiExplorerMod : 0
  -Modo v2  : no copia nada,  TSW6Lab : 0, TelemetryProbeMod : 1
  Antes de tocar mods.txt guarda una copia en mods.txt.bak. Con el juego abierto, los cambios de
  mods.txt se aplican al reiniciarlo.
#>
param(
    [ValidateSet('lab', 'v2')] [string] $Modo = 'lab',
    [string] $Juego = 'C:\Program Files (x86)\Steam\steamapps\common\Train Sim World 6'
)
$ErrorActionPreference = 'Stop'

$V3 = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$Mods = Join-Path $Juego 'WindowsNoEditor\TS2Prototype\Binaries\Win64\Mods'
$ModsTxt = Join-Path $Mods 'mods.txt'
if (-not (Test-Path $ModsTxt)) { throw "No encuentro $ModsTxt. Pasa la ruta del juego con -Juego." }

function Set-ModLinea([string[]] $lineas, [string] $mod, [int] $valor) {
    $patron = '^\s*' + [regex]::Escape($mod) + '\s*:\s*\d+\s*$'
    $hecho = $false
    $out = foreach ($l in $lineas) {
        if ($l -match $patron) { "$mod : $valor"; $hecho = $true } else { $l }
    }
    if (-not $hecho) { $out = @($out) + "$mod : $valor" }
    return , $out
}

if ($Modo -eq 'lab') {
    $destino = Join-Path $Mods 'TSW6Lab\Scripts'
    New-Item -ItemType Directory -Force $destino | Out-Null
    Get-ChildItem $destino -Filter *.lua | Remove-Item -Force
    Copy-Item (Join-Path $V3 'mods\shared\*.lua') $destino
    Copy-Item (Join-Path $V3 'mods\TSW6Lab\Scripts\*.lua') $destino
    $n = (Get-ChildItem $destino -Filter *.lua).Count
    Write-Host "Copiados $n ficheros Lua a $destino"

    $docs = Join-Path $env:USERPROFILE 'Documents\TSW6'
    New-Item -ItemType Directory -Force $docs | Out-Null
    [IO.File]::WriteAllText((Join-Path $docs 'v3_root.txt'), $V3 + "`r`n", (New-Object Text.UTF8Encoding($false)))
    Write-Host "Puntero: $docs\v3_root.txt -> $V3"
}

Copy-Item $ModsTxt "$ModsTxt.bak" -Force
$texto = [IO.File]::ReadAllText($ModsTxt)
$lineas = $texto -split "`r?`n"
if ($lineas.Count -gt 0 -and $lineas[-1] -eq '') { $lineas = $lineas[0..($lineas.Count - 2)] }

if ($Modo -eq 'lab') {
    $lineas = Set-ModLinea $lineas 'TSW6Lab' 1
    $lineas = Set-ModLinea $lineas 'TelemetryProbeMod' 0
    $lineas = Set-ModLinea $lineas 'ApiExplorerMod' 0
} else {
    $lineas = Set-ModLinea $lineas 'TSW6Lab' 0
    $lineas = Set-ModLinea $lineas 'TelemetryProbeMod' 1
}
[IO.File]::WriteAllText($ModsTxt, ($lineas -join "`r`n") + "`r`n", (New-Object Text.UTF8Encoding($true)))

Write-Host "mods.txt en modo $Modo (copia en mods.txt.bak):"
Get-Content $ModsTxt | Where-Object { $_ -match 'TSW6Lab|TelemetryProbeMod|ApiExplorerMod|Keybinds' } | ForEach-Object { "  $_" }
