# -*- coding: utf-8 -*-
"""Crea el acceso directo "Recibos Meor" en el Escritorio (lo llama Instalar requisitos.bat)."""
import os, shutil, subprocess, sys
from pathlib import Path

aqui = Path(__file__).resolve().parent
pyw = shutil.which("pyw") or shutil.which("pythonw") or str(Path(sys.executable).with_name("pythonw.exe"))
ps = ("$w=New-Object -ComObject WScript.Shell;"
      "$s=$w.CreateShortcut([Environment]::GetFolderPath('Desktop')+'\\Recibos Meor.lnk');"
      "$s.TargetPath=$env:RM_DESTINO;$s.Arguments='\"'+$env:RM_ARCHIVO+'\"';"
      "$s.WorkingDirectory=$env:RM_CARPETA;$s.Description='Recibos de servicios - MEOR Hub';$s.Save()")
env = dict(os.environ, RM_DESTINO=pyw, RM_ARCHIVO=str(aqui / "Abrir Recibos Meor.pyw"), RM_CARPETA=str(aqui))
def registrar_protocolo(esquema, nombre, pythonw, lanzador, icono=""):
    """Registra «esquema://» para la persona actual (sin permisos de administrador): el botón
    «Abrir» de MEOR Hub abre la plataforma aunque esté cerrada. El navegador pide permiso la primera vez."""
    import winreg

    base = "Software\\Classes\\" + esquema
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, base) as k:
            winreg.SetValueEx(k, "", 0, winreg.REG_SZ, "URL:" + nombre)
            winreg.SetValueEx(k, "URL Protocol", 0, winreg.REG_SZ, "")
        if icono:
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, base + "\\DefaultIcon") as k:
                winreg.SetValueEx(k, "", 0, winreg.REG_SZ, icono)
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, base + "\\shell\\open\\command") as k:
            winreg.SetValueEx(k, "", 0, winreg.REG_SZ, f'"{pythonw}" "{lanzador}" "%1"')
        return True
    except OSError:
        return False


r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps], env=env)
print("Acceso directo creado en el Escritorio." if r.returncode == 0 else "No se pudo crear el acceso directo; abre 'Abrir Recibos Meor.pyw' con doble clic.")
if registrar_protocolo("meor-recibos", "Recibos Meor", pyw, str(aqui / "Abrir Recibos Meor.pyw")):
    print("Listo para abrirse desde MEOR Hub con el boton Abrir plataforma.")
