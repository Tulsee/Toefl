@echo off
title Bandwise - local network
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start.ps1" -Lan %*
if errorlevel 1 pause
