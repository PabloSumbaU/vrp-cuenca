@echo off
rem Abre el plan de recoleccion en el navegador (iniciar.py).
title Plan de recoleccion de Cuenca
cd /d "%~dp0"
set "PY=python"
if exist "venv\Scripts\python.exe" set "PY=venv\Scripts\python.exe"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
"%PY%" -X utf8 iniciar.py %*
if errorlevel 1 pause
