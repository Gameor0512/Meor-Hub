# -*- coding: utf-8 -*-
"""Crea el acceso directo "Lecturas de agua" en el Escritorio (lo llama Instalar requisitos.bat con el Python del entorno)."""
import os
import subprocess
import sys
from pathlib import Path

aqui = Path(__file__).resolve().parent
pythonw = Path(sys.executable).with_name("pythonw.exe")
ps = ("$w=New-Object -ComObject WScript.Shell;"
      "$s=$w.CreateShortcut([Environment]::GetFolderPath('Desktop')+'\\'+$env:VM_NOMBRE+'.lnk');"
      "$s.TargetPath=$env:VM_DESTINO;$s.Arguments='\"'+$env:VM_ARCHIVO+'\"';"
      "$s.WorkingDirectory=$env:VM_CARPETA;$s.Description='Lecturas de agua - MEOR Hub';$s.Save()")
env = dict(os.environ, VM_NOMBRE="Lecturas de agua", VM_DESTINO=str(pythonw), VM_ARCHIVO=str(aqui / "Abrir Lecturas de agua.pyw"), VM_CARPETA=str(aqui))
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
print(" Acceso directo creado en el Escritorio." if r.returncode == 0 else " No se pudo crear el acceso directo; abre 'Abrir Lecturas de agua.pyw' con doble clic.")
if registrar_protocolo("meor-agua", "Lecturas de agua", str(pythonw), str(aqui / "Abrir Lecturas de agua.pyw")):
    print(" Listo para abrirse desde MEOR Hub con el boton Abrir plataforma.")
