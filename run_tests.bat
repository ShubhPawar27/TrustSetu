@echo off
set PYTHONPATH=services\api\src;services\api\.venv\Lib\site-packages
C:\Users\Dell\AppData\Local\Programs\Python\Python313\python.exe scripts\security_check.py > security_check_output.txt 2>&1
echo AUDIT_DONE >> security_check_output.txt
