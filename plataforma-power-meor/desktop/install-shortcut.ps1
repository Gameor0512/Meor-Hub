# Crea los accesos directos «Power Meor» en el Escritorio y en el menú Inicio.
# Uso: powershell -ExecutionPolicy Bypass -File desktop\install-shortcut.ps1

$here = $PSScriptRoot
$vbs = Join-Path $here "Power Meor.vbs"
$ico = Join-Path $here "power-meor.ico"
$targets = @(
    [Environment]::GetFolderPath("Desktop"),
    (Join-Path ([Environment]::GetFolderPath("Programs")) "")
)

$shell = New-Object -ComObject WScript.Shell
foreach ($dir in $targets) {
    $lnk = $shell.CreateShortcut((Join-Path $dir "Power Meor.lnk"))
    $lnk.TargetPath = "$env:WINDIR\System32\wscript.exe"
    $lnk.Arguments = "`"$vbs`""
    $lnk.WorkingDirectory = $here
    $lnk.IconLocation = "$ico,0"
    $lnk.Description = "Power Meor · Presentaciones y fichas técnicas MEOR"
    $lnk.Save()
    Write-Output "Acceso directo: $(Join-Path $dir 'Power Meor.lnk')"
}
