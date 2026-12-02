@echo off
REM ============================================================================================
REM  Builds ONE file:  dist\MW_Live_Check.exe   (needs Python on THIS PC only, once)
REM  The .exe needs no Python and no setup - double-click it. On first start it creates a
REM  "config" folder next to itself with the built-in logic.
REM  Optional: put Amiri-Regular.ttf (free font, SIL OFL) in assets\fonts for an even finer
REM  Bismillah and Arabic text - the build picks up everything in assets\ automatically.
REM ============================================================================================
cd /d "%~dp0"
python -m pip install --upgrade pip
python -m pip install openpyxl xlrd PyYAML simpleeval pyinstaller PyQt6
if not exist assets\fonts mkdir assets\fonts
python -c "import sys; sys.path.insert(0,'.'); from ui.app import create_app, app_icon; a=create_app(['x']); app_icon().pixmap(256,256).save('assets/app.png')"
python -c "from PIL import Image; Image.open('assets/app.png').save('assets/app.ico', sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])" 2>nul
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
set ICON=
if exist assets\app.ico set ICON=--icon assets\app.ico
python -m PyInstaller --noconfirm --clean --onefile --noconsole --name MW_Live_Check %ICON% ^
  --add-data "config\live_check.yaml;default_config" ^
  --add-data "assets;assets" ^
  --hidden-import xlrd ^
  --exclude-module PyQt5 --exclude-module PySide2 --exclude-module PySide6 --exclude-module tkinter ^
  --exclude-module pandas --exclude-module numpy --exclude-module pytest --exclude-module matplotlib --exclude-module PIL ^
  main.py
echo.
if exist dist\MW_Live_Check.exe (echo DONE:  dist\MW_Live_Check.exe  - give this ONE file to the users.) else (echo BUILD FAILED - see the messages above.)
pause
