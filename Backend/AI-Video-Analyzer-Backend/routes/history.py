from fastapi import APIRouter
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import database

router = APIRouter(prefix="/api/history", tags=["History"])

class HistoryEntry(BaseModel):
    type: str
    title: str
    timestamp: Optional[str] = "Just now"
    color: Optional[str] = "indigo"
    mediaId: Optional[str] = None

@router.get("")
def get_user_history():
    items = database.get_history()
    return {"items": items, "total": len(items)}

@router.post("")
def add_user_history(payload: HistoryEntry):
    entry = database.add_history_entry(payload.model_dump())
    return {"status": "success", "entry": entry}
