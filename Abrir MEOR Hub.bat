@echo off
chcp 65001 >nul
title MEOR Hub
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo.
  echo  No encontre Python en este equipo.
  echo  Instalalo desde https://www.python.org/downloads/ marcando "Add python.exe to PATH" y vuelve a abrir este archivo.
  echo.
  pause
  exit /b 1
)
py hub_local.py
if errorlevel 1 (
  echo.
  pause
)
