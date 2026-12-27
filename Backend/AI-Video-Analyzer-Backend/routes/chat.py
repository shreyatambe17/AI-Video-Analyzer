
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import database
import ai_service

router = APIRouter(prefix="/api/chat", tags=["Chat"])

class ChatRequest(BaseModel):
    mediaId: Optional[str] = None
    query: str
    chatHistory: Optional[List[Dict[str, Any]]] = None

@router.post("")
def chat_with_video(payload: ChatRequest):
    query = payload.query.strip()
    if not query:
        raise HTTPException(status_code=400, detail="Query cannot be empty")

    media = database.get_media_by_id(payload.mediaId) if payload.mediaId else None
    if not media:
        raise HTTPException(status_code=404, detail="Select a video from your media library before asking a question")

    reply = ai_service.generate_chat_response(
        media_context=media,
        user_query=query,
        chat_history=payload.chatHistory
    )

    return {
        "reply": reply,
        "mediaId": media.get("id"),
        "mediaTitle": media.get("title")
    }
