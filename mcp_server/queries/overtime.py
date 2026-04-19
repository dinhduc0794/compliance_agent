"""
mcp_server/queries/overtime.py
================================
SQL queries phát hiện vi phạm giờ làm thêm theo Bộ luật Lao động VN 2019.

=== CĂN CỨ PHÁP LÝ ===

Điều 107, Bộ luật Lao động 2019:
  Khoản 2: Tổng số giờ làm thêm không quá 50 giờ trong 01 tháng.
  Khoản 2: Tổng số giờ làm thêm không quá 200 giờ trong 01 năm,
           trừ một số trường hợp đặc biệt (không quá 300 giờ/năm).

Điều 108, Bộ luật Lao động 2019:
  Số giờ làm thêm trong ngày không quá 50% số giờ làm việc bình thường.
  Ví dụ: làm 8h/ngày → OT tối đa 4h/ngày.

Điều 105, Bộ luật Lao động 2019:
  Thời giờ làm việc bình thường: không quá 8h/ngày, 48h/tuần.

=== LƯU Ý KHI VIẾT QUERY ===
- Schema thực tế của PMS có thể khác với ví dụ dưới đây
- Bạn cần kiểm tra lại tên bảng/cột với team PMS
- Các query này là template — cần điều chỉnh theo schema thực tế
"""

import pyodbc
from mcp_server.db import execute_query, format_as_table


# Giới hạn theo Điều 107
OT_LIMIT_MONTHLY_HOURS = 50   # Giờ OT tối đa/tháng
OT_LIMIT_YEARLY_HOURS = 200   # Giờ OT tối đa/năm (thông thường)
OT_LIMIT_DAILY_PERCENT = 0.5  # OT tối đa = 50% giờ làm bình thường


def query_overtime_violations_sql(
    conn: pyodbc.Connection,
    month: int,
    year: int,
    department: str = "ALL",
) -> str:
    """
    Tìm nhân viên có tổng OT trong tháng vượt giới hạn 50h (Điều 107).

    Query logic:
      1. GROUP BY nhân viên, tính SUM(OT_HOURS) trong tháng
      2. Lọc những người có tổng OT > 50h
      3. JOIN với EMPLOYEES để lấy tên, phòng ban
      4. Tính mức vượt = tổng OT - 50
    """
    dept_filter = "" if department == "ALL" else "AND e.DEPT_CODE = ?"
    params = (year, month) if department == "ALL" else (year, month, department)

    sql = f"""
    SELECT
        e.EMP_ID                                    AS [Mã NV],
        e.EMP_NAME                                  AS [Họ tên],
        d.DEPT_NAME                                 AS [Phòng ban],
        SUM(a.OT_HOURS)                             AS [Tổng OT (h)],
        {OT_LIMIT_MONTHLY_HOURS}                    AS [Giới hạn (h)],
        SUM(a.OT_HOURS) - {OT_LIMIT_MONTHLY_HOURS}  AS [Vượt (h)],
        COUNT(CASE WHEN a.OT_HOURS > 0 THEN 1 END)  AS [Số ngày OT]
    FROM
        ATTENDANCE_LOG a
        INNER JOIN EMPLOYEES e ON a.EMP_ID = e.EMP_ID
        LEFT JOIN DEPARTMENTS d ON e.DEPT_CODE = d.DEPT_CODE
    WHERE
        YEAR(a.WORK_DATE) = ?
        AND MONTH(a.WORK_DATE) = ?
        {dept_filter}
    GROUP BY
        e.EMP_ID, e.EMP_NAME, d.DEPT_NAME
    HAVING
        SUM(a.OT_HOURS) > {OT_LIMIT_MONTHLY_HOURS}
    ORDER BY
        SUM(a.OT_HOURS) DESC
    """

    rows = execute_query(conn, sql, params)

    if not rows:
        dept_info = f"phòng ban {department}" if department != "ALL" else "toàn công ty"
        return (
            f"✅ Không có nhân viên nào vi phạm giới hạn OT tháng {month}/{year} "
            f"({dept_info}).\n"
            f"Căn cứ: Điều 107, Bộ luật Lao động 2019 — OT không quá {OT_LIMIT_MONTHLY_HOURS}h/tháng."
        )

    header = (
        f"⚠️ Vi phạm giờ làm thêm tháng {month}/{year} "
        f"(Điều 107, BLLĐ 2019 — giới hạn {OT_LIMIT_MONTHLY_HOURS}h/tháng):\n\n"
    )
    return header + format_as_table(rows)


def query_yearly_overtime_sql(conn: pyodbc.Connection, year: int) -> str:
    """
    Lấy tổng OT lũy kế từ đầu năm cho tất cả nhân viên.
    Phát hiện nguy cơ vi phạm giới hạn 200h/năm (Điều 107).
    """
    sql = f"""
    SELECT
        e.EMP_ID                    AS [Mã NV],
        e.EMP_NAME                  AS [Họ tên],
        d.DEPT_NAME                 AS [Phòng ban],
        SUM(a.OT_HOURS)             AS [Tổng OT YTD (h)],
        {OT_LIMIT_YEARLY_HOURS}     AS [Giới hạn năm (h)],
        CASE
            WHEN SUM(a.OT_HOURS) > {OT_LIMIT_YEARLY_HOURS}
            THEN 'VI PHẠM'
            WHEN SUM(a.OT_HOURS) > {OT_LIMIT_YEARLY_HOURS * 0.8}
            THEN 'NGUY CƠ CAO'
            WHEN SUM(a.OT_HOURS) > {OT_LIMIT_YEARLY_HOURS * 0.6}
            THEN 'CẦN THEO DÕI'
            ELSE 'AN TOÀN'
        END                         AS [Trạng thái]
    FROM
        ATTENDANCE_LOG a
        INNER JOIN EMPLOYEES e ON a.EMP_ID = e.EMP_ID
        LEFT JOIN DEPARTMENTS d ON e.DEPT_CODE = d.DEPT_CODE
    WHERE
        YEAR(a.WORK_DATE) = ?
        AND a.OT_HOURS > 0
    GROUP BY
        e.EMP_ID, e.EMP_NAME, d.DEPT_NAME
    HAVING
        SUM(a.OT_HOURS) > {OT_LIMIT_YEARLY_HOURS * 0.6}
    ORDER BY
        SUM(a.OT_HOURS) DESC
    """

    rows = execute_query(conn, sql, (year,))

    if not rows:
        return f"✅ Không có nhân viên nào đang ở mức nguy cơ vi phạm OT năm {year}."

    header = (
        f"📊 Tình trạng OT lũy kế năm {year} "
        f"(Điều 107, BLLĐ 2019 — giới hạn {OT_LIMIT_YEARLY_HOURS}h/năm):\n\n"
    )
    return header + format_as_table(rows)
