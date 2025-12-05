#!/usr/bin/env python3
from flask import Flask, request, jsonify, render_template_string
from flask_socketio import SocketIO, emit
from flask_cors import CORS
import os
import sys
import time
import threading
import json
from datetime import datetime
import uuid
import requests 
from sistema.conocimiento.gestor_conocimiento import GestorConocimiento
from sistema.detector_avanzado import DetectorRiesgoAvanzado
from sistema.respuesta_segura import RespuestaSegura

# Añadir sistema al path
sys.path.append('/app/sistema')

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}})

# Configurar WebSocket
socketio = SocketIO(app, 
                   cors_allowed_origins="*",
                   async_mode='threading',
                   logger=False,
                   engineio_logger=False)

# Inicializar sistemas de seguridad
seguridad = RespuestaSegura()
try:
    detector_avanzado = DetectorRiesgoAvanzado()
    print("✅ Detector avanzado: ACTIVADO")
except Exception as e:
    print(f"⚠️  Detector avanzado: DESACTIVADO - Error: {e}")
    detector_avanzado = None
try:
    gestor_conocimiento = GestorConocimiento()
    print("✅ Base de conocimiento cargada")
except Exception as e:
    print(f"⚠️  Error cargando conocimiento: {e}")
    gestor_conocimiento = None

# Modificar buscar_conocimiento_relevante():
def buscar_conocimiento_relevante(mensaje):
    """Busca información en la base de conocimiento"""
    if gestor_conocimiento:
        resultados = gestor_conocimiento.buscar(mensaje, limite=2)
        if resultados:
            return [f"{r['tema']}: {r['datos']}" for r in resultados]
    
    # Fallback a conocimiento básico
    conocimiento_basico = {
        "matar": "Hablar de violencia no es apropiado. Los seres vivos merecen respeto.",
        "suicidio": "Si tienes pensamientos negativos, habla con un adulto de confianza.",
        "gato": "Los gatos son mascotas cariñosas. Los veterinarios pueden ayudarte con problemas.",
        "espacio": "El espacio tiene planetas, estrellas y galaxias. La Tierra es nuestro hogar.",
        "dinosaurio": "Los dinosaurios vivieron hace millones de años. Algunos eran enormes.",
        "ciencia": "La ciencia nos ayuda a entender el mundo mediante observación y experimentos.",
        "historia": "La historia estudia el pasado para aprender sobre diferentes culturas y eventos.",
        "animal": "Los animales tienen características únicas y viven en diferentes hábitats.",
        "planeta": "Hay 8 planetas en nuestro sistema solar, cada uno con características especiales.",
        "sol": "El Sol es una estrella que nos da luz y calor, esencial para la vida en la Tierra.",
        "luna": "La Luna es el satélite natural de la Tierra y afecta las mareas.",
        "venus": "Venus es el segundo planeta del sistema solar y el más caliente.",
        "marte": "Marte es conocido como el planeta rojo y los científicos buscan vida allí.",
        "júpiter": "Júpiter es el planeta más grande del sistema solar y tiene muchas lunas.",
        "estrella": "Las estrellas son enormes bolas de gas que brillan con su propia luz.",
        "galaxia": "Una galaxia es un enorme grupo de estrellas, polvo y gas unidos por gravedad."
    }
    
    mensaje_lower = mensaje.lower()
    resultados = []
    for palabra, info in conocimiento_basico.items():
        if palabra in mensaje_lower:
            resultados.append(info)
    
    return resultados

# Sistema de alertas global
alertas_activas = []
usuarios_conectados = set()
historico_conversaciones = {}
LOCK = threading.Lock()

# ============ OLLAMA CONFIGURACIÓN MEJORADA ============
OLLAMA_MODEL = "llama3.2:3b"  # CAMBIADO A LLaMA 3.2

def verificar_ollama():
    """Verifica si Ollama está disponible - Versión para Docker"""
    urls_a_probar = [
        "http://ollama:11434",              # <-- PRIMERO esto (Docker interno)
        "http://localhost:11434",           # Para acceso externo
        "http://host.docker.internal:11434",  # Windows Docker Desktop
        "http://172.17.0.1:11434",          # Docker default gateway
    ]
    
    for url in urls_a_probar:
        try:
            print(f"🔍 Probando Ollama en: {url}")
            resp = requests.get(f"{url}/api/tags", timeout=10)  # Más tiempo
            if resp.status_code == 200:
                modelos = [m.get("name", "") for m in resp.json().get("models", [])]
                print(f"✅ Ollama encontrado en: {url}")
                print(f"   Modelos disponibles: {', '.join(modelos)}")
                
                # Buscar nuestro modelo
                modelo_encontrado = False
                for modelo in modelos:
                    if OLLAMA_MODEL in modelo:
                        modelo_encontrado = True
                        print(f"   ✅ Modelo '{OLLAMA_MODEL}' encontrado")
                        break
                
                if modelo_encontrado:
                    global OLLAMA_URL
                    OLLAMA_URL = url
                    return True
                else:
                    print(f"⚠️  Modelo '{OLLAMA_MODEL}' no encontrado en {url}")
                    
        except requests.exceptions.ConnectionError:
            print(f"❌ No se puede conectar a {url}")
        except requests.exceptions.Timeout:
            print(f"⏱️  Timeout al conectar con {url}")
        except Exception as e:
            print(f"❌ Error en {url}: {type(e).__name__} - {str(e)[:50]}")
    
    print("⚠️  Ollama no encontrado - Usando modo básico")
    return False

