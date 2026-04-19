# Hướng dẫn làm việc với Database PMS

## Bước 1 — Restore database dump

Khi nhận được file dump từ team PMS (thường là file `.bak`):

```bash
# Restore trên SQL Server Management Studio (SSMS):
# 1. Right-click "Databases" → Restore Database
# 2. Chọn file .bak → Đổi tên DB thành "PMS_DEV"
# 3. Click OK

# Hoặc qua sqlcmd:
sqlcmd -S localhost -U sa -P YourPassword -Q "
RESTORE DATABASE PMS_DEV
FROM DISK = 'C:\dump\pms_dump.bak'
WITH MOVE 'PMS_Data' TO 'C:\data\PMS_DEV.mdf',
     MOVE 'PMS_Log'  TO 'C:\data\PMS_DEV.ldf',
     REPLACE
"
```

## Bước 2 — Khám phá schema thực tế

Chạy các query sau để hiểu cấu trúc DB thực tế (quan trọng vì schema ví dụ
trong code là GIẢ ĐỊNH — bạn cần điều chỉnh theo schema thực):

```sql
-- Xem tất cả bảng trong database
SELECT TABLE_NAME, TABLE_TYPE
FROM INFORMATION_SCHEMA.TABLES
WHERE TABLE_TYPE = 'BASE TABLE'
ORDER BY TABLE_NAME;

-- Xem cột của một bảng (thay 'ATTENDANCE_LOG' bằng tên bảng thực)
SELECT
    COLUMN_NAME,
    DATA_TYPE,
    IS_NULLABLE,
    COLUMN_DEFAULT
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_NAME = 'ATTENDANCE_LOG'
ORDER BY ORDINAL_POSITION;

-- Xem sample data (10 dòng đầu)
SELECT TOP 10 * FROM ATTENDANCE_LOG;

-- Xem foreign keys
SELECT
    fk.name AS FK_Name,
    tp.name AS Parent_Table,
    tr.name AS Referenced_Table
FROM sys.foreign_keys fk
JOIN sys.tables tp ON fk.parent_object_id = tp.object_id
JOIN sys.tables tr ON fk.referenced_object_id = tr.object_id;
```

## Bước 3 — Map schema thực tế vào code

Sau khi chạy các query trên và hiểu schema PMS thực tế, cập nhật:

1. `mcp_server/db.py` → hàm `read_resource()`: cập nhật schema overview
2. `mcp_server/queries/overtime.py` → sửa tên bảng/cột thực tế
3. `mcp_server/queries/attendance.py` → sửa tên bảng/cột thực tế
4. `mcp_server/queries/employee.py` → sửa tên bảng/cột thực tế

## Bước 4 — Validate query nghiệp vụ

Sau khi sửa query, validate bằng cách:

```sql
-- Test query OT violations tháng 4/2026
-- (Thay tên bảng/cột theo schema thực tế của bạn)
SELECT
    e.EMP_ID,
    e.EMP_NAME,
    SUM(a.OT_HOURS) AS total_ot,
    50 AS legal_limit,
    SUM(a.OT_HOURS) - 50 AS over_limit
FROM ATTENDANCE_LOG a
JOIN EMPLOYEES e ON a.EMP_ID = e.EMP_ID
WHERE YEAR(a.WORK_DATE) = 2026 AND MONTH(a.WORK_DATE) = 4
GROUP BY e.EMP_ID, e.EMP_NAME
HAVING SUM(a.OT_HOURS) > 50
ORDER BY total_ot DESC;
```

Kết quả phải hợp lý — nếu trả về 0 dòng mà bạn biết có OT,
kiểm tra lại tên cột và logic tính OT_HOURS trong schema thực tế.

## Checklist khi nhận schema mới

- [ ] Xác nhận tên bảng chứa thông tin nhân viên
- [ ] Xác nhận tên bảng chứa dữ liệu chấm công
- [ ] Xác nhận cách tính OT (có cột riêng hay tính từ TOTAL - NORMAL?)
- [ ] Xác nhận định dạng DATE/DATETIME của WORK_DATE và CHECK_IN/OUT
- [ ] Test query tính tổng OT tháng cho 1 nhân viên cụ thể, kiểm tra số liệu
- [ ] Cập nhật resource schema trong mcp_server/main.py
