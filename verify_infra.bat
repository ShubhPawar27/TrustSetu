@echo off
setlocal
set ROOT=%~dp0
set PYTHONPATH=%ROOT%services\api\src;%ROOT%services\api\.venv\Lib\site-packages
"%ROOT%services\api\.venv\Scripts\python.exe" -u "%ROOT%scripts\verify_infrastructure.py"
exit /b %ERRORLEVEL%