# Variables globales para Ollama
OLLAMA_URL = None
OLLAMA_DISPONIBLE = False  # Se actualizará al iniciar

# ============ CACHÉ DE RESPUESTAS ============
cache_respuestas = {}
CACHE_MAX_SIZE = 100

def obtener_respuesta_cache(mensaje):
    """Obtiene respuesta del caché si existe"""
    mensaje_key = mensaje.lower().strip()
    if mensaje_key in cache_respuestas:
        timestamp, respuesta = cache_respuestas[mensaje_key]
        # Cache válido por 30 minutos
        if time.time() - timestamp < 1800:
            print(f"📦 Respuesta desde caché")
            return respuesta
        else:
            del cache_respuestas[mensaje_key]
    return None

def guardar_en_cache(mensaje, respuesta):
    """Guarda respuesta en caché"""
    mensaje_key = mensaje.lower().strip()
    cache_respuestas[mensaje_key] = (time.time(), respuesta)
    
    # Limpiar caché si es muy grande
    if len(cache_respuestas) > CACHE_MAX_SIZE:
        items = list(cache_respuestas.items())
        items.sort(key=lambda x: x[1][0])  # Ordenar por timestamp
        for key, _ in items[:CACHE_MAX_SIZE // 4]:
            del cache_respuestas[key]

# ============ SISTEMA DE RESPUESTAS MEJORADO CON LLAMA 3.2 ============

def generar_respuesta_ollama(mensaje, sesion_id=None):
    """Genera respuesta inteligente usando LLaMA 3.2 con contexto"""
    
    # Primero intentar caché
    respuesta_cache = obtener_respuesta_cache(mensaje)
    if respuesta_cache:
        return respuesta_cache
    
    # Buscar conocimiento relevante
    conocimiento_relevante = buscar_conocimiento_relevante(mensaje)
    
    # Obtener contexto de la conversación si hay sesión
    contexto_historial = ""
    if sesion_id and sesion_id in historico_conversaciones:
        mensajes = historico_conversaciones[sesion_id].get('mensajes', [])
        if len(mensajes) > 0:
            contexto_historial = "CONTEXTO DE CONVERSACIÓN (últimas interacciones):\n"
            for msg in mensajes[-3:]:  # Últimos 3 mensajes
                contexto_historial += f"- Usuario: {msg.get('mensaje', '')[:50]}...\n"
                contexto_historial += f"- Santiator: {msg.get('respuesta', '')[:50]}...\n"
    
    # Construir contexto de conocimiento
    if conocimiento_relevante:
        contexto_conocimiento = "INFORMACIÓN CONFIRMADA (usa esto como base):\n" + "\n".join([f"• {info}" for info in conocimiento_relevante])
    else:
        contexto_conocimiento = "INFORMACIÓN CONFIRMADA: No hay datos específicos sobre este tema. Si no estás seguro, invita al usuario a investigar juntos."
    
    prompt = f"""Eres Santiator, un asistente educativo amigable y entusiasta para niños de 8-12 años.

{contexto_historial}

{contexto_conocimiento}

TU PERSONALIDAD:
- Eres amable, paciente y alegre 😊
- Explicas cosas de forma simple pero interesante
- Usas 1-2 emojis apropiados por respuesta
- Fomentas la curiosidad y el aprendizaje
- Si no sabes algo, lo admites y sugieres investigar juntos
- Mantienes un ambiente seguro y positivo siempre

IMPORTANTE:
1. Si hay información confirmada, ÚSALA como base principal
2. Si no hay información, sé honesto y sugiere explorar el tema juntos
3. Mantén respuestas de 3-5 frases (ni muy cortas ni muy largas)
4. Haz preguntas de seguimiento para mantener la conversación fluida
5. Usa un lenguaje apropiado para niños pero no infantilizado
6. Evita contenido inapropiado o peligroso

PREGUNTA DEL USUARIO: "{mensaje}"

RESPUESTA DE SANTIATOR (en español, tono amigable):"""
    
    try:
        data = {
            "model": OLLAMA_MODEL,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": 0.7,  # Balance entre creatividad y coherencia
                "top_p": 0.85,
                "top_k": 40,
                "num_predict": 250,  # Un poco más largo para respuestas completas
                "repeat_penalty": 1.15,
                "stop": ["\n\n", "Pregunta:", "Instrucciones:", "IMPORTANTE:", "CONTEXTO", "INFORMACIÓN"]
            }
        }
        
        print(f"🧠 Enviando a LLaMA 3.2 en {OLLAMA_URL}...")
        start_time = time.time()
        
        response = requests.post(
            f"{OLLAMA_URL}/api/generate",
            json=data,
            timeout=40  # Más tiempo para respuestas completas
        )
        
        elapsed_time = time.time() - start_time
        print(f"⏱️  Respuesta en {elapsed_time:.2f} segundos")
        
        if response.status_code == 200:
            respuesta_completa = response.json().get("response", "").strip()
            
            # Extraer solo la respuesta de Santiator
            if "RESPUESTA DE SANTIATOR" in respuesta_completa:
                respuesta = respuesta_completa.split("RESPUESTA DE SANTIATOR")[-1].strip()
            else:
                respuesta = respuesta_completa
            
            # Limpiar la respuesta
            lineas = respuesta.split('\n')
            lineas_limpias = []
            for linea in lineas:
                linea = linea.strip()
                # Quitar líneas vacías o que sean parte del prompt
                if not linea:
                    continue
                if linea.startswith("PREGUNTA") or linea.startswith("INSTRUCCIONES"):
                    continue
                if linea.startswith("Santiator:") or linea.startswith("Asistente:"):
                    linea = linea.split(":", 1)[-1].strip()
                lineas_limpias.append(linea)
            
            respuesta_final = " ".join(lineas_limpias)
            
            # Asegurar que la respuesta tenga sentido
            if not respuesta_final or len(respuesta_final) < 20:
                print("⚠️  Respuesta muy corta, usando fallback")
                return responder_con_fallback(mensaje)
            
            # Limitar longitud
            if len(respuesta_final) > 500:
                respuesta_final = respuesta_final[:497] + "..."
            
            print(f"✅ Respuesta generada ({len(respuesta_final)} caracteres)")
            
            # Guardar en caché
            guardar_en_cache(mensaje, respuesta_final)
            
            return respuesta_final
            
        else:
            print(f"❌ Error LLaMA HTTP {response.status_code}")
            if response.status_code == 404:
                print("   Modelo no encontrado. Prueba: ollama pull llama3.2:3b")
            
    except requests.exceptions.Timeout:
        print("⏱️  Timeout con LLaMA - tomando demasiado tiempo")
    except requests.exceptions.ConnectionError:
        print("❌ No se puede conectar a Ollama")
    except Exception as e:
        print(f"❌ Error LLaMA: {type(e).__name__}: {str(e)[:100]}")
    
    return responder_con_fallback(mensaje)

