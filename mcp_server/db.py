"""
mcp_server/db.py
================
Quản lý kết nối đến MS SQL Server.

pyodbc là thư viện Python chuẩn để kết nối MS SQL Server.
Cần cài ODBC Driver 17 for SQL Server trên máy host.

Cài ODBC Driver:
  Ubuntu/Debian:
    curl -sSL https://packages.microsoft.com/ubuntu/20.04/prod/pool/main/m/msodbcsql17/...
  macOS:
    brew install --cask microsoft-azure-data-studio (bao gồm ODBC driver)
  Windows:
    Tải từ Microsoft: "ODBC Driver 17 for SQL Server"
"""

import os
import pyodbc
from sqlalchemy import create_engine, text
from sqlalchemy.pool import QueuePool
from dotenv import load_dotenv
from loguru import logger

load_dotenv()


def get_connection_string() -> str:
    """Tạo connection string từ biến môi trường."""
    server = os.getenv("MSSQL_SERVER", "localhost")
    port = os.getenv("MSSQL_PORT", "1433")
    database = os.getenv("MSSQL_DATABASE", "PMS_DEV")
    username = os.getenv("MSSQL_USERNAME", "sa")
    password = os.getenv("MSSQL_PASSWORD", "")

    return (
        f"DRIVER={{ODBC Driver 17 for SQL Server}};"
        f"SERVER={server},{port};"
        f"DATABASE={database};"
        f"UID={username};"
        f"PWD={password};"
        f"TrustServerCertificate=yes;"  # Cho dev environment
    )


def get_db_connection() -> pyodbc.Connection:
    """
    Tạo kết nối đến MS SQL Server.
    Mỗi lần gọi Tool sẽ tạo 1 connection mới và đóng sau khi dùng.

    Production: dùng connection pool (SQLAlchemy engine) thay vì
    tạo/đóng connection mỗi lần.
    """
    conn_str = get_connection_string()
    try:
        conn = pyodbc.connect(conn_str, timeout=10)
        logger.debug("DB connection established")
        return conn
    except pyodbc.Error as e:
        logger.error(f"Không thể kết nối MS SQL: {e}")
        raise ConnectionError(
            f"Không thể kết nối database PMS. "
            f"Kiểm tra lại thông tin trong file .env và đảm bảo SQL Server đang chạy."
        )


def execute_query(conn: pyodbc.Connection, sql: str, params: tuple = ()) -> list[dict]:
    """
    Thực thi SQL query và trả về danh sách dict.

    Args:
        conn: pyodbc connection
        sql: câu SQL (dùng ? làm placeholder cho params)
        params: tuple các tham số

    Returns:
        List of dicts, mỗi dict là một row với key là tên cột

    Ví dụ:
        rows = execute_query(conn,
            "SELECT * FROM EMPLOYEES WHERE DEPT_CODE = ?",
            ("IT",)
        )
        # rows = [{"EMP_ID": "E001", "EMP_NAME": "Nguyễn Văn A", ...}, ...]
    """
    cursor = conn.cursor()
    cursor.execute(sql, params)
    columns = [col[0] for col in cursor.description]
    rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
    cursor.close()
    return rows


def format_as_table(rows: list[dict], max_rows: int = 50) -> str:
    """
    Format kết quả query thành bảng text dễ đọc cho LLM.

    LLM hiểu dữ liệu dạng text table tốt hơn dạng JSON raw.
    """
    if not rows:
        return "Không có dữ liệu."

    if len(rows) > max_rows:
        rows = rows[:max_rows]
        truncated = True
    else:
        truncated = False

    headers = list(rows[0].keys())
    # Tính độ rộng mỗi cột
    col_widths = {h: max(len(h), max(len(str(r.get(h, ""))) for r in rows)) for h in headers}

    header_line = " | ".join(h.ljust(col_widths[h]) for h in headers)
    separator = "-+-".join("-" * col_widths[h] for h in headers)
    data_lines = [
        " | ".join(str(row.get(h, "")).ljust(col_widths[h]) for h in headers)
        for row in rows
    ]

    result = f"{header_line}\n{separator}\n" + "\n".join(data_lines)
    if truncated:
        result += f"\n... (chỉ hiển thị {max_rows} dòng đầu tiên)"

    return result
