@echo off
setlocal
cd /d %~dp0\services\api
set PYTHONPATH=%~dp0services\api\src;%~dp0services\api\.venv\Lib\site-packages
python -m pytest tests/ -v --tb=short
