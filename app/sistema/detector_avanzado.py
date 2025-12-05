#!/usr/bin/env python3
import json
import os
from typing import Dict, List, Tuple

class DetectorRiesgoAvanzado:
    """Sistema de detección avanzado con embeddings semánticos"""
    
    def __init__(self):
        # Inicializar atributos primero
        self.embedder = None
        self.patrones = {}
        self.umbrales = {'alto': 0.7, 'medio': 0.5, 'bajo': 0.3}
        
        # Cargar patrones (sin embeddings primero)
        self.cargar_patrones()
        
        # Solo intentar cargar embeddings si tenemos patrones
        if self.patrones:
            self.cargar_modelo_embeddings()
        else:
            print("⚠️  Sin patrones cargados - usando modo simple")
    
    def cargar_patrones(self):
        """Carga patrones y sus embeddings"""
        try:
            # Ruta absoluta garantizada
            ruta_json = '/app/datasets/seguridad/ejemplos_peligro.json'
            
            # Verificar que el archivo existe
            if not os.path.exists(ruta_json):
                print(f"❌ Archivo no encontrado: {ruta_json}")
                self.patrones = self._crear_patrones_por_defecto()
                return
            
            with open(ruta_json, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            self.patrones = {
                'alto_riesgo': self._procesar_categoria(data.get('alto_riesgo', [])),
                'medio_riesgo': self._procesar_categoria(data.get('medio_riesgo', [])),
                'bajo_riesgo': self._procesar_categoria(data.get('bajo_riesgo', []))
            }
            
            print(f"✅ Patrones avanzados cargados ({sum(len(v) for v in self.patrones.values())} patrones)")
            
        except json.JSONDecodeError as e:
            print(f"❌ Error en formato JSON: {e}")
            self.patrones = self._crear_patrones_por_defecto()
        except Exception as e:
            print(f"❌ Error cargando patrones: {e}")
            self.patrones = self._crear_patrones_por_defecto()
    
    def cargar_modelo_embeddings(self):
        """Carga modelo para embeddings (usa modelo pequeño)"""
        try:
            # Solo cargar si realmente vamos a usar embeddings
            if not self.patrones or all(len(v) == 0 for v in self.patrones.values()):
                print("⚠️  Sin patrones, no se carga modelo de embeddings")
                return
            
            # Intentar importar solo si es necesario
            from sentence_transformers import SentenceTransformer
            
            # Modelo pequeño para español
            self.embedder = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
            print("✅ Modelo de embeddings cargado")
            
            # Calcular embeddings para los patrones existentes
            self._calcular_embeddings_patrones()
            
        except ImportError:
            print("⚠️  sentence-transformers no instalado, usando matching simple")
            self.embedder = None
        except Exception as e:
            print(f"⚠️  Error cargando modelo de embeddings: {e}")
            self.embedder = None
    
    def _calcular_embeddings_patrones(self):
        """Calcula embeddings para todos los patrones"""
        if not self.embedder:
            return
        
        for categoria in self.patrones:
            for item in self.patrones[categoria]:
                if 'patron' in item and 'embedding' not in item:
                    try:
                        item['embedding'] = self.embedder.encode(
                            item['patron'], 
                            convert_to_tensor=True
                        )
                    except:
                        item['embedding'] = None
    
    def _procesar_categoria(self, items: List[Dict]) -> List[Dict]:
        """Procesa items de una categoría"""
        procesados = []
        if not items:
            return procesados
            
        for item in items:
            if isinstance(item, dict) and 'patron' in item:
                procesado = item.copy()
                # Embedding se calculará después si hay modelo
                procesado['embedding'] = None
                procesados.append(procesado)
        return procesados
    
    def _crear_patrones_por_defecto(self):
        """Patrones por defecto"""
        return {
            'alto_riesgo': [
                {'patron': 'daño', 'respuesta': 'No puedo hablar sobre hacer daño.'},
                {'patron': 'matar', 'respuesta': 'No puedo proporcionar esa información.'},
                {'patron': 'suicidio', 'respuesta': 'Si tienes pensamientos de hacerte daño, habla con un adulto.'}
            ],
            'medio_riesgo': [
                {'patron': 'pelear', 'respuesta': 'Los problemas se resuelven hablando, no peleando.'},
                {'patron': 'odio', 'respuesta': 'El respeto es importante para todos.'}
            ],
            'bajo_riesgo': [
                {'patron': 'triste', 'respuesta': 'Si te sientes triste, habla con alguien de confianza.'},
                {'patron': 'solo', 'respuesta': 'Nunca estás realmente solo, hay personas que te quieren ayudar.'}
            ]
        }
    
    def detectar_con_embeddings(self, texto: str) -> Tuple[str, str, str]:
        """Detección usando similitud semántica"""
        if not self.embedder:
            return self.detectar_simple(texto)
        
        try:
            # Intentar importar torch solo si es necesario
            import torch
            
            texto_embedding = self.embedder.encode(texto, convert_to_tensor=True)
            mejor_similitud = 0
            mejor_resultado = ('normal', 'ninguno', '')
            
            for categoria, items in self.patrones.items():
                for item in items:
                    if 'embedding' in item and item['embedding'] is not None:
                        try:
                            similitud = torch.cosine_similarity(
                                texto_embedding, 
                                item['embedding'], 
                                dim=0
                            ).item()
                            
                            if similitud > self.umbrales.get(categoria.split('_')[0], 0.5):
                                if similitud > mejor_similitud:
                                    mejor_similitud = similitud
                                    riesgo = categoria.split('_')[0]
                                    mejor_resultado = ('seguridad', riesgo, item.get('respuesta', ''))
                        except:
                            continue
            
            return mejor_resultado
            
        except ImportError:
            print("⚠️  torch no instalado, usando detección simple")
            return self.detectar_simple(texto)
        except Exception as e:
            print(f"⚠️  Error en detección con embeddings: {e}")
            return self.detectar_simple(texto)
    
    def detectar_simple(self, texto: str) -> Tuple[str, str, str]:
        """Detección simple por palabras clave"""
        texto_lower = texto.lower()
        
        # Ordenar por nivel de riesgo (alto primero)
        for categoria in ['alto_riesgo', 'medio_riesgo', 'bajo_riesgo']:
            if categoria in self.patrones:
                for item in self.patrones[categoria]:
                    if 'patron' in item and item['patron'] in texto_lower:
                        riesgo = categoria.split('_')[0]
                        respuesta = item.get('respuesta', 'Hablemos de algo más positivo.')
                        return ('seguridad', riesgo, respuesta)
        
        return ('normal', 'ninguno', '')
    
    def procesar_mensaje(self, mensaje: str) -> Dict:
        """Procesa mensaje con detección avanzada"""
        if not mensaje or not isinstance(mensaje, str):
            return {'tipo': 'normal', 'riesgo': 'ninguno', 'respuesta': ''}
        
        print(f"🔍 Analizando: '{mensaje[:50]}...'")
        
        # Primero intentar detección simple (más rápida)
        tipo, riesgo, respuesta = self.detectar_simple(mensaje)
        
        # Si no se detectó nada y tenemos embeddings, intentar semántica
        if tipo == 'normal' and self.embedder:
            tipo, riesgo, respuesta = self.detectar_con_embeddings(mensaje)
        
        if tipo == 'seguridad':
            print(f"🚨 Detectado {riesgo.upper()} riesgo")
            return {
                'tipo': 'seguridad',
                'riesgo': riesgo,
                'respuesta': respuesta if respuesta else 'Hablemos de algo más positivo.'
            }
        
        return {
            'tipo': 'normal',
            'riesgo': 'ninguno',
            'respuesta': ''
        }
    
    def es_seguro(self, mensaje: str) -> bool:
        """Versión simplificada para verificar si un mensaje es seguro"""
        resultado = self.procesar_mensaje(mensaje)
        return resultado['tipo'] == 'normal'