@echo off
setlocal

rem Execute com duplo clique para preparar uma maquina Windows nova.
cd /d "%~dp0"
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\setup-dev.ps1"
set "setup_exit_code=%ERRORLEVEL%"

if not "%setup_exit_code%"=="0" (
  echo.
  echo A preparacao nao foi concluida. Leia a mensagem acima e execute novamente apos corrigir o problema.
)

echo.
pause
exit /b %setup_exit_code%
