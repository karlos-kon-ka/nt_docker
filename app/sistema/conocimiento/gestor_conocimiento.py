#!/usr/bin/env python3
import json
import os
from typing import Dict, List, Optional
import numpy as np

class GestorConocimiento:
    """Gestiona base de conocimiento con búsqueda semántica simple"""
    
    def __init__(self, ruta_base: str = None):
        if ruta_base is None:
            # Busca AMBOS archivos
            json_path = os.path.join(os.path.dirname(__file__), 'base_conocimiento.json')
            py_path = os.path.join(os.path.dirname(__file__), 'base_conocimiento.py')
            
            if os.path.exists(json_path):
                ruta_base = json_path
            elif os.path.exists(py_path):
                ruta_base = py_path
            else:
                print(f"⚠️  No se encontró base de conocimiento, usando mínimo")
                self.conocimiento = self.conocimiento_minimo()
                self.indice_invertido = self.construir_indice()
                return
        
        # Si se encontró una ruta válida, cargar conocimiento
        self.ruta_base = ruta_base
        self.conocimiento = self.cargar_conocimiento()
        self.indice_invertido = self.construir_indice()
    
    def cargar_conocimiento(self) -> Dict:
        """Carga la base de conocimiento desde JSON"""
        try:
            with open(self.ruta_base, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            print(f"⚠️  No se encontró {self.ruta_base}, usando conocimiento mínimo")
            return self.conocimiento_minimo()
        except json.JSONDecodeError as e:
            print(f"⚠️  Error al parsear JSON: {e}, usando conocimiento mínimo")
            return self.conocimiento_minimo()
    
    def conocimiento_minimo(self) -> Dict:
        """Conocimiento por defecto si no hay archivo"""
        return {
            "cultura_general": {
                "música": [
                    {
                        "tema": "Michael Jackson",
                        "datos": "Rey del Pop, famoso por Thriller.",
                        "palabras_clave": ["michael jackson", "música"]
                    }
                ],
                "historia": [
                    {
                        "tema": "JFK", 
                        "datos": "Presidente de EE.UU. asesinado en 1963.",
                        "palabras_clave": ["jfk", "presidente"]
                    }
                ],
                "ciencia": [
                    {
                        "tema": "Fotosíntesis",
                        "datos": "Las plantas usan luz solar para convertir CO2 y agua en alimento.",
                        "palabras_clave": ["plantas", "sol", "oxígeno"]
                    }
                ],
                "animales": [
                    {
                        "tema": "Gatos",
                        "datos": "Los gatos son mamíferos domésticos cariñosos.",
                        "palabras_clave": ["mascotas", "felinos", "animales"]
                    }
                ]
            }
        }
    
    def construir_indice(self) -> Dict[str, List]:
        """Crea índice invertido para búsqueda rápida"""
        indice = {}
        
        for categoria, subcategorias in self.conocimiento.get("cultura_general", {}).items():
            for item in subcategorias:
                # Índice por tema
                tema_lower = item["tema"].lower()
                if tema_lower not in indice:
                    indice[tema_lower] = []
                indice[tema_lower].append(item)
                
                # Índice por palabras clave
                for palabra in item.get("palabras_clave", []):
                    palabra_lower = palabra.lower()
                    if palabra_lower not in indice:
                        indice[palabra_lower] = []
                    indice[palabra_lower].append(item)
        
        return indice
    
    def buscar(self, consulta: str, limite: int = 3) -> List[Dict]:
        """Busca en la base de conocimiento"""
        consulta_lower = consulta.lower()
        resultados = []
        
        # 1. Búsqueda exacta por tema
        if consulta_lower in self.indice_invertido:
            resultados.extend(self.indice_invertido[consulta_lower])
        
        # 2. Búsqueda por palabras clave
        palabras_consulta = consulta_lower.split()
        for palabra in palabras_consulta:
            if palabra in self.indice_invertido:
                resultados.extend(self.indice_invertido[palabra])
        
        # 3. Búsqueda parcial (substring)
        for palabra_consulta in palabras_consulta:
            for palabra_indice in self.indice_invertido:
                if palabra_consulta in palabra_indice:
                    resultados.extend(self.indice_invertido[palabra_indice])
        
        # Eliminar duplicados
        resultados_unicos = []
        temas_vistos = set()
        for item in resultados:
            if item["tema"] not in temas_vistos:
                resultados_unicos.append(item)
                temas_vistos.add(item["tema"])
        
        return resultados_unicos[:limite]
    
    def agregar_conocimiento(self, categoria: str, tema: str, datos: str, palabras_clave: List[str]):
        """Añade nuevo conocimiento dinámicamente"""
        if "cultura_general" not in self.conocimiento:
            self.conocimiento["cultura_general"] = {}
        
        if categoria not in self.conocimiento["cultura_general"]:
            self.conocimiento["cultura_general"][categoria] = []
        
        nuevo_item = {
            "tema": tema,
            "datos": datos,
            "palabras_clave": palabras_clave
        }
        
        self.conocimiento["cultura_general"][categoria].append(nuevo_item)
        
        # Actualizar índice
        tema_lower = tema.lower()
        if tema_lower not in self.indice_invertido:
            self.indice_invertido[tema_lower] = []
        self.indice_invertido[tema_lower].append(nuevo_item)
        
        for palabra in palabras_clave:
            palabra_lower = palabra.lower()
            if palabra_lower not in self.indice_invertido:
                self.indice_invertido[palabra_lower] = []
            self.indice_invertido[palabra_lower].append(nuevo_item)
    
    def guardar(self):
        """Guarda la base de conocimiento actualizada"""
        try:
            with open(self.ruta_base, 'w', encoding='utf-8') as f:
                json.dump(self.conocimiento, f, ensure_ascii=False, indent=2)
            print(f"✅ Conocimiento guardado en {self.ruta_base}")
        except Exception as e:
            print(f"⚠️  Error al guardar conocimiento: {e}")