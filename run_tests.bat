@echo off
setlocal
set ROOT=%~dp0
set PYTHONPATH=%ROOT%services\api\src;%ROOT%services\api\.venv\Lib\site-packages

cd /d "%ROOT%scripts"
python security_check.py || exit /b 1

cd /d "%ROOT%services\api"
python -m mypy src/trustsetu || exit /b 1
python -m pytest tests/ -v --tb=short || exit /b 1

cd /d "%ROOT%apps\web"
call npm run lint || exit /b 1
call npm run type-check || exit /b 1
call npm run build || exit /b 1
node .\node_modules\vitest\vitest.mjs run --pool=vmThreads --testTimeout=30000 --hookTimeout=30000 || exit /b 1
