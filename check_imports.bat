@echo off
setlocal
set ROOT=%~dp0
set PYTHONPATH=%ROOT%services\api\src;%ROOT%services\api\.venv\Lib\site-packages
"%ROOT%services\api\.venv\Scripts\python.exe" -c "from trustsetu.main import app; print('App imports OK')" > "%ROOT%import_check.txt" 2>&1
echo EXIT:%ERRORLEVEL% >> "%ROOT%import_check.txt"
