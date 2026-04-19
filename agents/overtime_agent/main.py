"""
agents/overtime_agent/main.py
==============================
OvertimeAgent — Sub-agent chuyên phân tích giờ làm thêm.

Đây là một A2A Agent chạy như server độc lập.
Orchestrator gọi nó qua giao thức A2A (HTTP JSON).

Chạy: python agents/overtime_agent/main.py
Port: 8001

=== A2A PROTOCOL (LangChain) ===

Orchestrator gửi POST /tasks/send với body:
  {
    "id": "task-001",
    "message": {
      "role": "user",
      "parts": [{"type": "text", "text": "Phân tích OT phòng IT tháng 4/2026"}]
    }
  }

Agent xử lý và trả về:
  {
    "result": {
      "parts": [{"type": "text", "text": "Kết quả phân tích..."}]
    }
  }

Tham khảo: https://docs.langchain.com/langsmith/server-a2a
"""

import os
import asyncio
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Any
from dotenv import load_dotenv
from loguru import logger
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

load_dotenv()

app = FastAPI(
    title="OvertimeAgent (A2A)",
    description="Sub-agent chuyên phân tích giờ làm thêm — A2A Protocol",
    version="0.1.0",
)

# LLM riêng cho sub-agent (cùng model với orchestrator)
llm = ChatOpenAI(
    model=os.getenv("LLM_MODEL_NAME", "gpt-20b"),
    openai_api_base=os.getenv("OPENAI_API_BASE"),
    openai_api_key=os.getenv("OPENAI_API_KEY"),
    temperature=0,
)

AGENT_SYSTEM_PROMPT = """Bạn là OvertimeAgent — chuyên gia phân tích giờ làm thêm (OT).

Nhiệm vụ của bạn:
- Phân tích dữ liệu OT được cung cấp
- Tính toán xu hướng OT theo thời gian
- So sánh OT giữa các phòng ban
- Đưa ra cảnh báo và khuyến nghị cụ thể

Luôn tham chiếu các điều khoản cụ thể:
  - Điều 107: OT ≤ 50h/tháng, ≤ 200h/năm
  - Điều 108: OT/ngày ≤ 50% giờ làm bình thường
  - Điều 105: Giờ làm bình thường ≤ 8h/ngày, ≤ 48h/tuần

Trả lời ngắn gọn, có số liệu cụ thể, dùng tiếng Việt."""


# ============================================================
# A2A Protocol Models
# ============================================================

class MessagePart(BaseModel):
    type: str
    text: str | None = None


class A2AMessage(BaseModel):
    role: str
    parts: list[MessagePart]


class A2ATask(BaseModel):
    id: str
    message: A2AMessage


class A2AResult(BaseModel):
    parts: list[MessagePart]


class A2AResponse(BaseModel):
    result: A2AResult


# ============================================================
# A2A Endpoints
# ============================================================

@app.post("/tasks/send", response_model=A2AResponse)
async def handle_task(task: A2ATask):
    """
    Nhận task từ Orchestrator qua A2A protocol.
    Xử lý và trả về kết quả.
    """
    # Lấy nội dung yêu cầu từ message parts
    user_text = ""
    for part in task.message.parts:
        if part.type == "text" and part.text:
            user_text += part.text

    if not user_text:
        raise HTTPException(status_code=400, detail="Task message rỗng")

    logger.info(f"OvertimeAgent nhận task [{task.id}]: {user_text[:100]}...")

    try:
        # Gọi LLM để phân tích
        response = await llm.ainvoke([
            SystemMessage(content=AGENT_SYSTEM_PROMPT),
            HumanMessage(content=user_text),
        ])

        result_text = response.content
        logger.info(f"OvertimeAgent hoàn thành task [{task.id}]")

        return A2AResponse(
            result=A2AResult(
                parts=[MessagePart(type="text", text=result_text)]
            )
        )

    except Exception as e:
        logger.error(f"OvertimeAgent error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/.well-known/agent.json")
async def agent_card():
    """
    Agent Card — mô tả capabilities của agent theo chuẩn A2A.
    Orchestrator đọc endpoint này để biết agent làm được gì.
    """
    return {
        "name": "OvertimeAgent",
        "description": "Chuyên phân tích và cảnh báo vi phạm giờ làm thêm theo BLLĐ VN 2019",
        "version": "0.1.0",
        "capabilities": {
            "streaming": False,
            "pushNotifications": False,
        },
        "skills": [
            {
                "id": "overtime-analysis",
                "name": "Phân tích OT",
                "description": "Phân tích dữ liệu OT, xu hướng, so sánh phòng ban",
                "examples": [
                    "Phân tích OT phòng IT tháng 4/2026",
                    "So sánh OT giữa các phòng ban trong quý 1",
                    "Dự báo nguy cơ vi phạm giới hạn năm",
                ],
            }
        ],
    }


@app.get("/health")
async def health():
    return {"status": "ok", "agent": "OvertimeAgent", "port": 8001}


if __name__ == "__main__":
    import uvicorn
    logger.info("OvertimeAgent (A2A) khởi động tại port 8001")
    uvicorn.run(app, host="0.0.0.0", port=8001)
