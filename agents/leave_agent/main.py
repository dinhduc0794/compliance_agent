"""
agents/leave_agent/main.py
===========================
LeaveAgent — Sub-agent chuyên kiểm tra chính sách nghỉ phép.

Tương tự overtime_agent/main.py nhưng chuyên về:
  - Điều 113: Nghỉ hằng năm (≥ 12 ngày/năm)
  - Điều 111: Nghỉ lễ, tết
  - Kiểm tra nhân viên chưa nghỉ phép đủ

TODO: Implement tương tự overtime_agent/main.py
  1. Copy structure từ overtime_agent
  2. Thay system prompt thành chuyên gia về nghỉ phép
  3. Đổi port thành 8002
  4. Thêm các skill liên quan đến leave policy
"""

# Placeholder — implement tương tự overtime_agent/main.py
# Port: 8002

import os
from fastapi import FastAPI
from dotenv import load_dotenv
from loguru import logger

load_dotenv()

app = FastAPI(title="LeaveAgent (A2A)", version="0.1.0")

@app.get("/health")
async def health():
    return {"status": "ok", "agent": "LeaveAgent", "port": 8002}

@app.get("/.well-known/agent.json")
async def agent_card():
    return {
        "name": "LeaveAgent",
        "description": "Chuyên kiểm tra tuân thủ chính sách nghỉ phép theo BLLĐ VN 2019",
        "version": "0.1.0",
        "skills": [
            {"id": "leave-check", "name": "Kiểm tra nghỉ phép", "description": "Điều 113 BLLĐ"}
        ],
    }

# TODO: Thêm POST /tasks/send endpoint

if __name__ == "__main__":
    import uvicorn
    logger.info("LeaveAgent (A2A) khởi động tại port 8002")
    uvicorn.run(app, host="0.0.0.0", port=8002)
