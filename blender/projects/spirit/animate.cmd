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
"%APP%" -b --python-exit-code 1 -P animate.py
if errorlevel 1 goto fail
"%APP%" -b output/Spirit_24s.blend --python-exit-code 1 -P check_animation.py
if errorlevel 1 goto fail
if /i not "%~1"=="preview" goto done
where ffmpeg.exe >nul 2>&1
if errorlevel 1 (
 echo FFmpeg is required for the MP4 preview.
 goto fail
)
"%APP%" -b output/Spirit_24s.blend -o //frames/#### -F PNG -a
if errorlevel 1 goto fail
ffmpeg -y -framerate 16 -start_number 1 -i output/frames/%%04d.png -frames:v 384 -an -pix_fmt yuv420p -vcodec libx264 -crf 17 -movflags +faststart output/Spirit_24s.mp4
if errorlevel 1 goto fail
:done
echo Done. Open output\Spirit_24s.blend
popd
pause
exit /b 0
:fail
echo Build failed.
popd
pause
exit /b 1
