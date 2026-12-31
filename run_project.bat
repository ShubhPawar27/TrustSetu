@echo off
setlocal
set ROOT=%~dp0
set PYTHONPATH=%ROOT%services\api\src;%ROOT%services\api\.venv\Lib\site-packages

echo Starting FastAPI Backend on port 8000...
start /b "" "%ROOT%services\api\.venv\Scripts\python.exe" -m uvicorn trustsetu.main:app --host 127.0.0.1 --port 8000 --loop trustsetu.main:selector_loop_factory > "%ROOT%backend.log" 2>&1

echo Starting Vite Frontend on port 5173...
cd /d "%ROOT%apps\web"
node "%ROOT%apps\web\node_modules\vite\bin\vite.js" --host 0.0.0.0 --port 5173 > "%ROOT%frontend.log" 2>&1