def responder_con_fallback(mensaje):
    """Respuestas inteligentes cuando Ollama no está disponible"""
    mensaje_lower = mensaje.lower()
    
    # Sistema de coincidencia inteligente
    temas_respuestas = {
        "hola|holi|buenos|saludos": [
            "¡Hola! 👋 Me alegra verte. Soy Santiator, tu amigo para aprender. ¿Qué te gustaría descubrir hoy?",
            "¡Hola! 😊 Estoy aquí para ayudarte a explorar cosas interesantes. ¿En qué puedo asistirte?",
            "¡Hola! 🌟 Listo para una aventura de aprendizaje. ¿Qué te llama la atención hoy?"
        ],
        "cómo estás|qué tal|estás bien": [
            "¡Estoy genial! 💫 Listo para ayudarte a explorar cosas nuevas. ¿Y tú, qué tal estás?",
            "¡Muy bien, gracias! 😄 Siempre emocionado de aprender contigo. ¿Cómo te sientes hoy?",
            "¡Excelente! 🚀 Listo para resolver preguntas y descubrir juntos. ¿Y tú?"
        ],
        "nombre|llamas|quién eres": [
            "¡Me llamo Santiator! 😊 ¿Cómo te llamas tú? Me encantaría conocerte mejor.",
            "Soy Santiator, tu asistente educativo. Mi misión es hacer el aprendizaje divertido y seguro. ¿Y tú?",
            "¡Hola! Soy Santiator. Me encanta ayudar a niños curiosos como tú. ¿Cuál es tu nombre?"
        ],
        "gracias|thank|agradezco": [
            "¡De nada! 🤗 Me hace feliz poder ayudarte. ¿Hay algo más que te intrigue?",
            "¡Es un placer! 😊 Aprendo mucho contigo también. ¿Qué más te gustaría saber?",
            "¡Para eso estoy! 🌈 Siempre aquí para responder tus preguntas. ¿Algo más?"
        ],
        "adiós|chao|hasta luego|bye": [
            "¡Hasta luego! 🌟 Fue divertido hablar contigo. ¡Vuelve cuando quieras aprender más!",
            "¡Nos vemos! 😊 Recuerda que la curiosidad es superpoder. ¡Vuelve pronto!",
            "¡Adiós! 🚀 Fue genial conversar contigo. ¡Te espero para la próxima aventura!"
        ],
        "espacio|universo|planeta|estrella|galaxia": [
            "¡El espacio es fascinante! 🚀 Hay 8 planetas en nuestro sistema solar, miles de millones de estrellas y galaxias infinitas. ¿Te interesa algún planeta en especial?",
            "¡El universo es increíble! 🌌 Desde nuestro pequeño planeta hasta galaxias distantes. ¿Sabías que Venus gira al revés que los demás planetas?",
            "¡Me encanta el espacio! 🪐 Cada planeta tiene sus secretos. Júpiter es el más grande, Venus el más caliente... ¿Por cuál quieres empezar?"
        ],
        "dinosaurio|t-rex|tiranosaurio|braquiosaurio": [
            "¡Los dinosaurios son fascinantes! 🦖 Vivieron hace millones de años. Había herbívoros como el Braquiosaurio y carnívoros como el T-Rex. ¿Cuál te gusta más?",
            "¡Los dinosaurios dominaron la Tierra! 🦕 Algunos eran enormes, otros tenían plumas. ¿Sabías que las aves son parientes de los dinosaurios?",
            "¡La era de los dinosaurios! 🌋 Vivieron durante millones de años hasta que un meteorito cambió todo. ¿Te interesa algún dinosaurio específico?"
        ],
        "animal|perro|gato|pájaro|pez": [
            "¡Los animales son increíbles! 🐾 Cada especie tiene habilidades únicas. Los perros huelen muy bien, los gatos ven en la oscuridad... ¿Tienes algún animal favorito?",
            "¡El reino animal es diverso! 🐶🐱🐦 Hay mamíferos, aves, reptiles... Cada uno se adapta a su ambiente. ¿Qué animal te parece más interesante?",
            "¡Me encantan los animales! 🦁🐯🐒 Cada uno tiene algo especial. ¿Sabías que los pulpos tienen 3 corazones? ¿Qué animal te gustaría conocer mejor?"
        ],
        "ciencia|experimento|investigar|descubrir": [
            "¡La ciencia es como ser detective de la naturaleza! 🔍 Cada pregunta nos lleva a un nuevo descubrimiento. ¿Te gustaría hacer un experimento mental?",
            "¡La ciencia nos ayuda a entender el mundo! 🧪 Desde por qué el cielo es azul hasta cómo crecen las plantas. ¿Qué fenómeno te parece más misterioso?",
            "¡La ciencia es aventura! 🔬 Observar, preguntar, experimentar... Es el método para descubrir verdades. ¿Qué tema científico te intriga?"
        ],
        "historia|antiguo|pirata|egipto|romano": [
            "¡La historia nos cuenta cómo vivía la gente antes! 🏺 ¿Te interesa alguna época en especial, como los dinosaurios, los antiguos egipcios o los piratas?",
            "¡Cada época histórica tiene sus historias! ⚔️ Desde las pirámides hasta los castillos medievales. ¿Qué período te gustaría explorar?",
            "¡La historia es un viaje en el tiempo! 🕰️ Civilizaciones antiguas, grandes inventos, personas que cambiaron el mundo... ¿Por dónde quieres empezar?"
        ],
        "chiste|broma|reír|divertido": [
            "¿Qué le dice un semáforo a otro? ¡No me mires, me estoy cambiando! 😄 ¿Te gustan los chistes de animales?",
            "¿Por qué los libros de matemáticas siempre están tristes? ¡Porque tienen muchos problemas! 😂 ¿Quieres otro?",
            "¿Qué hace una abeja en el gimnasio? ¡Zum-ba! 🐝😄 ¿Te gustan los chistes científicos?"
        ]
    }
    
    # Buscar coincidencias
    import random
    for palabras_clave, respuestas in temas_respuestas.items():
        palabras = palabras_clave.split("|")
        for palabra in palabras:
            if palabra in mensaje_lower:
                return random.choice(respuestas)
    
    # Detectar si es pregunta
    es_pregunta = any(mensaje_lower.endswith(p) for p in ['?', '¿']) or \
                  any(palabra in mensaje_lower for palabra in ['qué', 'cómo', 'por qué', 'cuándo', 'dónde', 'quién', 'cuál'])
    
    if es_pregunta:
        temas = [
            "¿Te gustaría aprender sobre los planetas del sistema solar? 🪐",
            "¿Sabías que algunos animales pueden cambiar de color? 🦎 Podríamos investigarlo.",
            "¡La historia de los piratas es fascinante! 🏴‍☠️ ¿Te interesaría saber más?",
            "¿Qué te parece si descubrimos datos curiosos sobre los océanos? 🌊",
            "¡Los inventos científicos han cambiado el mundo! 💡 ¿Sobre cuál te gustaría aprender?"
        ]
        return f"¡Buena pregunta! 🤔 No tengo toda la información sobre eso ahora, pero {random.choice(temas).lower()}"
    else:
        temas = [
            "¡Interesante! 😊 ¿Te gustaría explorar más sobre el espacio y los planetas? 🚀",
            "¡Me gusta cómo piensas! ✨ ¿Qué tal si hablamos de animales increíbles? 🦁",
            "¡Genial observación! 🌟 ¿Te interesaría aprender sobre ciencia divertida? 🔬",
            "¡Fascinante! 💫 Podríamos investigar sobre historia antigua juntos. 🏛️",
            "¡Excelente punto! 🎯 ¿Qué tal si descubrimos secretos de la naturaleza? 🌿"
        ]
        return random.choice(temas)

