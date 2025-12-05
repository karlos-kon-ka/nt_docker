@echo off
echo ==========================================
echo    INICIANDO SANTIATOR COMPLETO
echo ==========================================
echo.

echo 1. Limpiando contenedores anteriores...
docker compose down --remove-orphans --volumes 2>nul
docker container prune -f 2>nul
docker network prune -f 2>nul

echo 2. Verificando archivos...
if not exist ".\sistema\" (
    echo ❌ ERROR: No se encuentra la carpeta 'sistema'
    echo    Crea la carpeta o copia tus archivos allí
    pause
    exit /b 1
)

echo 3. Iniciando Ollama (primera vez tarda ~10 minutos)...
docker compose up ollama -d

echo 4. Esperando que Ollama descargue el modelo llama3.2:3b...
echo    Esto puede tardar varios minutos. Por favor, ten paciencia...
echo    Ver progreso: docker logs -f santiator_ollama
timeout /t 300 /nobreak >nul

echo 5. Verificando que Ollama está listo...
curl -s http://localhost:11434/api/tags >nul
if %errorlevel% equ 0 (
    echo ✅ Ollama funcionando correctamente
) else (
    echo ⚠️  Ollama aún no responde, esperando más...
    timeout /t 60 /nobreak >nul
    curl -s http://localhost:11434/api/tags >nul
    if %errorlevel% equ 0 (
        echo ✅ Ollama funcionando (segundo intento)
    ) else (
        echo ❌ ERROR: Ollama no se pudo iniciar
        echo Revisa los logs: docker logs santiator_ollama
        pause
        exit /b 1
    )
)

echo 6. Iniciando Santiator Chat...
docker compose up santiator_chat -d

echo 7. Esperando que Santiator inicie...
timeout /t 10 /nobreak >nul

echo 8. Mostrando estado...
docker ps | findstr santiator

echo.
echo ==========================================
echo    ✅ SANTIATOR INICIADO CORRECTAMENTE
echo ==========================================
echo.
echo 🌐 Chat disponible en: http://localhost:5000
echo 🤖 Ollama API en: http://localhost:11434
echo.
echo 📊 Para ver logs del chat: docker logs -f santiator_chat
echo 🐳 Para ver logs de Ollama: docker logs -f santiator_ollama
echo 🛑 Para detener todo: docker compose down
echo.
pause