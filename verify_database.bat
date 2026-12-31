@echo off
setlocal
set ROOT=%~dp0
set TARGET=%1
if "%TARGET%"=="" set TARGET=dev
set PYTHONPATH=%ROOT%services\api\src;%ROOT%services\api\.venv\Lib\site-packages
"%ROOT%services\api\.venv\Scripts\python.exe" -u "%ROOT%scripts\verify_database.py" %TARGET%
exit /b %ERRORLEVEL%
