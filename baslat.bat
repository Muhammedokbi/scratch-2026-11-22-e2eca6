@echo off
cd /d "%~dp0"
python -m pip install --quiet keyboard mss pillow
python ekran_pdf.py
pause
