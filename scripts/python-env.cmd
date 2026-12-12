@echo off
rem Prepares a private Python environment in .venv next to the repository
rem (once) and sets PY to its python.exe. Called by install.cmd and uninstall.cmd
rem after they switch the console to UTF-8 (chcp 65001).
set "PY=%~dp0..\.venv\Scripts\python.exe"
if exist "%PY%" goto :deps
echo Создаю окружение Python в .venv ...
where py >nul 2>nul && py -3 -m venv "%~dp0..\.venv"
if not exist "%PY%" python -m venv "%~dp0..\.venv" 2>nul
if not exist "%PY%" (
  echo Нужен Python 3.8 или новее: https://www.python.org/downloads/
  echo При установке включите "Add python.exe to PATH".
  exit /b 1
)
:deps
"%PY%" -c "import PIL" 2>nul && exit /b 0
echo Устанавливаю Pillow ...
"%PY%" -m pip install --disable-pip-version-check -q -r "%~dp0..\requirements.txt" || exit /b 1
exit /b 0
