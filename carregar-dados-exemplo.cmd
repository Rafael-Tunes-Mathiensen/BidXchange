@echo off
setlocal
cd /d "%~dp0"
set "EXIT_CODE=0"

title BidXchange - Dados de exemplo
echo.
echo BidXchange - carga de dados de exemplo
echo =======================================

if not exist ".venv\Scripts\python.exe" (
    echo ERRO: o ambiente virtual nao foi encontrado.
    echo Execute setup-dev.cmd primeiro e tente novamente.
    goto :error
)

if not exist "manage.py" (
    echo ERRO: este arquivo precisa permanecer na raiz do projeto.
    goto :error
)

echo Verificando o banco e as migrations...
".venv\Scripts\python.exe" manage.py migrate --check
if errorlevel 1 (
    echo.
    echo ERRO: existem migrations pendentes ou o banco nao esta acessivel.
    echo Inicie o PostgreSQL e execute: .venv\Scripts\python.exe manage.py migrate
    goto :error
)

echo.
echo Incluindo somente os registros que ainda nao existem...
".venv\Scripts\python.exe" manage.py seed_demo_data
if errorlevel 1 goto :error

echo.
echo Carga concluida com sucesso.
goto :finish

:error
echo.
echo A carga nao foi concluida.
set "EXIT_CODE=1"

:finish
if not "%~1"=="--no-pause" pause
exit /b %EXIT_CODE%
