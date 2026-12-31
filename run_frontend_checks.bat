@echo off
setlocal
set ROOT=%~dp0
cd /d "%ROOT%apps\web"
call npm run type-check > "%ROOT%fe_typecheck.txt" 2>&1
echo EXIT_TC:%ERRORLEVEL% >> "%ROOT%fe_typecheck.txt"
call npx vitest run --pool=vmThreads > "%ROOT%fe_test.txt" 2>&1
echo EXIT_TEST:%ERRORLEVEL% >> "%ROOT%fe_test.txt"
