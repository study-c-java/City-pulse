@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "URL=http://127.0.0.1:8765/"

rem Reuse the local service if it is already running.
curl.exe --silent --fail "%URL%api/state" >nul 2>&1
if not errorlevel 1 goto open_site

where python.exe >nul 2>&1
if errorlevel 1 goto python_missing

rem Start Python hidden and keep startup diagnostics in project-local log files.
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath 'python.exe' -ArgumentList 'app.py' -WorkingDirectory '%~dp0' -WindowStyle Hidden -RedirectStandardOutput '%~dp0app-server.log' -RedirectStandardError '%~dp0app-server.err.log'"
if errorlevel 1 goto launch_failed
set /a attempts=0
:wait_for_server
curl.exe --silent --fail "%URL%api/state" >nul 2>&1
if not errorlevel 1 goto open_site
set /a attempts+=1
if %attempts% geq 30 goto server_timeout
timeout /t 1 /nobreak >nul
goto wait_for_server

:open_site
start "" "%URL%"
exit /b 0

:python_missing
echo python.exe is not installed or is not available in PATH.
pause
exit /b 1

:launch_failed
echo Could not launch the backend. Check app-server.err.log.
pause
exit /b 1

:server_timeout
echo The local server did not start within 30 seconds. See app-server.err.log for details.
pause
exit /b 1
