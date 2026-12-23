@echo off
"%~dp0.venv\Scripts\python.exe" "%~dp0guionlisys.py" %*
set code=%errorlevel%
if not "%code%"=="0" if "%~1"=="" pause
exit /b %code%
