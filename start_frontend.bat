@echo off
setlocal
set ROOT=%~dp0
cd /d "%ROOT%apps\web"
call npm run dev -- --host 0.0.0.0 > "%ROOT%frontend.log" 2>&1