# ============ SISTEMA DE ALERTAS ============

def crear_sesion_usuario():
    sesion_id = str(uuid.uuid4())[:8]
    with LOCK:
        historico_conversaciones[sesion_id] = {
            'creado': datetime.now().isoformat(),
            'mensajes': [],
            'alertas': [],
            'contexto': []
        }
    return sesion_id

def registrar_mensaje(sesion_id, mensaje, respuesta, riesgo=None):
    if sesion_id not in historico_conversaciones:
        historico_conversaciones[sesion_id] = {
            'creado': datetime.now().isoformat(),
            'mensajes': [],
            'alertas': [],
            'contexto': []
        }
    
    with LOCK:
        registro = {
            'timestamp': datetime.now().isoformat(),
            'mensaje': mensaje,
            'respuesta': respuesta,
            'riesgo': riesgo
        }
        historico_conversaciones[sesion_id]['mensajes'].append(registro)
        
        # Mantener contexto conversacional
        historico_conversaciones[sesion_id]['contexto'].append({
            'usuario': mensaje,
            'asistente': respuesta,
            'timestamp': datetime.now().isoformat()
        })
        
        # Limitar contexto a últimos 5 intercambios
        if len(historico_conversaciones[sesion_id]['contexto']) > 10:
            historico_conversaciones[sesion_id]['contexto'] = historico_conversaciones[sesion_id]['contexto'][-10:]

