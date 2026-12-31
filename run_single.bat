@echo off
setlocal
set ROOT=%~dp0
set PYTHONPATH=%ROOT%services\api\src;%ROOT%services\api\.venv\Lib\site-packages
cd /d "%ROOT%"
"%ROOT%services\api\.venv\Scripts\python.exe" -m pytest services\api\tests\integration\test_db_and_auth_e2e.py -k "test_auth_session_lifecycle" -vv -s --tb=long > "%ROOT%single_test.txt" 2>&1
echo EXIT:%ERRORLEVEL% >> "%ROOT%single_test.txt"
