"""
agents/compliance_agent/main.py
================================
ComplianceAgent — Sub-agent tổng hợp báo cáo vi phạm luật lao động.

Chuyên về:
  - Tổng hợp vi phạm từ nhiều nguồn (OT + nghỉ phép + giờ làm)
  - Tạo báo cáo theo phòng ban / toàn công ty
  - Export danh sách vi phạm dạng có cấu trúc

TODO: Implement tương tự overtime_agent/main.py
  Port: 8003
"""

import os
from fastapi import FastAPI
from dotenv import load_dotenv
from loguru import logger

load_dotenv()

app = FastAPI(title="ComplianceAgent (A2A)", version="0.1.0")

@app.get("/health")
async def health():
    return {"status": "ok", "agent": "ComplianceAgent", "port": 8003}

@app.get("/.well-known/agent.json")
async def agent_card():
    return {
        "name": "ComplianceAgent",
        "description": "Tổng hợp báo cáo tuân thủ Luật Lao động VN toàn diện",
        "version": "0.1.0",
        "skills": [
            {
                "id": "compliance-report",
                "name": "Báo cáo vi phạm",
                "description": "Tổng hợp và format báo cáo vi phạm theo phòng ban"
            }
        ],
    }

# TODO: Thêm POST /tasks/send endpoint

if __name__ == "__main__":
    import uvicorn
    logger.info("ComplianceAgent (A2A) khởi động tại port 8003")
    uvicorn.run(app, host="0.0.0.0", port=8003)