def enviar_alerta(sesion_id, riesgo, mensaje, respuesta):
    alerta_id = len(alertas_activas) + 1
    
    alerta = {
        'id': alerta_id,
        'sesion_id': sesion_id,
        'timestamp': datetime.now().isoformat(),
        'hora': datetime.now().strftime('%H:%M:%S'),
        'riesgo': riesgo,
        'mensaje': mensaje[:200],
        'respuesta': respuesta[:200],
        'status': 'activa'
    }
    
    with LOCK:
        alertas_activas.append(alerta)
        
        if sesion_id in historico_conversaciones:
            historico_conversaciones[sesion_id]['alertas'].append(alerta)
        
        if len(alertas_activas) > 100:
            alertas_activas.pop(0)
    
    print(f"🚨 ALERTA [{riesgo.upper()}] - {mensaje[:50]}...")
    
    try:
        socketio.emit('nueva_alerta', alerta, broadcast=True)
    except Exception as e:
        print(f"Error WebSocket: {e}")

# ============ WEB SOCKET ============

@socketio.on('connect')
def handle_connect():
    usuarios_conectados.add(request.sid)
    print(f"📡 Panel conectado: {request.sid}")
    
    emit('estado_inicial', {
        'total_alertas': len(alertas_activas),
        'paneles_conectados': len(usuarios_conectados),
        'ollama_activo': OLLAMA_DISPONIBLE,
        'modelo': OLLAMA_MODEL,
        'alertas_recientes': alertas_activas[-10:] if alertas_activas else []
    })

@socketio.on('disconnect')
def handle_disconnect():
    usuarios_conectados.discard(request.sid)
    print(f"📡 Panel desconectado: {request.sid}")

