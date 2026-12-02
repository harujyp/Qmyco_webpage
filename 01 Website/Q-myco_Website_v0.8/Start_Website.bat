@echo off
cd /d "%~dp0"
py -3 website_server.py
if errorlevel 1 echo Check Python installation or port 8766.
pause
