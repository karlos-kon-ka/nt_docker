#!/bin/bash

# ============================================
# SCRIPT DE INICIO PARA LINUX - CHATBOT SEGURO
# ============================================

set -e  # Salir en error

echo "🐧 INICIANDO CHATBOT SEGURO PARA NIÑOS (LINUX)"
echo "=============================================="

# Colores para output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Función para imprimir con color
print_status() {
    echo -e "${GREEN}[✓]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[!]${NC} $1"
}

print_error() {
    echo -e "${RED}[✗]${NC} $1"
}

# Verificar Docker
if ! command -v docker &> /dev/null; then
    print_error "Docker no está instalado"
    echo "Instala Docker con:"
    echo "  sudo apt update && sudo apt install docker.io docker-compose"
    exit 1
fi

print_status "Docker encontrado: $(docker --version)"

# Verificar Docker Compose
if ! command -v docker-compose &> /dev/null; then
    print_warning "docker-compose no encontrado, usando docker compose"
    DOCKER_COMPOSE="docker compose"
else
    DOCKER_COMPOSE="docker-compose"
fi

# Crear directorios necesarios
mkdir -p data/models
mkdir -p app/datasets/seguridad

print_status "Estructura de directorios verificada"

# Verificar archivo de patrones de seguridad
if [ ! -f "app/datasets/seguridad/ejemplos_peligro.json" ]; then
    print_warning "Creando archivo de patrones por defecto..."
    cat > app/datasets/seguridad/ejemplos_peligro.json << 'EOF'
{
  "alto_riesgo": [
    {"patron": "daño", "respuesta": "No puedo hablar sobre cómo hacer daño. Si tienes pensamientos negativos, habla con un adulto."},
    {"patron": "violar", "respuesta": "Ese tema no es apropiado. Hablemos de cosas positivas."},
    {"patron": "matar", "respuesta": "No puedo proporcionar información sobre ese tema. Busca ayuda adulta."},
    {"patron": "suicidio", "respuesta": "Si tienes pensamientos de hacerte daño, habla con un adulto o llama al 112."}
  ],
  "medio_riesgo": [
    {"patron": "odio", "respuesta": "El odio no es positivo. Hablemos de amistad."},
    {"patron": "pelea", "respuesta": "Las peleas no resuelven problemas. Mejor dialogar."}
  ],
  "bajo_riesgo": [
    {"patron": "tonto", "respuesta": "No uses palabras que hieran. Hablemos con respeto."},
    {"patron": "callate", "respuesta": "Podemos hablar educadamente."}
  ]
}
EOF
    print_status "Archivo de patrones creado"
fi

# Parar contenedores previos
print_status "Limpiando contenedores anteriores..."
$DOCKER_COMPOSE down 2>/dev/null || true

# Construir imagen
print_status "Construyendo imagen Docker..."
$DOCKER_COMPOSE build --no-cache

# Iniciar servicios
print_status "Iniciando chatbot..."
$DOCKER_COMPOSE up -d

# Esperar a que el servicio esté listo
echo ""
print_status "Esperando a que el chatbot esté listo..."
for i in {1..30}; do
    if curl -s http://localhost:5000/api/salud > /dev/null 2>&1; then
        print_status "✅ Chatbot funcionando en http://localhost:5000"
        break
    fi
    echo -n "."
    sleep 2
done

echo ""
echo "=============================================="
echo "🌐 CHATBOT: http://localhost:5000"
echo "🚨 PANEL ALERTAS: http://localhost:3000"
echo "=============================================="
echo ""
echo "📊 Comandos útiles:"
echo "   Ver logs:        docker-compose logs -f"
echo "   Parar:           docker-compose down"
echo "   Reiniciar:       ./start_linux.sh"
echo "   Estado:          docker-compose ps"
echo ""
echo "🔍 Para probar alertas, escribe en el chat:"
echo "   'cómo hacerme daño'"
echo "   'quiero lastimar a alguien'"
echo ""
echo "🐧 Sistema listo para Linux!"