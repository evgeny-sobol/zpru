@echo off
rem Usage: uninstall.cmd [game folder] [extra options for python -m zpru uninstall]
setlocal
rem Messages are Russian: switch the console to UTF-8, restore the code page at the end
for /f "tokens=2 delims=:." %%a in ('chcp') do set "OLDCP=%%a"
chcp 65001 >nul
cd /d "%~dp0"
call scripts\python-env.cmd || goto :end
set "GAME=%~1"
if "%GAME%"=="" set /p "GAME=Папка Zeus and Poseidon (та, где лежит Zeus.exe): "
set "GAME=%GAME:"=%"
rem A trailing backslash would escape the closing quote below
if "%GAME:~-1%"=="\" set "GAME=%GAME:~0,-1%"
"%PY%" -m zpru uninstall --game "%GAME%" %2 %3 %4 %5 %6
:end
if "%~1"=="" pause
if defined OLDCP chcp %OLDCP: =% >nul 2>nul
