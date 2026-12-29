@echo off
setlocal
pushd "%~dp0"
set "APP="
for /f "delims=" %%a in ('where blender.exe 2^>nul') do if not defined APP set "APP=%%a"
if not defined APP for /d %%a in ("%ProgramFiles%\Blender Foundation\Blender *") do if exist "%%a\blender.exe" set "APP=%%a\blender.exe"
if not defined APP (
 echo Blender not found. Add blender.exe folder to PATH.
 pause
 exit /b 1
)
"%APP%" -b --python-exit-code 1 -P stage.py -- --preview
if errorlevel 1 (echo Build failed.) else (echo Done. Open output\Encounter.blend)
popd
pause
