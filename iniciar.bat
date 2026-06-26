@echo off
title Sistema de Gestion - Launcher
cd /d "%~dp0"

cls
echo.
echo  ============================================================
echo       SISTEMA DE GESTION - INICIANDO...
echo  ============================================================
echo.

:: Verificar si existe el entorno virtual
if not exist "venv\Scripts\activate" (
    echo  [!] Configurando el entorno del proyecto por primera vez...
    echo  [!] Esto puede tardar unos minutos. Por favor espera.
    echo.
    python -m venv venv
    if errorlevel 1 (
        echo  [ERROR] No se pudo crear el entorno virtual. Asegurate de tener Python instalado.
        pause
        exit /b
    )
    echo  [+] Entorno virtual creado. Instalando dependencias...
    call venv\Scripts\activate
    python -m pip install --upgrade pip
    pip install -r requirements.txt
    if errorlevel 1 (
        echo  [ERROR] Hubo un problema al instalar las dependencias.
        pause
        exit /b
    )
    echo  [+] Dependencias instaladas correctamente.
) else (
    echo  [+] Entorno del proyecto listo.
    call venv\Scripts\activate
)

echo.
echo  Iniciando los servidores de Streamlit...
echo.

:: Inicia stock.py en el puerto 8501
start "Stock - Sistema de Gestion" cmd /c "venv\Scripts\python.exe -m streamlit run stock.py --server.port 8501 --server.headless true"

:: Espera 3 segundos para que stock.py arranque
timeout /t 3 /nobreak >nul

:: Inicia cliente.py en el puerto 8502
start "Cliente - Tienda" cmd /c "venv\Scripts\python.exe -m streamlit run cliente.py --server.port 8502 --server.headless true"

:: Espera 2 segundos para que cliente.py arranque
timeout /t 2 /nobreak >nul

cls
echo.
echo  ============================================================
echo       SISTEMA DE GESTION - ACTIVO
echo  ============================================================
echo.
echo    STOCK (Admin / Gestion):
echo    http://localhost:8501
echo.
echo    CLIENTE (Tienda):
echo    http://localhost:8502
echo.
echo    Usuario:    admin
echo    Contrasena: admin123
echo.
echo  ============================================================
echo    Presiona cualquier tecla para CERRAR ambos servidores
echo  ============================================================
echo.

pause >nul

:: Cerrar los procesos de Streamlit al presionar una tecla
echo.
echo  Cerrando servidores...
taskkill /FI "WINDOWTITLE eq Stock*" /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq Cliente*" /F >nul 2>&1
echo  Servidores cerrados. Hasta luego!
timeout /t 2 /nobreak >nul
