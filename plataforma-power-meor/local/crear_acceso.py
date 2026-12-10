# -*- coding: utf-8 -*-
"""Crea los accesos directos «Power Meor» en el Escritorio y en el menú Inicio
(lo llama Instalar requisitos.bat con el Python del entorno)."""
import os
import subprocess
import sys
from pathlib import Path

raiz = Path(__file__).resolve().parents[1]
pythonw = Path(sys.executable).with_name("pythonw.exe")
ps = ("$w=New-Object -ComObject WScript.Shell;"
      "foreach($d in @([Environment]::GetFolderPath('Desktop'),[Environment]::GetFolderPath('Programs'))){"
      "$s=$w.CreateShortcut($d+'\\Power Meor.lnk');"
      "$s.TargetPath=$env:PM_DESTINO;$s.Arguments='\"'+$env:PM_ARCHIVO+'\"';"
      "$s.WorkingDirectory=$env:PM_CARPETA;$s.IconLocation=$env:PM_ICONO+',0';"
      "$s.Description='Power Meor - Presentaciones MEOR (MEOR Hub)';$s.Save()}")
env = dict(os.environ, PM_DESTINO=str(pythonw), PM_ARCHIVO=str(raiz / "Abrir Power Meor.pyw"), PM_CARPETA=str(raiz),
           PM_ICONO=str(raiz / "desktop" / "power-meor.ico"))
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
print(" Accesos directos creados en el Escritorio y en el menu Inicio." if r.returncode == 0
      else " No se pudo crear el acceso directo; abra 'Abrir Power Meor.pyw' con doble clic.")
if registrar_protocolo("meor-powermeor", "Power Meor", str(pythonw), str(raiz / "Abrir Power Meor.pyw"),
                       str(raiz / "desktop" / "power-meor.ico")):
    print(" Listo para abrirse desde MEOR Hub con el boton Abrir Power Meor.")