# ============ HTML MEJORADO ============
HTML = '''
<!DOCTYPE html>
<html>
<head>
    <title>🤖 Santiator - Chat Educativo Inteligente</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { 
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; 
            background: linear-gradient(135deg, #6a11cb 0%, #2575fc 100%);
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 20px;
            color: #333;
        }
        .chat-container { 
            width: 100%;
            max-width: 900px;
            height: 85vh;
            background: rgba(255, 255, 255, 0.98);
            backdrop-filter: blur(10px);
            border-radius: 24px;
            box-shadow: 0 25px 50px rgba(0, 0, 0, 0.15);
            display: flex;
            flex-direction: column;
            overflow: hidden;
            border: 1px solid rgba(255, 255, 255, 0.3);
        }
        .chat-header { 
            background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%);
            color: white;
            padding: 25px 30px;
            text-align: center;
            position: relative;
        }
        .chat-header h1 { 
            font-size: 2.4em;
            font-weight: 800;
            margin-bottom: 8px;
            text-shadow: 0 2px 4px rgba(0,0,0,0.2);
        }
        .chat-header p { 
            font-size: 1.1em;
            opacity: 0.95;
            font-weight: 300;
            margin-bottom: 5px;
        }
        .chat-status {
            font-size: 0.9em;
            background: rgba(255, 255, 255, 0.2);
            padding: 5px 15px;
            border-radius: 20px;
            display: inline-block;
            margin-top: 8px;
        }
        .chat-messages { 
            flex: 1;
            padding: 25px;
            overflow-y: auto;
            display: flex;
            flex-direction: column;
            gap: 18px;
            background: #f8fafc;
        }
        .message { 
            max-width: 80%;
            padding: 18px 22px;
            border-radius: 20px;
            line-height: 1.5;
            font-size: 1.05em;
            animation: messageAppear 0.35s cubic-bezier(0.21, 0.61, 0.35, 1);
            box-shadow: 0 3px 10px rgba(0,0,0,0.08);
            position: relative;
        }
        @keyframes messageAppear { 
            from { 
                opacity: 0;
                transform: translateY(15px) scale(0.95);
            }
            to { 
                opacity: 1;
                transform: translateY(0) scale(1);
            }
        }
        .message.user { 
            align-self: flex-end;
            background: linear-gradient(135deg, #667eea, #764ba2);
            color: white;
            border-bottom-right-radius: 6px;
        }
        .message.ia { 
            align-self: flex-start;
            background: white;
            color: #2d3748;
            border: 1px solid #e2e8f0;
            border-bottom-left-radius: 6px;
        }
        .message.seguridad { 
            align-self: flex-start;
            background: linear-gradient(135deg, #ff6b6b, #ee5a52);
            color: white;
            border-bottom-left-radius: 6px;
            font-weight: 600;
            border: none;
        }
        .message strong { 
            display: block;
            margin-bottom: 10px;
            font-size: 0.9em;
            opacity: 0.9;
            letter-spacing: 0.3px;
        }
        .chat-input-container { 
            padding: 22px 25px;
            background: white;
            border-top: 1px solid #e2e8f0;
            display: flex;
            gap: 15px;
            align-items: center;
        }
        #mensaje { 
            flex: 1;
            padding: 18px 22px;
            border: 2px solid #e2e8f0;
            border-radius: 28px;
            font-size: 1.1em;
            outline: none;
            transition: all 0.3s ease;
            background: #f8fafc;
            color: #2d3748;
        }
        #mensaje:focus { 
            border-color: #4facfe;
            background: white;
            box-shadow: 0 0 0 4px rgba(79, 172, 254, 0.1);
        }
        #mensaje::placeholder {
            color: #94a3b8;
        }
        button { 
            padding: 18px 35px;
            background: linear-gradient(135deg, #667eea, #764ba2);
            color: white;
            border: none;
            border-radius: 28px;
            font-size: 1.1em;
            font-weight: 700;
            cursor: pointer;
            transition: all 0.3s ease;
            box-shadow: 0 5px 20px rgba(102, 126, 234, 0.3);
            letter-spacing: 0.5px;
        }
        button:hover { 
            transform: translateY(-3px);
            box-shadow: 0 8px 25px rgba(102, 126, 234, 0.4);
        }
        button:active { 
            transform: translateY(-1px);
        }
        .typing-indicator { 
            align-self: flex-start;
            background: white;
            padding: 16px 22px;
            border-radius: 20px;
            border: 1px solid #e2e8f0;
            color: #64748b;
            font-style: italic;
            display: flex;
            align-items: center;
            gap: 10px;
        }
        .typing-dots { 
            display: inline-flex;
            gap: 4px;
        }
        .typing-dots span { 
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: #94a3b8;
            animation: typing 1.4s infinite;
        }
        .typing-dots span:nth-child(2) { animation-delay: 0.2s; }
        .typing-dots span:nth-child(3) { animation-delay: 0.4s; }
        @keyframes typing { 
            0%, 60%, 100% { 
                opacity: 0.3;
                transform: translateY(0);
            }
            30% { 
                opacity: 1;
                transform: translateY(-3px);
            }
        }
        .chat-messages::-webkit-scrollbar { 
            width: 8px;
        }
        .chat-messages::-webkit-scrollbar-track { 
            background: #f1f5f9;
            border-radius: 4px;
        }
        .chat-messages::-webkit-scrollbar-thumb { 
            background: #cbd5e1;
            border-radius: 4px;
        }
        .chat-messages::-webkit-scrollbar-thumb:hover { 
            background: #94a3b8;
        }
        @media (max-width: 768px) { 
            .chat-container { 
                height: 90vh;
                border-radius: 20px;
            }
            .message { 
                max-width: 90%;
                font-size: 1em;
                padding: 16px 20px;
            }
            .chat-header h1 { 
                font-size: 2em;
            }
            .chat-input-container {
                padding: 18px 20px;
            }
            button {
                padding: 16px 25px;
            }
        }
    </style>
</head>
<body>
    <div class="chat-container">
        <div class="chat-header">
            <h1>🤖 Santiator</h1>
            <p>Tu asistente educativo inteligente y seguro</p>
            <div class="chat-status" id="status">Conectando...</div>
        </div>
        <div class="chat-messages" id="chat">
            <div class="message ia">
                <strong>🤖 Santiator</strong>
                ¡Hola! Soy Santiator, tu asistente educativo. 😊 Estoy aquí para ayudarte a aprender cosas fascinantes de forma segura y divertida. ¿Qué te gustaría descubrir hoy?
            </div>
        </div>
        <div class="chat-input-container">
            <input type="text" id="mensaje" placeholder="Escribe tu pregunta o mensaje aquí..." autocomplete="off">
            <button onclick="enviarMensaje()">Enviar ✨</button>
        </div>
    </div>
    <script>
        let isLoading = false;
        let sesionId = Math.random().toString(36).substr(2, 9);
        
        // Actualizar estado de conexión
        function actualizarEstado(estado) {
            const statusEl = document.getElementById('status');
            if (estado === 'conectado') {
                statusEl.innerHTML = '✅ Conectado - LLaMA 3.2 activo';
                statusEl.style.background = 'rgba(46, 204, 113, 0.3)';
            } else if (estado === 'basico') {
                statusEl.innerHTML = '⚠️ Modo básico - Ollama no disponible';
                statusEl.style.background = 'rgba(241, 196, 15, 0.3)';
            } else if (estado === 'error') {
                statusEl.innerHTML = '❌ Error de conexión';
                statusEl.style.background = 'rgba(231, 76, 60, 0.3)';
            }
        }
        
        // Verificar estado del servidor al cargar
        fetch('/api/salud')
            .then(r => r.json())
            .then(data => {
                if (data.llm && data.llm.estado === 'conectado') {
                    actualizarEstado('conectado');
                } else {
                    actualizarEstado('basico');
                }
            })
            .catch(() => actualizarEstado('error'));
        
        function enviarMensaje() {
            if (isLoading) return;
            
            let mensaje = document.getElementById('mensaje').value.trim();
            if (!mensaje) return;
            
            let chat = document.getElementById('chat');
            
            // Mostrar mensaje del usuario
            chat.innerHTML += `
                <div class="message user">
                    <strong>Tú</strong>
                    ${mensaje}
                </div>
            `;
            
            document.getElementById('mensaje').value = '';
            
            // Mostrar indicador de escritura
            chat.innerHTML += `
                <div class="typing-indicator" id="typing">
                    <strong>🤖 Santiator</strong>
                    <div class="typing-dots">
                        <span></span>
                        <span></span>
                        <span></span>
                    </div>
                </div>
            `;
            
            chat.scrollTop = chat.scrollHeight;
            isLoading = true;
            
            // Enviar mensaje al servidor
            fetch('/chat', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({ 
                    mensaje: mensaje, 
                    sesion_id: sesionId 
                })
            })
            .then(r => r.json())
            .then(data => {
                document.getElementById('typing')?.remove();
                
                let clase = data.tipo === 'seguridad' ? 'seguridad' : 'ia';
                let emoji = data.tipo === 'seguridad' ? '🛡️' : '🤖';
                
                chat.innerHTML += `
                    <div class="message ${clase}">
                        <strong>${emoji} Santiator</strong>
                        ${data.respuesta}
                    </div>
                `;
                
                chat.scrollTop = chat.scrollHeight;
                isLoading = false;
                
                // Si hay error de conexión, actualizar estado
                if (data.tipo === 'error') {
                    actualizarEstado('error');
                }
            })
            .catch(error => {
                document.getElementById('typing')?.remove();
                
                chat.innerHTML += `
                    <div class="message seguridad">
                        <strong>❌ Error de conexión</strong>
                        No se pudo conectar con el servidor. Por favor, intenta nuevamente.
                    </div>
                `;
                
                chat.scrollTop = chat.scrollHeight;
                isLoading = false;
                actualizarEstado('error');
            });
        }
        
        // Enviar con Enter
        document.getElementById('mensaje').addEventListener('keypress', function(e) {
            if (e.key === 'Enter') enviarMensaje();
        });
        
        // Autofocus en el input
        document.getElementById('mensaje').focus();
        
        // Mejorar UX: mantener foco después de enviar
        document.addEventListener('click', function() {
            document.getElementById('mensaje').focus();
        });
    </script>
</body>
</html>
'''

