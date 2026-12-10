' Power Meor: ejecuta el lanzador sin mostrar ventana de consola.
Set fso = CreateObject("Scripting.FileSystemObject")
here = fso.GetParentFolderName(WScript.ScriptFullName)
cmd = "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File """ & here & "\launcher.ps1"""
CreateObject("WScript.Shell").Run cmd, 0, False
