"""
orchestrator/main.py
====================
Entry point của Orchestrator — FastAPI server với AG-UI streaming.

AG-UI Protocol:
  Agent gửi các "events" về browser theo chuẩn Server-Sent Events (SSE).
  Mỗi event có type:
    - TEXT_MESSAGE_CONTENT: chunk text đang được generate
    - TOOL_CALL_START: Agent bắt đầu gọi một Tool
    - TOOL_CALL_END: Tool đã trả về kết quả
    - RUN_FINISHED: Agent hoàn thành
    - ERROR: Có lỗi xảy ra

Browser subscribe SSE endpoint → nhận events → render UI real-time.
"""

import json
import asyncio
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sse_starlette.sse import EventSourceResponse
from pydantic import BaseModel
from loguru import logger

from orchestrator.agent import build_agent_executor

app = FastAPI(
    title="nlap-nfi-agent Orchestrator",
    description="PMS Labor Law Compliance Agent",
    version="0.1.0",
)

# Cho phép frontend (browser) gọi API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # Production: chỉ định domain cụ thể
    allow_methods=["*"],
    allow_headers=["*"],
)

# Build agent 1 lần khi khởi động (singleton)
agent_executor = build_agent_executor()


class ChatRequest(BaseModel):
    message: str
    session_id: str = "default"


# ============================================================
# AG-UI Event helpers
# ============================================================

def ag_ui_event(event_type: str, data: dict) -> str:
    """Tạo một SSE event theo chuẩn AG-UI."""
    return f"event: {event_type}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


# ============================================================
# API Endpoints
# ============================================================

@app.post("/chat/stream")
async def chat_stream(request: ChatRequest):
    """
    Endpoint chính: nhận tin nhắn từ user, trả về stream AG-UI events.

    Frontend gọi endpoint này với fetch() + ReadableStream để nhận
    từng event và cập nhật UI theo thời gian thực.
    """
    async def event_generator():
        try:
            # Thông báo bắt đầu
            yield ag_ui_event("RUN_STARTED", {"session_id": request.session_id})

            # Chạy agent và stream kết quả
            # Lưu ý: AgentExecutor hiện tại chạy sync — wrap trong asyncio
            loop = asyncio.get_event_loop()

            # Dùng callbacks để capture streaming output
            # (Trong production: implement custom AsyncCallbackHandler)
            result = await loop.run_in_executor(
                None,
                lambda: agent_executor.invoke({"input": request.message})
            )

            # Lấy các bước trung gian (Thought/Action/Observation)
            intermediate_steps = result.get("intermediate_steps", [])
            for action, observation in intermediate_steps:
                # Thông báo Agent đang gọi Tool
                yield ag_ui_event("TOOL_CALL_START", {
                    "tool": action.tool,
                    "input": str(action.tool_input),
                })
                yield ag_ui_event("TOOL_CALL_END", {
                    "tool": action.tool,
                    "output": str(observation)[:500],  # Truncate để không quá dài
                })

            # Gửi câu trả lời cuối
            final_answer = result.get("output", "")
            # Stream từng chunk (simulate streaming nếu LLM không stream)
            chunk_size = 20
            for i in range(0, len(final_answer), chunk_size):
                chunk = final_answer[i:i + chunk_size]
                yield ag_ui_event("TEXT_MESSAGE_CONTENT", {"delta": chunk})
                await asyncio.sleep(0.01)  # Tạo hiệu ứng streaming

            yield ag_ui_event("RUN_FINISHED", {"status": "success"})

        except Exception as e:
            logger.error(f"Agent error: {e}")
            yield ag_ui_event("ERROR", {"message": str(e)})

    return EventSourceResponse(event_generator())


@app.get("/health")
async def health_check():
    """Kiểm tra service còn sống không."""
    return {"status": "ok", "service": "orchestrator"}


@app.get("/")
async def root():
    return {
        "service": "nlap-nfi-agent Orchestrator",
        "endpoints": {
            "POST /chat/stream": "Chat với Agent (AG-UI SSE stream)",
            "GET /health": "Health check",
        }
    }


if __name__ == "__main__":
    import uvicorn
    import os
    uvicorn.run(
        "orchestrator.main:app",
        host=os.getenv("ORCHESTRATOR_HOST", "0.0.0.0"),
        port=int(os.getenv("ORCHESTRATOR_PORT", 8000)),
        reload=True,
    )
