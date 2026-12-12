@echo off
REM code-studio: shortcut for "python studio.py ..." on Windows (uses the py launcher when available)
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if %ERRORLEVEL%==0 (
    py -3 studio.py %*
) else (
    python studio.py %*
)
exit /b %ERRORLEVEL%
