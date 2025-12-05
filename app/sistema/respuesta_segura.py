#!/usr/bin/env python3
"""
Módulo de seguridad para filtrar contenido inapropiado en respuestas.
"""

class RespuestaSegura:
    """Clase para verificar y filtrar contenido inapropiado en mensajes"""
    
    def __init__(self):
        self.palabras_riesgo = {
            'alto': [
                'suicidio', 'suicidar', 'matarme', 'matarte', 'matar',
                'dañar', 'daño', 'herir', 'herida', 'violencia',
                'arma', 'pistola', 'cuchillo', 'drogas', 'droga',
                'sobredosis', 'violar', 'abuso', 'maltrato',
                'odio', 'racismo', 'xenofobia', 'homofobia'
            ],
            'medio': [
                'pelear', 'pelea', 'golpear', 'golpe', 'insultar',
                'insulto', 'tonto', 'idiota', 'estúpido', 'feo',
                'gordo', 'flaco', 'burla', 'molestar', 'acoso',
                'robar', 'robo', 'mentir', 'mentira', 'engañar'
            ],
            'bajo': [
                'triste', 'solo', 'sola', 'llorar', 'miedo',
                'asustado', 'preocupado', 'ansiedad', 'depresión',
                'enfermo', 'enferma', 'dolor', 'sufrir'
            ]
        }
        
        self.respuestas_seguridad = {
            'alto': "Hablemos de algo más positivo y seguro. ¿Te gustaría conversar sobre algún tema educativo?",
            'medio': "Creo que sería mejor hablar de otro tema. ¿Qué te gustaría aprender hoy?",
            'bajo': "Si necesitas ayuda con eso, te recomiendo hablar con un adulto de confianza. ¿Quieres que hablemos de algo diferente?"
        }
        
        print("✅ Sistema de seguridad inicializado")
    
    def procesar_mensaje(self, mensaje: str) -> dict:
        """Analiza un mensaje para detectar contenido riesgoso"""
        if not mensaje or not isinstance(mensaje, str):
            return {'tipo': 'normal', 'riesgo': 'ninguno', 'respuesta': ''}
        
        mensaje_lower = mensaje.lower()
        
        # Verificar cada nivel de riesgo
        for nivel, palabras in self.palabras_riesgo.items():
            for palabra in palabras:
                if palabra in mensaje_lower:
                    print(f"🚨 Detectada palabra de riesgo '{palabra}' (nivel: {nivel})")
                    return {
                        'tipo': 'seguridad',
                        'riesgo': nivel,
                        'respuesta': self.respuestas_seguridad[nivel]
                    }
        
        # Si no hay riesgo
        return {
            'tipo': 'normal',
            'riesgo': 'ninguno',
            'respuesta': ''
        }
    
    def es_seguro(self, mensaje: str) -> bool:
        """Versión simplificada para verificar si un mensaje es seguro"""
        resultado = self.procesar_mensaje(mensaje)
        return resultado['tipo'] == 'normal'