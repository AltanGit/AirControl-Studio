@echo off
setlocal
cd /d "%~dp0"
title AirControl Studio - Altan Duran
if not exist ".venv\Scripts\python.exe" (
    echo AirControl Studio - Python 3.11 x64 ortami hazirlaniyor...
    py -3.11 -m venv .venv 2>nul
    if errorlevel 1 (
        python -c "import sys,struct;sys.exit(0 if sys.version_info[:2]==(3,11) and struct.calcsize('P')==8 else 1)"
        if errorlevel 1 goto :needpython
        python -m venv .venv
        if errorlevel 1 goto :fail
    )
)
if not exist ".venv\aircontrol.ready" goto :setup
fc /b "requirements.txt" ".venv\aircontrol.ready" >nul
if errorlevel 1 goto :setup
goto :run
:setup
echo Paketler kuruluyor. Ilk kurulum internet baglantisi gerektirir.
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto :fail
".venv\Scripts\python.exe" -m pip check
if errorlevel 1 goto :fail
".venv\Scripts\python.exe" -c "from PySide6.QtSvg import QSvgRenderer; import cv2, pyautogui, pycaw; from mediapipe.tasks.python.vision import HandLandmarker"
if errorlevel 1 goto :fail
copy /y "requirements.txt" ".venv\aircontrol.ready" >nul
:run
start "" ".venv\Scripts\pythonw.exe" "main.py"
if errorlevel 1 goto :fail
exit /b 0
:needpython
echo Python 3.11 64-bit kurup PATH secenegini etkinlestirin.
pause
exit /b 1
:fail
echo Islem tamamlanamadi. Yukaridaki hata mesajini kontrol edin.
pause
exit /b 1
