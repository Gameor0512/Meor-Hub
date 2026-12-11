@echo off
chcp 65001 >nul
title Viaticos - Instalar requisitos
cd /d "%~dp0"
set "ENTORNO=%LOCALAPPDATA%\MeorHub\Viaticos\venv"
echo.
echo  Viaticos - MEOR Hub
echo  Instalacion de requisitos (una sola vez, unos 60 MB)
echo.
where py >nul 2>nul
if errorlevel 1 (
  echo  No encontre Python en este equipo.
  echo  Instalalo desde https://www.python.org/downloads/ marcando "Add python.exe to PATH" y vuelve a abrir este archivo.
  echo.
  if not defined MEOR_SIN_PAUSA pause
  exit /b 1
)
if not exist "%ENTORNO%\Scripts\python.exe" (
  py -3 -m venv "%ENTORNO%"
  if errorlevel 1 goto error
)
"%ENTORNO%\Scripts\python.exe" -m pip install --upgrade pip >nul
"%ENTORNO%\Scripts\python.exe" -m pip install --upgrade -r requirements.txt
if errorlevel 1 goto error
echo.
"%ENTORNO%\Scripts\python.exe" revisar_ocr.py
"%ENTORNO%\Scripts\python.exe" crear_acceso.py
echo.
echo  Listo. Abre "Viaticos Meor" desde el Escritorio.
echo.
if not defined MEOR_SIN_PAUSA pause
exit /b 0
:error
echo.
echo  No se pudieron instalar los requisitos. Revisa la conexion a internet y vuelve a intentarlo.
echo.
if not defined MEOR_SIN_PAUSA pause
exit /b 1
