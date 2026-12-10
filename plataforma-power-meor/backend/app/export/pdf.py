"""PPTX → PDF con LibreOffice headless (contenedor worker) o, en modo local,
con LibreOffice o Microsoft PowerPoint de la PC.

Cada proceso del worker reutiliza su propio perfil de LibreOffice: crear un
perfil nuevo cuesta ~15 s, y un perfil por proceso evita choques cuando hay
exportaciones simultáneas.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path


class PdfUnavailable(RuntimeError):
    pass


def soffice_path() -> str | None:
    return shutil.which("soffice") or shutil.which("libreoffice")


def pptx_to_pdf(pptx: bytes, timeout: int = 180, soffice: str | None = None) -> bytes:
    soffice = soffice or soffice_path()
    if not soffice:
        raise PdfUnavailable("LibreOffice no está instalado en este servidor; no es posible generar PDF.")
    with tempfile.TemporaryDirectory(prefix="studio-pdf-") as tmp:
        d = Path(tmp)
        src = d / "presentacion.pptx"
        src.write_bytes(pptx)
        profile = (Path(tempfile.gettempdir()) / f"studio-lo-{os.getpid()}").as_uri()
        cmd = [soffice, f"-env:UserInstallation={profile}", "--headless", "--norestore", "--nolockcheck",
               "--convert-to", "pdf", "--outdir", str(d), str(src)]
        proc = subprocess.run(cmd, capture_output=True, timeout=timeout)
        out = d / "presentacion.pdf"
        if proc.returncode != 0 or not out.exists():
            msg = (proc.stderr or proc.stdout).decode(errors="replace").strip()[-400:]
            raise RuntimeError(f"LibreOffice no generó el PDF. {msg}")
        return out.read_bytes()


# --- Modo local (Windows, sin Docker) ------------------------------------------------------
# Primero LibreOffice si está instalado; si no, Microsoft PowerPoint de la propia PC.

_PPT_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
$yaAbierto = [bool](Get-Process POWERPNT -ErrorAction SilentlyContinue)
$pp = New-Object -ComObject PowerPoint.Application
try {
    $pres = $pp.Presentations.Open($env:PM_PPTX, -1, 0, 0)
    try { $pres.SaveAs($env:PM_PDF, 32) } finally { $pres.Close() }
} finally {
    if (-not $yaAbierto -and $pp.Presentations.Count -eq 0) { $pp.Quit() }
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($pp)
}
"""


def soffice_path_windows() -> str | None:
    found = soffice_path()
    if found:
        return found
    for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")):
        if base:
            exe = Path(base) / "LibreOffice" / "program" / "soffice.exe"
            if exe.is_file():
                return str(exe)
    return None


def powerpoint_available() -> bool:
    if os.name != "nt":
        return False
    import winreg

    try:
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r"PowerPoint.Application\CLSID"))
        return True
    except OSError:
        return False


def pdf_engine_local() -> str | None:
    """«libreoffice», «powerpoint» o None si esta PC no puede generar PDF."""
    if soffice_path_windows():
        return "libreoffice"
    if powerpoint_available():
        return "powerpoint"
    return None


_ppt_lock = threading.Lock()


def pptx_to_pdf_powerpoint(pptx: bytes, timeout: int = 300) -> bytes:
    with _ppt_lock, tempfile.TemporaryDirectory(prefix="powermeor-pdf-") as tmp:
        d = Path(tmp)
        src = d / "presentacion.pptx"
        out = d / "presentacion.pdf"
        src.write_bytes(pptx)
        env = {**os.environ, "PM_PPTX": str(src), "PM_PDF": str(out)}
        proc = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", _PPT_SCRIPT],
            capture_output=True, timeout=timeout, env=env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if proc.returncode != 0 or not out.exists():
            msg = (proc.stderr or proc.stdout).decode(errors="replace").strip()[-400:]
            raise RuntimeError(f"PowerPoint no generó el PDF. Cierre los avisos abiertos de PowerPoint e intente de nuevo. {msg}".strip())
        return out.read_bytes()


def pptx_to_pdf_local(pptx: bytes) -> bytes:
    engine = pdf_engine_local()
    if engine == "libreoffice":
        return pptx_to_pdf(pptx, soffice=soffice_path_windows())
    if engine == "powerpoint":
        return pptx_to_pdf_powerpoint(pptx)
    raise PdfUnavailable("Para exportar en PDF esta PC necesita Microsoft PowerPoint o LibreOffice. Mientras tanto, exporte en PPTX.")