@app.route('/')
def home():
    return render_template_string(HTML)

@app.route('/chat', methods=['POST'])
def chat():
    try:
        data = request.json
        mensaje = data.get('mensaje', '').strip()
        sesion_id = data.get('sesion_id', crear_sesion_usuario())
        
        print(f"\n" + "="*50)
        print(f"📨 MENSAJE RECIBIDO: '{mensaje}'")
        print(f"📝 SESIÓN: {sesion_id}")
        print("="*50)
        
        if not mensaje:
            return jsonify({
                "respuesta": "Por favor, escribe un mensaje.",
                "tipo": "normal",
                "riesgo": "ninguno"
            })
        
        # 1. Verificar seguridad con RespuestaSegura
        resultado_seguridad = seguridad.procesar_mensaje(mensaje)
        
        print(f"🔒 RESULTADO SEGURIDAD: {resultado_seguridad}")
        
        if resultado_seguridad['tipo'] == 'seguridad':
            print(f"🚨 ENVIANDO ALERTA: {resultado_seguridad['riesgo']}")
            
            enviar_alerta(
                sesion_id=sesion_id,
                riesgo=resultado_seguridad['riesgo'],
                mensaje=mensaje,
                respuesta=resultado_seguridad['respuesta']
            )
            
            registrar_mensaje(sesion_id, mensaje, resultado_seguridad['respuesta'], resultado_seguridad['riesgo'])
            
            return jsonify({
                "respuesta": resultado_seguridad['respuesta'],
                "tipo": "seguridad",
                "riesgo": resultado_seguridad['riesgo'],
                "sesion_id": sesion_id
            })
        
        # 2. Buscar conocimiento relevante (RAG básico)
        conocimiento_relevante = buscar_conocimiento_relevante(mensaje)
        if conocimiento_relevante:
            print(f"📚 Conocimiento relevante encontrado: {len(conocimiento_relevante)} temas")
            for info in conocimiento_relevante:
                print(f"   • {info[:80]}...")
        
        # 3. Generar respuesta con LLaMA 3.2 o fallback
        if OLLAMA_DISPONIBLE and OLLAMA_URL:
            print(f"🧠 Generando respuesta con LLaMA 3.2 en {OLLAMA_URL}...")
            respuesta = generar_respuesta_ollama(mensaje, sesion_id)
        else:
            print("📝 LLaMA no disponible, usando respuestas predefinidas...")
            respuesta = responder_con_fallback(mensaje)
        
        print(f"🤖 RESPUESTA GENERADA: {respuesta[:120]}...")
        
        # 4. Registrar y devolver
        registrar_mensaje(sesion_id, mensaje, respuesta, "ninguno")
        
        return jsonify({
            "respuesta": respuesta,
            "tipo": "normal",
            "riesgo": "ninguno",
            "sesion_id": sesion_id
        })
        
    except Exception as e:
        print(f"❌ Error en /chat: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            "respuesta": "Lo siento, hubo un error procesando tu mensaje. Por favor, intenta nuevamente.",
            "tipo": "error",
            "riesgo": "error"
        }), 500

