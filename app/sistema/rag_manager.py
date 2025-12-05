import asyncio
from typing import List, Dict, Optional
import aiofiles
import json
from qdrant_client import QdrantClient
from qdrant_client.models import PointStruct, Distance, VectorParams
from sentence_transformers import SentenceTransformer
import numpy as np

class RAGManager:
    def __init__(self):
        self.vector_db = QdrantClient(host="qdrant-vector-db", port=6333)
        self.embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
        self.collection_name = "documents_rag"
        self._ensure_collection()
    
    def _ensure_collection(self):
        try:
            collections = self.vector_db.get_collections()
            if self.collection_name not in [c.name for c in collections.collections]:
                self.vector_db.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=VectorParams(
                        size=384,  # all-MiniLM-L6-v2 dimension
                        distance=Distance.COSINE
                    )
                )
        except Exception as e:
            print(f"Error inicializando vector DB: {e}")
    
    async def add_document(self, file_path: str) -> str:
        """Añade documento al vector DB async"""
        try:
            async with aiofiles.open(file_path, 'r', encoding='utf-8') as f:
                content = await f.read()
            
            # Dividir en chunks
            chunks = self._split_text(content)
            
            # Embeddings async
            points = []
            for i, chunk in enumerate(chunks):
                embedding = await self._get_embedding_async(chunk)
                
                point = PointStruct(
                    id=i,
                    vector=embedding,
                    payload={
                        "text": chunk,
                        "source": file_path,
                        "chunk_id": i
                    }
                )
                points.append(point)
            
            # Insertar en lote
            self.vector_db.upsert(
                collection_name=self.collection_name,
                points=points
            )
            
            return f"doc_{hash(file_path)}"
            
        except Exception as e:
            print(f"Error añadiendo documento: {e}")
            raise
    
    async def query_with_context(self, query: str, session_id: str) -> Dict:
        """Consulta RAG con contexto relevante"""
        try:
            # Embedding de la query
            query_embedding = await self._get_embedding_async(query)
            
            # Buscar chunks similares
            search_result = self.vector_db.search(
                collection_name=self.collection_name,
                query_vector=query_embedding,
                limit=5  # Top 5 chunks relevantes
            )
            
            # Construir contexto
            context = "\n".join([
                hit.payload.get("text", "") 
                for hit in search_result
            ])
            
            sources = list(set([
                hit.payload.get("source", "unknown") 
                for hit in search_result
            ]))
            
            # Generar respuesta usando contexto
            response = await self._generate_response(query, context)
            
            return {
                "text": response,
                "sources": sources,
                "context_used": bool(context.strip())
            }
            
        except Exception as e:
            print(f"Error en query RAG: {e}")
            return {"text": "Error procesando consulta RAG", "sources": []}
    
    async def _get_embedding_async(self, text: str) -> List[float]:
        """Embeddings async para no bloquear"""
        loop = asyncio.get_event_loop()
        embedding = await loop.run_in_executor(
            None, 
            self.embedding_model.encode, 
            text
        )
        return embedding.tolist()
    
    async def _generate_response(self, query: str, context: str) -> str:
        """Genera respuesta usando contexto (simulado)"""
        # En producción usarías un LLM aquí
        prompt = f"""
        Contexto: {context}
        
        Pregunta: {query}
        
        Respuesta basada en el contexto:
        """
        
        # Simulación - en producción conectarías con GPT/LLama/etc
        await asyncio.sleep(0.1)  # Simular procesamiento
        
        return f"He procesado tu pregunta: '{query}' con contexto de {len(context.split())} palabras."
    
    def _split_text(self, text: str, chunk_size: int = 500) -> List[str]:
        """Divide texto en chunks"""
        words = text.split()
        chunks = []
        
        for i in range(0, len(words), chunk_size):
            chunk = ' '.join(words[i:i + chunk_size])
            chunks.append(chunk)
        
        return chunks