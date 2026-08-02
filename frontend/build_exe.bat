@echo off
:: Build a single-file TestHubStudio.exe (run this ONCE on your machine,
:: then distribute just the .exe — end users need nothing else installed).
cd /d "%~dp0"
py -3 -m pip install --quiet pyinstaller flask openpyxl || python -m pip install --quiet pyinstaller flask openpyxl
pyinstaller --onefile --name TestHubStudio ^
    --add-data "static;static" ^
    --hidden-import openpyxl ^
    app.py
echo.
echo Done — dist\TestHubStudio.exe is your distributable. Double-click to launch.
pause
