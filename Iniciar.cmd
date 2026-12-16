@echo off
setlocal
cd /d "%~dp0"
set "PATH=%~dp0bin;%PATH%"
set "PYTHONUTF8=1"
where ffmpeg.exe >nul 2>&1 || goto falta
where ffprobe.exe >nul 2>&1 || goto falta
if exist "runtime\python.exe" (
  "runtime\python.exe" run.py %*
  goto fin
)
where py.exe >nul 2>&1
if not errorlevel 1 (
  py -3 run.py %*
  goto fin
)
where python.exe >nul 2>&1 || goto falta
python run.py %*
goto fin
:falta
echo Instala Python 3.10 o posterior y FFmpeg con FFprobe. Consulta README.md.
:fin
pause
