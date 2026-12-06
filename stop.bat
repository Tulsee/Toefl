@echo off
setlocal
title Stop Bandwise
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\stop.ps1" %*
set "BandwiseStopResult=%ERRORLEVEL%"
if not "%BandwiseStopResult%"=="0" pause
exit /b %BandwiseStopResult%
