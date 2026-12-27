@echo off
setlocal
pushd "%~dp0" || exit /b 1
set "PYTHONUTF8=1"
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
"%PY%" package_release.py %1
set "rc=%errorlevel%"
popd
if "%~1"=="" pause
exit /b %rc%