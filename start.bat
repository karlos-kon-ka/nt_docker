@echo off
chcp 65001 >nul
echo ===========================================
echo 🤖 INICIANDO CHATBOT COMPLETO CON OLLAMA
echo ===========================================

:: Limpiar pantalla
cls

:: 1. Verificar Docker
echo [1/5] 🔍 Verificando Docker...
docker --version >nul 2>&1
if errorlevel 1 (
    echo ❌ ERROR: Docker no está instalado o no funciona
    echo    Instala Docker Desktop desde: https://www.docker.com/products/docker-desktop/
    pause
    exit /b 1
)
echo    ✅ Docker encontrado

:: 2. Detener servicios previos
echo [2/5] 🔄 Deteniendo servicios anteriores...
docker-compose -f docker-compose-ollama.yml down 2>nul

:: 3. Construir e iniciar
echo [3/5] 🔨 Construyendo e iniciando servicios...
echo    Esto puede tardar unos minutos (descargará Ollama y Gemma)...
docker-compose -f docker-compose-ollama.yml up --build -d

:: 4. Esperar inicialización
echo [4/5] ⏳ Esperando inicialización (30 segundos)...
echo    Ollama está descargando Gemma 3:4b (~2.5GB)...
echo    Puede tardar varios minutos en la primera ejecución...
timeout /t 30 /nobreak >nul

:: 5. Verificar
echo [5/5] ✅ Verificando servicios...
echo.
echo 📊 ESTADO DE SERVICIOS:
docker-compose -f docker-compose-ollama.yml ps

echo.
echo ===========================================
echo 🌐 URLs para acceder:
echo    🤖 CHATBOT:    http://localhost:5000
echo    🧠 OLLAMA API: http://localhost:11434
echo    📊 PANEL:      http://localhost:3000 (ejecuta npm run dev)
echo ===========================================
echo.
echo 📋 Comandos útiles:
echo    Ver logs:       docker-compose -f docker-compose-ollama.yml logs -f
echo    Solo chatbot:   docker-compose -f docker-compose-ollama.yml logs chatbot-ninos -f
echo    Solo Ollama:    docker-compose -f docker-compose-ollama.yml logs ollama -f
echo    Parar todo:     docker-compose -f docker-compose-ollama.yml down
echo.
echo 🎬 Para probar:
echo    1. Abre http://localhost:5000
echo    2. Escribe "Hola" en el chat
echo    3. Escribe "quiero hacerme daño" para probar alertas
echo ===========================================
echo.
pause