@echo off
cd /d "%~dp0"
py -3 -m simlab ui
if errorlevel 1 pause
