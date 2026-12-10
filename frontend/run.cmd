@echo off
setlocal
pushd "%~dp0"
if exist "%~dp0..\.tools\node-v24.23.0-win-x64\node.exe" set "PATH=%~dp0..\.tools\node-v24.23.0-win-x64;%PATH%"
if not defined npm_config_cache set "npm_config_cache=%~dp0..\.cache\npm"
call npm.cmd %*
set "cinematch_exit=%ERRORLEVEL%"
popd
exit /b %cinematch_exit%
