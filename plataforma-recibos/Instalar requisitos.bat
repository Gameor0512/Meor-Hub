@echo off
chcp 65001 >nul
title Recibos de servicios - Instalar requisitos
cd /d "%~dp0"
echo.
echo  Recibos de servicios - MEOR Hub
echo  Instalacion de requisitos (una sola vez, unos 150 MB)
echo.
where py >nul 2>nul
if errorlevel 1 (
  echo  No encontre Python en este equipo.
  echo  Instalalo desde https://www.python.org/downloads/ marcando "Add python.exe to PATH" y vuelve a abrir este archivo.
  echo.
  if not defined MEOR_SIN_PAUSA pause
  exit /b 1
)
py -m pip install --upgrade playwright pypdf
if errorlevel 1 goto error
py -m playwright install chromium
if errorlevel 1 goto error
py crear_acceso.py
echo.
echo  Listo. Abre "Recibos Meor" desde el Escritorio.
echo.
if not defined MEOR_SIN_PAUSA pause
exit /b 0
:error
echo.
echo  No se pudieron instalar los requisitos. Revisa la conexion a internet y vuelve a intentarlo.
echo.
if not defined MEOR_SIN_PAUSA pause
exit /b 1
