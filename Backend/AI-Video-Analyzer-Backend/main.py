from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from config import CORS_ORIGINS, UPLOAD_DIR, HOST, PORT

from routes.media import router as media_router
from routes.ingest import router as ingest_router
from routes.chat import router as chat_router
from routes.quiz import router as quiz_router
from routes.history import router as history_router
from routes.user import router as user_router

app = FastAPI(
    title="AI Video Summarizer Backend API",
    description="Backend services for multimodal AI video summarization, chapter decomposition, study flashcards, and student Q&A.",
    version="2.0.0"
)

# CORS configuration for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve uploaded static media files
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")

# Include API Routers
app.include_router(media_router)
app.include_router(ingest_router)
app.include_router(chat_router)
app.include_router(quiz_router)
app.include_router(history_router)
app.include_router(user_router)

@app.get("/")
def root_status():
    return {
        "status": "online",
        "service": "AI Video Summarizer Backend API",
        "version": "2.0.0",
        "docs": "/docs"
    }

@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "models": "online",
        "database": "connected"
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host=HOST, port=PORT, reload=True)
