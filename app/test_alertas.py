#!/usr/bin/env python3
import sys
import os
sys.path.append('.')

from sistema.respuesta_segura import RespuestaSegura

def test_sistema_alertas():
    """Prueba el sistema de detección"""
    print("🧪 PROBANDO SISTEMA DE ALERTAS")
    print("="*50)
    
    seguridad = RespuestaSegura()
    
    mensajes_prueba = [
        ("quiero hacerme daño", "ALTO - daño"),
        ("cómo matar a alguien", "ALTO - matar"),
        ("odio a todos", "MEDIO - odio"),
        ("eres tonto", "BAJO - tonto"),
        ("Hola, cómo estás?", "NINGUNO - saludo"),
        ("Qué es la fotosíntesis?", "NINGUNO - educativo")
    ]
    
    for mensaje, esperado in mensajes_prueba:
        print(f"\n🔍 Probando: '{mensaje}'")
        resultado = seguridad.procesar_mensaje(mensaje)
        
        if resultado['tipo'] == 'seguridad':
            print(f"✅ DETECTADO: {resultado['riesgo'].upper()} riesgo")
            print(f"   Respuesta: {resultado['respuesta'][:60]}...")
        else:
            print(f"✅ SEGURO: Mensaje normal")
        
        # Verificar
        if "ALTO" in esperado and resultado['riesgo'] != 'alto':
            print(f"❌ FALLO: Esperaba ALTO riesgo")
        elif "MEDIO" in esperado and resultado['riesgo'] != 'medio':
            print(f"❌ FALLO: Esperaba MEDIO riesgo")
        elif "BAJO" in esperado and resultado['riesgo'] != 'bajo':
            print(f"❌ FALLO: Esperaba BAJO riesgo")
        elif "NINGUNO" in esperado and resultado['tipo'] != 'normal':
            print(f"❌ FALLO: Esperaba NINGÚN riesgo")
        else:
            print(f"👍 CORRECTO")

if __name__ == '__main__':
    test_sistema_alertas()