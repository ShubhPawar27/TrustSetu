@echo off
setlocal
set ROOT=%~dp0
set PYTHONPATH=%ROOT%services\api\src;%ROOT%services\api\.venv\Lib\site-packages
cd /d "%ROOT%"
"%ROOT%services\api\.venv\Scripts\python.exe" scripts\clean_test_records.py > "%ROOT%clean_output.txt" 2>&1
echo EXIT:%ERRORLEVEL% >> "%ROOT%clean_output.txt"
