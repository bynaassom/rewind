@echo off
setlocal
pushd "%~dp0" || exit /b 1
"%~dp0GPU-Check.exe"
set "status=%errorlevel%"
if not "%status%"=="0" echo Falha no teste da GPU. Confira a DLL e os drivers.
popd
pause
exit /b %status%
