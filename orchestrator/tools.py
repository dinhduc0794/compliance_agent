"""
orchestrator/tools.py
=====================
Khai báo tất cả Tool mà Agent có thể sử dụng.

Mỗi Tool là một "hành động" Agent có thể chọn.
LLM đọc `name` và `description` để quyết định khi nào dùng Tool nào.
→ Description cần viết rõ ràng, súc tích, bằng tiếng Anh hoặc tiếng Việt.

Có 3 loại Tool trong project này:
  1. MCP Tools    — giao tiếp với MCP Server (MS SQL PMS DB)
  2. RAG Tool     — tra cứu Bộ luật Lao động VN
  3. A2A Tools    — gọi các sub-agent chuyên biệt
"""

import json
import httpx
from langchain.tools import Tool, StructuredTool
from pydantic import BaseModel, Field
from rag.retriever import LaborLawRetriever
import os

# ============================================================
# 1. MCP TOOLS — Giao tiếp với MCP Server (PMS Database)
# ============================================================

MCP_SERVER_URL = f"http://{os.getenv('MCP_SERVER_HOST', 'localhost')}:{os.getenv('MCP_SERVER_PORT', '8004')}"


def _call_mcp_tool(tool_name: str, arguments: dict) -> str:
    """Helper: Gọi MCP Server theo giao thức JSON-RPC 2.0."""
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {
            "name": tool_name,
            "arguments": arguments,
        },
    }
    try:
        response = httpx.post(f"{MCP_SERVER_URL}/mcp", json=payload, timeout=30)
        result = response.json()
        if "error" in result:
            return f"Lỗi MCP: {result['error']['message']}"
        # Kết quả trả về là list of content blocks
        content = result.get("result", {}).get("content", [])
        return "\n".join(block.get("text", "") for block in content if block.get("type") == "text")
    except httpx.ConnectError:
        return "Không thể kết nối MCP Server. Đảm bảo mcp_server/main.py đang chạy."
    except Exception as e:
        return f"Lỗi không xác định: {str(e)}"


class OvertimeQueryInput(BaseModel):
    month: int = Field(description="Tháng cần kiểm tra (1-12)")
    year: int = Field(description="Năm cần kiểm tra (ví dụ: 2026)")
    department: str = Field(default="ALL", description="Mã phòng ban, hoặc 'ALL' để kiểm tra toàn công ty")


def query_overtime_violations(month: int, year: int, department: str = "ALL") -> str:
    """Gọi MCP tool để query danh sách nhân viên vi phạm giờ OT."""
    return _call_mcp_tool("query_overtime_violations", {
        "month": month,
        "year": year,
        "department": department,
    })


class AttendanceQueryInput(BaseModel):
    employee_id: str = Field(description="Mã nhân viên cần tra cứu")
    from_date: str = Field(description="Ngày bắt đầu (định dạng YYYY-MM-DD)")
    to_date: str = Field(description="Ngày kết thúc (định dạng YYYY-MM-DD)")


def query_employee_attendance(employee_id: str, from_date: str, to_date: str) -> str:
    """Gọi MCP tool để lấy lịch sử chấm công của một nhân viên."""
    return _call_mcp_tool("query_employee_attendance", {
        "employee_id": employee_id,
        "from_date": from_date,
        "to_date": to_date,
    })


# ============================================================
# 2. RAG TOOL — Tra cứu Bộ luật Lao động VN
# ============================================================

_retriever = None  # Lazy init — không load vector DB khi import


def get_retriever() -> LaborLawRetriever:
    global _retriever
    if _retriever is None:
        _retriever = LaborLawRetriever()
    return _retriever


def search_labor_law(query: str) -> str:
    """
    Tìm kiếm điều khoản liên quan trong Bộ luật Lao động VN.
    Trả về các đoạn văn bản luật phù hợp nhất với câu hỏi.
    """
    retriever = get_retriever()
    docs = retriever.search(query, k=3)

    if not docs:
        return "Không tìm thấy điều khoản liên quan trong knowledge base."

    results = []
    for i, doc in enumerate(docs, 1):
        source = doc.metadata.get("source", "Bộ luật Lao động")
        article = doc.metadata.get("article", "")
        results.append(f"[{i}] {source} {article}:\n{doc.page_content}")

    return "\n\n".join(results)


# ============================================================
# 3. A2A TOOLS — Gọi Sub-agents chuyên biệt
# ============================================================

OVERTIME_AGENT_URL = os.getenv("OVERTIME_AGENT_URL", "http://localhost:8001")
LEAVE_AGENT_URL = os.getenv("LEAVE_AGENT_URL", "http://localhost:8002")
COMPLIANCE_AGENT_URL = os.getenv("COMPLIANCE_AGENT_URL", "http://localhost:8003")


