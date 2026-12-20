<#
.SYNOPSIS
  Instala los mods de V3 en el juego (laboratorio TSW6Lab o puente TSW6Bridge) y cambia mods.txt
  entre ellos y V2 (H.11). Solo uno activo a la vez.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File V3\herramientas\lab_instalar.ps1               # modo lab
  powershell -ExecutionPolicy Bypass -File V3\herramientas\lab_instalar.ps1 -Modo puente  # mod M2
  powershell -ExecutionPolicy Bypass -File V3\herramientas\lab_instalar.ps1 -Modo v2      # vuelve a V2

.NOTES
  -Modo lab    : copia el lab,    TSW6Lab : 1, TSW6Bridge : 0, TelemetryProbeMod : 0, ApiExplorerMod : 0
  -Modo puente : copia el puente, TSW6Lab : 0, TSW6Bridge : 1, TelemetryProbeMod : 0, ApiExplorerMod : 0
  -Modo v2     : no copia nada,   TSW6Lab : 0, TSW6Bridge : 0, TelemetryProbeMod : 1
  El puente lleva, además de lo suyo, shared\ y los módulos del lab que lee (ue, lectura, valor,
  pasos, catalogo, ganchos y su config), todo en una carpeta.
  Antes de tocar mods.txt guarda una copia en mods.txt.bak. Con el juego abierto, los cambios de
  mods.txt se aplican al reiniciarlo.
  Carpeta de mods: Win64\ue4ss\Mods con UE4SS v4 y Win64\Mods con v3; se elige por dónde está
  UE4SS.dll. -Mods <carpeta> la fija a mano.
#>
param(
    [ValidateSet('lab', 'puente', 'v2')] [string] $Modo = 'lab',
    [string] $Juego = 'C:\Program Files (x86)\Steam\steamapps\common\Train Sim World 6',
    [string] $Mods = ''
)
$ErrorActionPreference = 'Stop'

$V3 = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path

# Carpeta Mods según dónde esté UE4SS.dll: v4 la pone en Win64\ue4ss\ (mods en ue4ss\Mods);
# v3 la tiene en Win64\ (mods en Win64\Mods). Sin dll, vale la única carpeta que tenga mods.txt.
function Find-CarpetaMods([string] $win64) {
    $v4 = Join-Path $win64 'ue4ss'
    if (Test-Path (Join-Path $v4 'UE4SS.dll')) { return Join-Path $v4 'Mods' }
    if (Test-Path (Join-Path $win64 'UE4SS.dll')) { return Join-Path $win64 'Mods' }
    $con = @(@((Join-Path $v4 'Mods'), (Join-Path $win64 'Mods')) |
             Where-Object { Test-Path (Join-Path $_ 'mods.txt') })
    if ($con.Count -eq 1) { return $con[0] }
    if ($con.Count -gt 1) { throw "Hay mods.txt en $($con -join ' y ') y no encuentro UE4SS.dll para elegir. Pasa -Mods." }
    throw "No encuentro UE4SS en $win64 (ni ue4ss\Mods ni Mods con mods.txt). Pasa la ruta del juego con -Juego o la carpeta con -Mods."
}

if (-not $Mods) { $Mods = Find-CarpetaMods (Join-Path $Juego 'WindowsNoEditor\TS2Prototype\Binaries\Win64') }
$ModsTxt = Join-Path $Mods 'mods.txt'
if (-not (Test-Path $ModsTxt)) { throw "No encuentro $ModsTxt. Pasa la ruta del juego con -Juego o la carpeta con -Mods." }
Write-Host "Carpeta de mods: $Mods"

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

if ($Modo -eq 'puente') {
    $destino = Join-Path $Mods 'TSW6Bridge\Scripts'
    New-Item -ItemType Directory -Force $destino | Out-Null
    Get-ChildItem $destino -Filter *.lua | Remove-Item -Force
    Copy-Item (Join-Path $V3 'mods\shared\*.lua') $destino
    foreach ($m in @('ue', 'lectura', 'valor', 'pasos', 'catalogo', 'config', 'ganchos')) {
        Copy-Item (Join-Path $V3 "mods\TSW6Lab\Scripts\$m.lua") $destino
    }
    Copy-Item (Join-Path $V3 'mods\TSW6Bridge\Scripts\*.lua') $destino
    $n = (Get-ChildItem $destino -Filter *.lua).Count
    Write-Host "Copiados $n ficheros Lua a $destino"
    Write-Host "Puente: $env:TEMP\TSW6BridgeV3 (prueba de humo: python -m autopiloto.herramientas.humo_puente)"
}

Copy-Item $ModsTxt "$ModsTxt.bak" -Force
$texto = [IO.File]::ReadAllText($ModsTxt)
$lineas = $texto -split "`r?`n"
if ($lineas.Count -gt 0 -and $lineas[-1] -eq '') { $lineas = $lineas[0..($lineas.Count - 2)] }

$activos = @{
    'lab'    = @{ TSW6Lab = 1; TSW6Bridge = 0; TelemetryProbeMod = 0; ApiExplorerMod = 0 }
    'puente' = @{ TSW6Lab = 0; TSW6Bridge = 1; TelemetryProbeMod = 0; ApiExplorerMod = 0 }
    'v2'     = @{ TSW6Lab = 0; TSW6Bridge = 0; TelemetryProbeMod = 1 }
}[$Modo]
foreach ($mod in $activos.Keys) { $lineas = Set-ModLinea $lineas $mod $activos[$mod] }
[IO.File]::WriteAllText($ModsTxt, ($lineas -join "`r`n") + "`r`n", (New-Object Text.UTF8Encoding($true)))

Write-Host "mods.txt en modo $Modo (copia en mods.txt.bak):"
Get-Content $ModsTxt | Where-Object { $_ -match 'TSW6Lab|TSW6Bridge|TelemetryProbeMod|ApiExplorerMod|Keybinds' } | ForEach-Object { "  $_" }