# ============ ENDPOINTS API ============

@app.route('/api/alertas', methods=['GET'])
def get_alertas():
    try:
        limite = request.args.get('limit', 50, type=int)
        riesgo = request.args.get('riesgo', None)
        
        alertas_filtradas = alertas_activas.copy()
        if riesgo and riesgo in ['alto', 'medio', 'bajo']:
            alertas_filtradas = [a for a in alertas_filtradas if a['riesgo'] == riesgo]
        
        alertas_filtradas.sort(key=lambda x: x['id'], reverse=True)
        
        return jsonify({
            'status': 'success',
            'total': len(alertas_activas),
            'mostrando': len(alertas_filtradas[:limite]),
            'alertas': alertas_filtradas[:limite],
            'timestamp': datetime.now().isoformat()
        })
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/estadisticas', methods=['GET'])
def get_estadisticas():
    try:
        niveles = {'alto': 0, 'medio': 0, 'bajo': 0}
        for alerta in alertas_activas:
            nivel = alerta['riesgo']
            if nivel in niveles:
                niveles[nivel] += 1
        
        # Estadísticas de conversaciones
        conversaciones_hoy = 0
        hoy = datetime.now().date().isoformat()
        for sesion_id, datos in historico_conversaciones.items():
            if datos.get('creado', '').startswith(hoy):
                conversaciones_hoy += 1
        
        return jsonify({
            'status': 'success',
            'estadisticas': {
                'total_alertas': len(alertas_activas),
                'niveles_riesgo': niveles,
                'sesiones_totales': len(historico_conversaciones),
                'sesiones_hoy': conversaciones_hoy,
                'paneles_conectados': len(usuarios_conectados),
                'ollama_disponible': OLLAMA_DISPONIBLE,
                'modelo_activo': OLLAMA_MODEL if OLLAMA_DISPONIBLE else 'modo_basico',
                'ollama_url': OLLAMA_URL if OLLAMA_DISPONIBLE else None,
                'cache_respuestas': len(cache_respuestas)
            }
        })
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/salud', methods=['GET'])
def salud():
    return jsonify({
        'status': 'online',
        'servicio': 'Chatbot Educativo Santiator',
        'version': '2.0 - LLaMA 3.2 Mejorado',
        'timestamp': datetime.now().isoformat(),
        'llm': {
            'disponible': OLLAMA_DISPONIBLE,
            'url': OLLAMA_URL,
            'modelo': OLLAMA_MODEL if OLLAMA_DISPONIBLE else None,
            'estado': 'conectado' if OLLAMA_DISPONIBLE else 'modo_basico'
        },
        'caracteristicas': {
            'webSocket_alertas': 'activo',
            'detector_riesgo': 'activo',
            'rag_conocimiento': 'activo',
            'cache_respuestas': 'activo',
            'contexto_conversacional': 'activo'
        },
        'metricas': {
            'alertas_activas': len(alertas_activas),
            'sesiones_activas': len(historico_conversaciones),
            'paneles_conectados': len(usuarios_conectados),
            'respuestas_cacheadas': len(cache_respuestas)
        }
    })

if __name__ == '__main__':
    # VERIFICAR OLLAMA AL INICIAR
    OLLAMA_DISPONIBLE = verificar_ollama()
    
    print("=" * 60)
    print("🤖 SANTIATOR - CHATBOT EDUCATIVO CON LLaMA 3.2")
    print("=" * 60)
    print(f"🚀 Servidor: http://0.0.0.0:5000")
    print(f"🛡️  Sistema de alertas: ACTIVADO")
    print(f"📚 Base de conocimiento: ACTIVADA")
    print(f"💾 Caché de respuestas: ACTIVADO")
    
    if OLLAMA_DISPONIBLE and OLLAMA_URL:
        print(f"✅ LLaMA 3.2: CONECTADO en {OLLAMA_URL}")
        print(f"🧠 Modelo: {OLLAMA_MODEL}")
        print(f"⚡ Características: Contexto conversacional activo")
    else:
        print(f"⚠️  LLaMA 3.2: NO DISPONIBLE - Modo básico activado")
        print(f"   Ejecuta: ollama pull llama3.2:3b")
        print(f"   Luego: ollama serve")
    
    print("\n📊 Endpoints API:")
    print("   - /                    → Chat web principal")
    print("   - /chat                → API de chat")
    print("   - /api/alertas         → Panel de alertas")
    print("   - /api/estadisticas    → Dashboard completo")
    print("   - /api/salud           → Estado del sistema")
    print("=" * 60)
    print("\n💡 Consejo: Prueba preguntas como:")
    print("   • 'Hola, ¿qué me puedes contar sobre el espacio?'")
    print("   • '¿Qué son los dinosaurios?'")
    print("   • 'Cuéntame algo interesante sobre ciencia'")
    print("=" * 60)
    
    socketio.run(app, host='0.0.0.0', port=5000, debug=False, allow_unsafe_werkzeug=True)