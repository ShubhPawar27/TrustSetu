@echo off
setlocal
set ROOT=%~dp0
set VIRTUAL_ENV=%ROOT%services\api\.venv
set PATH=%ROOT%services\api\.venv\Scripts;%PATH%
set PYTHONPATH=%ROOT%services\api\src;%ROOT%services\api\.venv\Lib\site-packages

echo Starting FastAPI Backend on port 8000...
start /b "" "%ROOT%services\api\.venv\Scripts\python.exe" "%ROOT%services\api\run_server.py" > "%ROOT%backend.log" 2>&1

echo Starting Vite Frontend on port 5173...
cd /d "%ROOT%apps\web"
node "%ROOT%apps\web\node_modules\vite\bin\vite.js" --host 0.0.0.0 --port 5173 > "%ROOT%frontend.log" 2>&1
