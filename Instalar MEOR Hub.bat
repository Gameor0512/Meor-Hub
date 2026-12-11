@echo off
chcp 65001 >nul
setlocal
title MEOR Hub - Instalar plataformas
set "RAIZ=%~dp0"
set "MEOR_SIN_PAUSA=1"
set "FALLARON="
echo.
echo  MEOR Hub - Instalacion de las plataformas locales
echo  Recibos de servicios, Viaticos, Lecturas de agua y Power Meor. Una sola vez; baja unos 360 MB.
echo.
where py >nul 2>nul
if errorlevel 1 (
  echo  No encontre Python en este equipo.
  echo  Instalalo desde https://www.python.org/downloads/ marcando "Add python.exe to PATH" y vuelve a abrir este archivo.
  echo.
  pause
  exit /b 1
)
call :instalar "Recibos de servicios" "plataforma-recibos"
call :instalar "Viaticos" "plataforma-viaticos"
call :instalar "Lecturas de agua" "plataforma-agua"
if exist "%LOCALAPPDATA%\Power Meor\Power Meor.exe" (
  echo.
  echo  ============================================================
  echo  Power Meor: ya tienes la app de escritorio y se queda como esta.
  echo  La version con Python no se instala para no reemplazar su acceso.
) else (
  call :instalar "Power Meor" "plataforma-power-meor"
)
cd /d "%RAIZ%"
echo.
echo  ============================================================
if defined FALLARON (
  echo  No se terminaron de instalar:%FALLARON%
  echo  Revisa la conexion a internet y vuelve a abrir este archivo.
  echo.
  pause
  exit /b 1
)
echo  Listo. Cada plataforma tiene su acceso en el Escritorio y en el menu Inicio.
echo  Para ver el portal desde esta carpeta abre "Abrir MEOR Hub.bat".
echo.
pause
exit /b 0

:instalar
echo.
echo  ============================================================
call "%RAIZ%%~2\Instalar requisitos.bat"
if errorlevel 1 set "FALLARON=%FALLARON% [%~1]"
exit /b 0
