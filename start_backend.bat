@echo off
setlocal
set ROOT=%~dp0
set PYTHONPATH=%ROOT%services\api\src;%ROOT%services\api\.venv\Lib\site-packages
cd /d "%ROOT%services\api"
"%ROOT%services\api\.venv\Scripts\python.exe" -m uvicorn trustsetu.main:app --host 127.0.0.1 --port 8000 --loop trustsetu.main:selector_loop_factory > "%ROOT%backend.log" 2>&1
