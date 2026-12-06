<#
.SYNOPSIS
  Arranca el agente de V3 y su panel en la pantalla de 1080p (lo llama V3\iniciar_v3.bat).
.NOTES
  -Modo mandar : V3 manda el freno (F8 suelta; otra F8, vuelve a mandar). -Modo mirar : solo mira.
  Consola a la izquierda y panel (Chrome, con perfil propio) a la derecha. Sin pantalla de
  1920x1080, usa la principal. No instala el mod: eso es lab_instalar.ps1 -Modo puente.
#>
param([ValidateSet('mandar', 'mirar')] [string] $Modo = 'mandar')
$ErrorActionPreference = 'Stop'
$V3 = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$Url = 'http://localhost:8765/'
$AnchoConsola = 640

Add-Type -Namespace Win -Name Api -MemberDefinition @"
[DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
[DllImport("kernel32.dll")] public static extern IntPtr GetConsoleWindow();
[DllImport("user32.dll")] public static extern bool MoveWindow(IntPtr h, int x, int y, int w, int a, bool r);
"@
[void][Win.Api]::SetProcessDPIAware()
Add-Type -AssemblyName System.Windows.Forms
$pantallas = [System.Windows.Forms.Screen]::AllScreens
$p = $pantallas | Where-Object { $_.Bounds.Width -eq 1920 -and $_.Bounds.Height -eq 1080 } | Select-Object -First 1
if (-not $p) {
    Write-Host 'AVISO: no hay pantalla de 1920x1080; uso la principal.'
    $p = [System.Windows.Forms.Screen]::PrimaryScreen
}
$z = $p.WorkingArea
$Host.UI.RawUI.WindowTitle = "Autopiloto V3 ($Modo)"
Start-Sleep -Milliseconds 700   # conhost coloca la ventana al crearla; si no se espera, la descoloca
[void][Win.Api]::MoveWindow([Win.Api]::GetConsoleWindow(), $z.X, $z.Y, $AnchoConsola, $z.Height, $true)
[void][Win.Api]::MoveWindow([Win.Api]::GetConsoleWindow(), $z.X, $z.Y, $AnchoConsola, $z.Height, $true)   # otra vez: al cambiar de pantalla o de alto se mueve

# Dos agentes a la vez se pelearían por la palanca.
if (Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue) {
    Write-Host 'Ya hay un agente (o la demo del panel) en marcha: ciérralo antes con Ctrl+C.'
    return
}

$chrome = @("$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
            "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe") |
          Where-Object { Test-Path $_ } | Select-Object -First 1
$opciones = @("--app=$Url", "--user-data-dir=`"$env:LOCALAPPDATA\TSW6V3\chrome`"", '--no-first-run',
              '--no-default-browser-check', "--window-position=$($z.X + $AnchoConsola),$($z.Y)",
              "--window-size=$($z.Width - $AnchoConsola),$($z.Height)")
# En segundo plano: espera a que el agente sirva el panel y lo abre.
[void](Start-Job -ArgumentList $Url, $chrome, $opciones, ($z.X + $AnchoConsola), $z.Y, ($z.Width - $AnchoConsola), $z.Height {
    param($url, $chrome, $opciones, $x, $y, $ancho, $alto)
    for ($i = 0; $i -lt 40; $i++) {
        if (Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue) { break }
        Start-Sleep -Milliseconds 500
    }
    if (-not $chrome) { Start-Process $url; return }
    Start-Process $chrome $opciones
    # Chrome la abre maximizada y tapa la consola: se restaura y se coloca.
    Add-Type -Namespace Win -Name Panel -MemberDefinition @"
[DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
[DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern IntPtr FindWindow(string c, string t);
[DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int n);
[DllImport("user32.dll")] public static extern bool MoveWindow(IntPtr h, int x, int y, int w, int a, bool r);
"@
    [void][Win.Panel]::SetProcessDPIAware()
    for ($i = 0; $i -lt 40; $i++) {
        $h = [Win.Panel]::FindWindow('Chrome_WidgetWin_1', 'V3 · panel')
        if ($h -ne [IntPtr]::Zero) {
            Start-Sleep -Milliseconds 300
            [void][Win.Panel]::ShowWindow($h, 1)
            [void][Win.Panel]::MoveWindow($h, $x, $y, $ancho, $alto, $true)
            break
        }
        Start-Sleep -Milliseconds 250
    }
})

Set-Location $V3
$extra = @(); if ($Modo -eq 'mandar') { $extra = @('--mandar') }
& "$V3\.venv\Scripts\python.exe" -m autopiloto.agente @extra
Write-Host 'El agente ha terminado. Puedes cerrar esta ventana.'