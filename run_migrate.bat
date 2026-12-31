@echo off
setlocal
set ROOT=%~dp0
set PYTHONPATH=%ROOT%services\api\src;%ROOT%services\api\.venv\Lib\site-packages
cd /d "%ROOT%services\api"
"%ROOT%services\api\.venv\Scripts\python.exe" -m alembic upgrade head > "%ROOT%migrate_output.txt" 2>&1
echo EXIT:%ERRORLEVEL% >> "%ROOT%migrate_output.txt"
