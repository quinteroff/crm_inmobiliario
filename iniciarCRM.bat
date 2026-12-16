@echo off
title CRM Inmobiliario - Servidor
echo Iniciando servidor del CRM Inmobiliario...

:: 1. Entra a la carpeta de tu proyecto
cd /d "C:\crm_inmobiliario"

:: 2. Activa el entorno virtual (si NO tienes carpeta venv, borra esta linea)
if exist "venv\Scripts\activate.bat" (
    call venv\Scripts\activate.bat
)

:: 3. Abre el navegador en http://127.0.0.1:8000/ tras 2 segundos
start "" cmd /c "timeout /t 2 >nul & start http://127.0.0.1:8000/"

:: 4. Enciende el servidor
uvicorn main:app --port 8000

pause
