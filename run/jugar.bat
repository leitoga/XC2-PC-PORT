@echo off
setlocal
cd /d "%~dp0"
set "XC_EXE=..\build\boot-win\xc2_boot.exe"
if not exist "%XC_EXE%" set "XC_EXE=xc2_boot.exe"
if not exist "%XC_EXE%" (
  echo ERROR: xc2_boot.exe not found. Please run Xenoblade2-Installer.exe first.
  pause
  exit /b 1
)
if not exist "save" mkdir "save"
for %%I in ("..") do set "PORT_ROOT=%%~fI"
set "XC2_301_BOOTPARAM=1"
set "XC2_301_VAMM=1"
set "XC2_301_OPUS=1"
set "XC2_301_AUDIO=1"
set "NXRT_NVN_FRONT_FACE_MODE=2"
set "NXRT_NVN_QUAD_SPLIT=16"
set "NXRT_IPC_STUB_RESULT=0"
set "NXRT_FS_SAVE_DIR=%CD%\save"
set "NXRT_INI=%CD%\nxrt.ini"
if not defined NXRT_AUDIO_SINK set "NXRT_AUDIO_SINK=auto"
"%XC_EXE%" --exefs "%PORT_ROOT%\dump\exefs" --gfx window %*
if errorlevel 1 (
  echo.
  echo xc2_boot.exe exited with error code %ERRORLEVEL%. Check run\xc2_boot.log for details.
  pause
)
