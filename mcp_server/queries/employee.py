"""
mcp_server/queries/employee.py
================================
SQL queries tra cứu thông tin nhân viên.
"""

import pyodbc
from mcp_server.db import execute_query, format_as_table


def query_employee_info_sql(conn: pyodbc.Connection, search_term: str) -> str:
    """
    Tìm kiếm thông tin nhân viên theo mã hoặc tên (tìm gần đúng với LIKE).
    """
    sql = """
    SELECT
        e.EMP_ID            AS [Mã NV],
        e.EMP_NAME          AS [Họ tên],
        d.DEPT_NAME         AS [Phòng ban],
        e.POSITION          AS [Chức vụ],
        e.CONTRACT_TYPE     AS [Loại HĐ],
        e.JOIN_DATE         AS [Ngày vào làm],
        e.WORK_HOURS_PER_DAY AS [Giờ làm/ngày]
    FROM
        EMPLOYEES e
        LEFT JOIN DEPARTMENTS d ON e.DEPT_CODE = d.DEPT_CODE
    WHERE
        e.EMP_ID LIKE ?
        OR e.EMP_NAME LIKE ?
    ORDER BY
        e.EMP_NAME
    """

    # LIKE pattern: tìm chuỗi có chứa search_term
    pattern = f"%{search_term}%"
    rows = execute_query(conn, sql, (pattern, pattern))

    if not rows:
        return f"Không tìm thấy nhân viên nào khớp với '{search_term}'."

    return f"🔍 Kết quả tìm kiếm '{search_term}':\n\n" + format_as_table(rows)
