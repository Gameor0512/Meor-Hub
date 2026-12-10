# Power Meor · lanzador de escritorio
#
# Abre la plataforma en su propia ventana (modo app de Microsoft Edge).
# Si la dirección es local y la plataforma no responde, arranca Docker Desktop
# y los servicios con docker compose antes de abrirla.
#
# Cuando la plataforma viva en los servidores de MEOR, cambie $Url por la
# dirección interna (por ejemplo https://powermeor.meor.local) y el lanzador
# solo abrirá la ventana.

$ErrorActionPreference = "Stop"
$Url = "http://127.0.0.1:5173"
$Health = "http://127.0.0.1:8000/api/health"
$ProjectDir = Split-Path -Parent $PSScriptRoot
$TimeoutSeconds = 240

Add-Type -AssemblyName System.Windows.Forms

function Test-Url([string]$u) {
    try {
        $r = Invoke-WebRequest -Uri $u -UseBasicParsing -TimeoutSec 3
        return $r.StatusCode -eq 200
    } catch { return $false }
}

function Show-Error([string]$msg) {
    [System.Windows.Forms.MessageBox]::Show($msg, "Power Meor", "OK", "Error") | Out-Null
}

function Find-Edge {
    $candidates = @(
        "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe",
        "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe"
    )
    foreach ($c in $candidates) { if (Test-Path $c) { return $c } }
    return $null
}

$isLocal = $Url -match "^https?://(127\.0\.0\.1|localhost)"

if ($isLocal -and -not (Test-Url $Health)) {
    # 1. Docker Desktop
    $dockerOk = $false
    try { docker info --format "{{.ServerVersion}}" *> $null; $dockerOk = ($LASTEXITCODE -eq 0) } catch { $dockerOk = $false }
    if (-not $dockerOk) {
        $dd = "$env:ProgramFiles\Docker\Docker\Docker Desktop.exe"
        if (-not (Test-Path $dd)) { Show-Error "No se encontró Docker Desktop. Instálelo o pida apoyo a TI."; exit 1 }
        Start-Process $dd
        $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
        do {
            Start-Sleep -Seconds 3
            try { docker info --format "{{.ServerVersion}}" *> $null; $dockerOk = ($LASTEXITCODE -eq 0) } catch { $dockerOk = $false }
        } until ($dockerOk -or (Get-Date) -gt $deadline)
        if (-not $dockerOk) { Show-Error "Docker Desktop no terminó de iniciar. Intente de nuevo en un momento."; exit 1 }
    }

    # 2. Servicios de la plataforma
    Push-Location $ProjectDir
    try { docker compose up -d *> $null } finally { Pop-Location }

    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while (-not (Test-Url $Health)) {
        if ((Get-Date) -gt $deadline) { Show-Error "La plataforma no respondió a tiempo. Revise Docker Desktop o pida apoyo a TI."; exit 1 }
        Start-Sleep -Seconds 3
    }
    # El frontend puede tardar unos segundos más que la API.
    $deadline = (Get-Date).AddSeconds(90)
    while (-not (Test-Url $Url) -and (Get-Date) -lt $deadline) { Start-Sleep -Seconds 2 }
}

$edge = Find-Edge
if ($edge) {
    Start-Process $edge -ArgumentList "--app=$Url"
} else {
    Start-Process $Url
}
