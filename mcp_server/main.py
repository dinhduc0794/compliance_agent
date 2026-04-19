"""
mcp_server/main.py
==================
MCP Server — cầu nối giữa Agent và MS SQL Server (PMS Database).

Model Context Protocol (MCP) là giao thức chuẩn hóa cách LLM Agent
tương tác với "tools" bên ngoài. MCP Server expose 3 loại:
  - Resources: dữ liệu tĩnh Agent có thể đọc (schema DB, config)
  - Tools: hành động Agent có thể thực hiện (query DB)
  - Prompts: template sẵn có

Chạy server này: python mcp_server/main.py
Port mặc định: 8004
"""

import asyncio
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp import types
from loguru import logger

from mcp_server.db import get_db_connection
from mcp_server.queries.overtime import (
    query_overtime_violations_sql,
    query_yearly_overtime_sql,
)
from mcp_server.queries.attendance import query_employee_attendance_sql
from mcp_server.queries.employee import query_employee_info_sql

# Khởi tạo MCP Server
server = Server("pms-mcp-server")


# ============================================================
# RESOURCES — Dữ liệu tĩnh Agent có thể đọc
# ============================================================

@server.list_resources()
async def list_resources() -> list[types.Resource]:
    """Liệt kê các resource có sẵn."""
    return [
        types.Resource(
            uri="pms://schema/overview",
            name="PMS Database Schema Overview",
            description="Tổng quan cấu trúc database PMS: danh sách bảng và ý nghĩa",
            mimeType="text/plain",
        ),
    ]


@server.read_resource()
async def read_resource(uri: str) -> str:
    """Đọc nội dung một resource."""
    if uri == "pms://schema/overview":
        return """
PMS Database Schema Overview
==============================
Bảng chính trong PMS Database (MS SQL Server):

1. EMPLOYEES (Nhân viên)
   - EMP_ID: Mã nhân viên (PK)
   - EMP_NAME: Họ tên
   - DEPT_CODE: Mã phòng ban
   - POSITION: Chức vụ
   - JOIN_DATE: Ngày vào làm
   - CONTRACT_TYPE: Loại hợp đồng (FULL_TIME, PART_TIME)
   - WORK_HOURS_PER_DAY: Giờ làm việc bình thường/ngày (thường là 8)

2. ATTENDANCE_LOG (Chấm công)
   - LOG_ID: ID bản ghi (PK)
   - EMP_ID: Mã nhân viên (FK → EMPLOYEES)
   - WORK_DATE: Ngày làm việc
   - CHECK_IN: Giờ check-in
   - CHECK_OUT: Giờ check-out
   - TOTAL_HOURS: Tổng giờ làm (tính tự động)
   - OT_HOURS: Giờ OT trong ngày (TOTAL_HOURS - WORK_HOURS_PER_DAY, min 0)
   - IS_HOLIDAY: Có phải ngày lễ không (0/1)

3. DEPARTMENTS (Phòng ban)
   - DEPT_CODE: Mã phòng ban (PK)
   - DEPT_NAME: Tên phòng ban
   - MANAGER_ID: Mã trưởng bộ phận

4. LEAVE_REQUESTS (Đăng ký nghỉ)
   - REQ_ID: ID yêu cầu (PK)
   - EMP_ID: Mã nhân viên (FK)
   - LEAVE_TYPE: Loại nghỉ (ANNUAL/SICK/UNPAID/...)
   - FROM_DATE: Ngày bắt đầu nghỉ
   - TO_DATE: Ngày kết thúc nghỉ
   - DAYS_COUNT: Số ngày nghỉ
   - STATUS: Trạng thái (APPROVED/PENDING/REJECTED)
"""
    raise ValueError(f"Resource không tồn tại: {uri}")


# ============================================================
# TOOLS — Hành động Agent có thể thực hiện
# ============================================================

@server.list_tools()
async def list_tools() -> list[types.Tool]:
    """Liệt kê các tool có sẵn cho Agent."""
    return [
        types.Tool(
            name="query_overtime_violations",
            description=(
                "Lấy danh sách nhân viên có giờ OT vượt giới hạn theo Bộ luật Lao động VN "
                "(>50h/tháng hoặc >200h/năm). Trả về danh sách kèm chi tiết vi phạm."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "month": {"type": "integer", "description": "Tháng (1-12)"},
                    "year": {"type": "integer", "description": "Năm (ví dụ: 2026)"},
                    "department": {
                        "type": "string",
                        "description": "Mã phòng ban hoặc 'ALL'",
                        "default": "ALL",
                    },
                },
                "required": ["month", "year"],
            },
        ),
        types.Tool(
            name="query_yearly_overtime",
            description=(
                "Lấy tổng giờ OT lũy kế từ đầu năm đến tháng hiện tại cho tất cả nhân viên. "
                "Dùng để phát hiện nguy cơ vi phạm giới hạn 200h/năm."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "year": {"type": "integer", "description": "Năm cần kiểm tra"},
                },
                "required": ["year"],
            },
        ),
        types.Tool(
            name="query_employee_attendance",
            description=(
                "Lấy lịch sử chấm công chi tiết theo ngày của một nhân viên "
                "trong khoảng thời gian xác định."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "employee_id": {"type": "string", "description": "Mã nhân viên"},
                    "from_date": {"type": "string", "description": "Ngày bắt đầu (YYYY-MM-DD)"},
                    "to_date": {"type": "string", "description": "Ngày kết thúc (YYYY-MM-DD)"},
                },
                "required": ["employee_id", "from_date", "to_date"],
            },
        ),
        types.Tool(
            name="query_employee_info",
            description="Lấy thông tin cơ bản của một nhân viên theo mã nhân viên hoặc tên.",
            inputSchema={
                "type": "object",
                "properties": {
                    "search_term": {
                        "type": "string",
                        "description": "Mã nhân viên hoặc tên (tìm gần đúng)",
                    },
                },
                "required": ["search_term"],
            },
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict) -> list[types.TextContent]:
    """Thực thi một tool khi Agent yêu cầu."""
    logger.info(f"MCP Tool called: {name} | args: {arguments}")

    try:
        conn = get_db_connection()

        if name == "query_overtime_violations":
            result = query_overtime_violations_sql(
                conn,
                month=arguments["month"],
                year=arguments["year"],
                department=arguments.get("department", "ALL"),
            )

        elif name == "query_yearly_overtime":
            result = query_yearly_overtime_sql(conn, year=arguments["year"])

        elif name == "query_employee_attendance":
            result = query_employee_attendance_sql(
                conn,
                employee_id=arguments["employee_id"],
                from_date=arguments["from_date"],
                to_date=arguments["to_date"],
            )

        elif name == "query_employee_info":
            result = query_employee_info_sql(conn, search_term=arguments["search_term"])

        else:
            result = f"Tool không tồn tại: {name}"

        conn.close()
        return [types.TextContent(type="text", text=result)]

    except Exception as e:
        logger.error(f"MCP Tool error: {e}")
        return [types.TextContent(type="text", text=f"Lỗi thực thi tool: {str(e)}")]


# ============================================================
# Entry point
# ============================================================

async def main():
    """Chạy MCP Server qua stdio transport."""
    logger.info("MCP Server (PMS) đang khởi động...")
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options(),
        )

if __name__ == "__main__":
    asyncio.run(main())