def _call_a2a_agent(agent_url: str, task: str) -> str:
    """
    Gọi một A2A sub-agent theo giao thức A2A của LangChain.
    Mỗi sub-agent là một FastAPI server expose endpoint /tasks/send
    """
    payload = {
        "id": "task-001",
        "message": {
            "role": "user",
            "parts": [{"type": "text", "text": task}],
        }
    }
    try:
        response = httpx.post(
            f"{agent_url}/tasks/send",
            json=payload,
            timeout=60,
        )
        result = response.json()
        # Lấy text từ response A2A
        parts = result.get("result", {}).get("parts", [])
        return "\n".join(p.get("text", "") for p in parts if p.get("type") == "text")
    except httpx.ConnectError:
        return f"Không thể kết nối agent tại {agent_url}."
    except Exception as e:
        return f"Lỗi A2A: {str(e)}"


def analyze_overtime_detail(task_description: str) -> str:
    """
    Gọi OvertimeAgent — phân tích chi tiết tình trạng làm thêm giờ.
    Dùng khi cần phân tích sâu: xu hướng OT theo tuần, so sánh phòng ban, v.v.
    """
    return _call_a2a_agent(OVERTIME_AGENT_URL, task_description)


def analyze_leave_policy(task_description: str) -> str:
    """
    Gọi LeaveAgent — kiểm tra chính sách nghỉ phép.
    Dùng khi cần: kiểm tra ngày phép còn lại, vi phạm quy định nghỉ phép.
    """
    return _call_a2a_agent(LEAVE_AGENT_URL, task_description)


def generate_compliance_report(task_description: str) -> str:
    """
    Gọi ComplianceAgent — tổng hợp báo cáo tuân thủ luật lao động.
    Dùng khi cần: báo cáo tổng hợp, xuất danh sách vi phạm theo bộ phận.
    """
    return _call_a2a_agent(COMPLIANCE_AGENT_URL, task_description)


# ============================================================
# EXPORT: Danh sách Tool cho AgentExecutor
# ============================================================

def get_all_tools() -> list:
    """Trả về toàn bộ Tool để đăng ký với AgentExecutor."""
    return [
        # MCP Tools
        StructuredTool.from_function(
            func=query_overtime_violations,
            name="query_overtime_violations",
            description=(
                "Truy vấn database PMS để lấy danh sách nhân viên vi phạm giới hạn làm thêm giờ (OT). "
                "Sử dụng khi người dùng hỏi về vi phạm OT trong tháng/năm cụ thể. "
                "Trả về danh sách nhân viên kèm tổng giờ OT và mức vượt."
            ),
            args_schema=OvertimeQueryInput,
        ),
        StructuredTool.from_function(
            func=query_employee_attendance,
            name="query_employee_attendance",
            description=(
                "Truy vấn lịch sử chấm công chi tiết của một nhân viên trong khoảng thời gian. "
                "Sử dụng khi cần xem giờ vào/ra, tổng giờ làm, ngày nghỉ của một nhân viên cụ thể."
            ),
            args_schema=AttendanceQueryInput,
        ),
        # RAG Tool
        Tool(
            name="search_labor_law",
            func=search_labor_law,
            description=(
                "Tra cứu Bộ luật Lao động Việt Nam 2019 và các nghị định liên quan. "
                "Sử dụng khi cần biết quy định pháp luật về: giờ làm việc, OT, nghỉ phép, "
                "nghỉ lễ, thời gian nghỉ ngơi. Truyền vào câu hỏi bằng tiếng Việt."
            ),
        ),
        # A2A Tools
        Tool(
            name="analyze_overtime_detail",
            func=analyze_overtime_detail,
            description=(
                "Gọi OvertimeAgent để phân tích chuyên sâu về tình trạng làm thêm giờ. "
                "Dùng khi cần: phân tích xu hướng OT theo thời gian, so sánh giữa các phòng ban, "
                "dự báo nguy cơ vi phạm. Truyền vào mô tả yêu cầu phân tích cụ thể."
            ),
        ),
        Tool(
            name="analyze_leave_policy",
            func=analyze_leave_policy,
            description=(
                "Gọi LeaveAgent để kiểm tra tuân thủ chính sách nghỉ phép. "
                "Dùng khi cần: kiểm tra nhân viên chưa nghỉ phép đủ, vi phạm quy định nghỉ tối thiểu."
            ),
        ),
        Tool(
            name="generate_compliance_report",
            func=generate_compliance_report,
            description=(
                "Gọi ComplianceAgent để tổng hợp báo cáo tuân thủ luật lao động toàn diện. "
                "Dùng khi người dùng yêu cầu báo cáo tổng thể, xuất Excel, hoặc tóm tắt vi phạm."
            ),
        ),
    ]
