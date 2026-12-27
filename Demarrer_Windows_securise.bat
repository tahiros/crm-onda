@echo off
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (py -3 serveur.py --securise) else (python serveur.py --securise)
pause
