from fastapi import APIRouter, Depends
from app.agent import run_genie_agent
from app.auth import get_current_user
from app.models import ChatRequest

router = APIRouter(tags=["chat"])


@router.post("/api/chat")
def chat(req: ChatRequest, user: dict = Depends(get_current_user)):
    return run_genie_agent(user=user, message=req.message, history=req.history)
