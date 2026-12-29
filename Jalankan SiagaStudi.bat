@echo off
cd /d "%~dp0"
python -m pip install -q flask
start "" cmd /c "timeout /t 3 >nul & start http://127.0.0.1:5000"
python app\server.py
pause
