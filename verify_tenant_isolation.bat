@echo off
setlocal
set ROOT=%~dp0
set TARGET=%1
if "%TARGET%"=="" set TARGET=trustsetu_step04_20261227
set PYTHONPATH=%ROOT%services\api\src;%ROOT%services\api\.venv\Lib\site-packages;%ROOT%scripts
"%ROOT%services\api\.venv\Scripts\python.exe" -u "%ROOT%scripts\verify_tenant_isolation.py" %TARGET%
exit /b %ERRORLEVEL%
