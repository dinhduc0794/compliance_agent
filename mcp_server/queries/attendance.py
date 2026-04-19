"""
mcp_server/queries/attendance.py
==================================
SQL queries tra cứu lịch sử chấm công nhân viên.
"""

import pyodbc
from mcp_server.db import execute_query, format_as_table


def query_employee_attendance_sql(
    conn: pyodbc.Connection,
    employee_id: str,
    from_date: str,
    to_date: str,
) -> str:
    """
    Lấy lịch sử chấm công chi tiết của một nhân viên.
    Bao gồm: giờ vào, giờ ra, tổng giờ làm, giờ OT mỗi ngày.

    Điều 108, BLLĐ 2019: OT trong ngày ≤ 50% giờ làm bình thường
    → Cột [OT Status] sẽ cảnh báo nếu OT ngày > 4h (với 8h/ngày bình thường)
    """
    sql = """
    SELECT
        a.WORK_DATE                     AS [Ngày],
        FORMAT(a.CHECK_IN, 'HH:mm')     AS [Check-in],
        FORMAT(a.CHECK_OUT, 'HH:mm')    AS [Check-out],
        CAST(a.TOTAL_HOURS AS DECIMAL(5,1)) AS [Tổng giờ],
        CAST(a.OT_HOURS AS DECIMAL(5,1))    AS [OT (h)],
        CASE
            WHEN a.IS_HOLIDAY = 1 THEN 'Ngày lễ'
            WHEN DATEPART(WEEKDAY, a.WORK_DATE) IN (1,7) THEN 'Cuối tuần'
            ELSE 'Ngày thường'
        END                             AS [Loại ngày],
        CASE
            WHEN a.OT_HOURS > e.WORK_HOURS_PER_DAY * 0.5
            THEN '⚠️ OT quá 50%'
            WHEN a.OT_HOURS > 0 THEN 'OT bình thường'
            ELSE '-'
        END                             AS [OT Status]
    FROM
        ATTENDANCE_LOG a
        INNER JOIN EMPLOYEES e ON a.EMP_ID = e.EMP_ID
    WHERE
        a.EMP_ID = ?
        AND a.WORK_DATE BETWEEN ? AND ?
    ORDER BY
        a.WORK_DATE DESC
    """

    rows = execute_query(conn, sql, (employee_id, from_date, to_date))

    if not rows:
        return f"Không tìm thấy dữ liệu chấm công cho nhân viên {employee_id} trong khoảng {from_date} → {to_date}."

    # Tính tổng
    total_hours = sum(float(r.get("Tổng giờ", 0) or 0) for r in rows)
    total_ot = sum(float(r.get("OT (h)", 0) or 0) for r in rows)

    header = f"📋 Lịch sử chấm công nhân viên {employee_id} ({from_date} → {to_date}):\n\n"
    footer = f"\n\nTổng kết: {len(rows)} ngày | Tổng giờ làm: {total_hours:.1f}h | Tổng OT: {total_ot:.1f}h"

    return header + format_as_table(rows) + footer
