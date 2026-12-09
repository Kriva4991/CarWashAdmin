@echo off
chcp 65001 >nul
echo ============================================
echo  Сборка CarWash Admin Pro
echo ============================================
echo.

where pyinstaller >nul 2>nul
if errorlevel 1 (
    echo PyInstaller не найден, устанавливаю...
    pip install pyinstaller
)

echo Сборка через carwash.spec - формат "одна папка"...
pyinstaller --noconfirm --clean carwash.spec

echo.
echo Готово. Результат: dist\CarWashAdmin\CarWashAdmin.exe
pause
