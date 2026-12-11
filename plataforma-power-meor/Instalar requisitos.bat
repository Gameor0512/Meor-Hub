@echo off
chcp 65001 >nul
title Power Meor - Instalar requisitos
cd /d "%~dp0"
set "ENTORNO=%LOCALAPPDATA%\MeorHub\PowerMeor\venv"
echo.
echo  Power Meor - MEOR Hub
echo  Instalacion de requisitos (una sola vez, unos 150 MB). No necesita Docker.
echo.
where py >nul 2>nul
if errorlevel 1 (
  echo  No encontre Python en este equipo.
  echo  Instalalo desde https://www.python.org/downloads/ marcando "Add python.exe to PATH" y vuelve a abrir este archivo.
  echo.
  if not defined MEOR_SIN_PAUSA pause
  exit /b 1
)
if not exist "frontend\dist\index.html" (
  echo  Falta la interfaz de Power Meor ^(frontend\dist^). Descarga de nuevo la plataforma desde MEOR Hub o actualiza tu copia del repositorio.
  echo.
  if not defined MEOR_SIN_PAUSA pause
  exit /b 1
)
rem Si Power Meor esta abierto, se cierra para poder actualizarlo. Tus presentaciones no se tocan.
powershell -NoProfile -ExecutionPolicy Bypass -Command "try { Invoke-WebRequest -UseBasicParsing -Method Post -TimeoutSec 3 -Headers @{'X-Requested-With'='studio'} -Uri 'http://127.0.0.1:8768/api/local/apagar' | Out-Null; Start-Sleep -Seconds 2 } catch {}"
if not exist "%ENTORNO%\Scripts\python.exe" (
  py -3 -m venv "%ENTORNO%"
  if errorlevel 1 goto error
)
"%ENTORNO%\Scripts\python.exe" -m pip install --upgrade pip >nul
"%ENTORNO%\Scripts\python.exe" -m pip install --upgrade -r local\requirements.txt
if errorlevel 1 goto error
echo.
"%ENTORNO%\Scripts\python.exe" local\instalar_fuentes.py
"%ENTORNO%\Scripts\python.exe" local\crear_acceso.py
echo.
echo  Listo. Abre "Power Meor" desde el Escritorio.
echo.
if not defined MEOR_SIN_PAUSA pause
exit /b 0
:error
echo.
echo  No se pudieron instalar los requisitos. Revisa la conexion a internet y vuelve a intentarlo.
echo.
if not defined MEOR_SIN_PAUSA pause
exit /b 1
