from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import asyncio
import json
import uuid
from typing import Optional, List
import aiofiles
import httpx
from datetime import datetime

# Importar módulos RAG
from sistema.rag_manager import RAGManager
from sistema.async_processor import AsyncProcessor

app = FastAPI(title="Servidor IA Async + RAG")

# CORS COMPLETO para React/Vite
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",  # Vite dev
        "http://localhost:3000",  # React dev
        "http://127.0.0.1:5173",
        "http://127.0.0.1:3000",
        "*"  # En desarrollo, en producción especificar
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Modelos Pydantic
class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    use_rag: bool = True

class ChatResponse(BaseModel):
    response: str
    session_id: str
    timestamp: str
    sources: Optional[List[str]] = None
    is_processing: bool = False

# Inicializar gestores
rag_manager = RAGManager()
async_processor = AsyncProcessor()

# WebSocket para actualizaciones en tiempo real
@app.websocket("/ws/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: str):
    await websocket.accept()
    try:
        while True:
            data = await websocket.receive_json()
            
            if data["type"] == "chat_message":
                # Procesar mensaje async
                task_id = str(uuid.uuid4())
                
                # Enviar confirmación inmediata
                await websocket.send_json({
                    "type": "processing_started",
                    "task_id": task_id
                })
                
                # Procesar async
                response = await async_processor.process_message(
                    data["message"], 
                    session_id,
                    use_rag=data.get("use_rag", True)
                )
                
                # Enviar resultado
                await websocket.send_json({
                    "type": "chat_response",
                    "task_id": task_id,
                    "response": response["text"],
                    "sources": response.get("sources", []),
                    "timestamp": datetime.now().isoformat()
                })
                
    except WebSocketDisconnect:
        print(f"Cliente desconectado: {session_id}")

# Endpoint REST async
@app.post("/api/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest):
    try:
        session_id = request.session_id or str(uuid.uuid4())
        
        if request.use_rag:
            # Usar RAG para respuesta enriquecida
            response = await rag_manager.query_with_context(
                request.message,
                session_id
            )
        else:
            # Respuesta directa del modelo
            response = await async_processor.direct_response(
                request.message,
                session_id
            )
        
        return ChatResponse(
            response=response["text"],
            session_id=session_id,
            timestamp=datetime.now().isoformat(),
            sources=response.get("sources", []),
            is_processing=False
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Endpoint para subir documentos al RAG
@app.post("/api/rag/upload")
async def upload_document(file_path: str):
    try:
        document_id = await rag_manager.add_document(file_path)
        return {"status": "success", "document_id": document_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "IA Async Server",
        "timestamp": datetime.now().isoformat(),
        "features": ["async", "rag", "websockets", "cors"]
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app, 
        host="0.0.0.0", 
        port=5000,
        ws_ping_interval=20,
        ws_ping_timeout=20
    )