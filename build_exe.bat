@echo off
setlocal
cd /d "%~dp0"

echo Сборка CRM в один .exe (PyInstaller)...
venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --console --name crm --collect-all backend --add-data "templates;templates" --add-data "static;static" run.py

echo.
echo Готово: dist\crm.exe
echo Запустите dist\crm.exe - сервер поднимется и откроет браузер, app.db создастся рядом с exe.
endlocal