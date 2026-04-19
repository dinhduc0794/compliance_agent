# Tài liệu tham chiếu — Bộ luật Lao động VN 2019
# (Luật số 45/2019/QH14, hiệu lực từ 01/01/2021)
# Chương VII: Thời giờ làm việc, thời giờ nghỉ ngơi

---

## Điều 105 — Thời giờ làm việc bình thường

> Khoản 1: Thời giờ làm việc bình thường không quá **08 giờ trong 01 ngày**
> và **48 giờ trong 01 tuần**.

> Khoản 2: Người sử dụng lao động có quyền quy định thời giờ làm việc
> theo ngày hoặc tuần nhưng phải thông báo cho người lao động biết;
> trường hợp theo tuần thì thời giờ làm việc bình thường không quá
> **10 giờ trong 01 ngày** và **48 giờ trong 01 tuần**.

**Ngưỡng phát hiện vi phạm trong query:**
- Ngày: `TOTAL_HOURS > 10` → cảnh báo (nếu tính thêm ca làm bình thường)
- Tuần: `SUM(DAILY_NORMAL_HOURS) > 48` theo tuần

---

## Điều 106 — Giờ làm việc ban đêm

> Giờ làm việc ban đêm được tính từ **22 giờ đến 06 giờ sáng hôm sau**.

**Ý nghĩa:** Nhân viên làm ca đêm được tính thêm lương phụ cấp.
Cần identify trong query: `CHECK_IN < '06:00' OR CHECK_OUT > '22:00'`

---

## Điều 107 — Làm thêm giờ ⭐ QUAN TRỌNG NHẤT

> Khoản 2:
> - Không quá **50 giờ trong 01 tháng**
> - Không quá **200 giờ trong 01 năm**, trừ một số trường hợp đặc biệt,
>   người sử dụng lao động được sử dụng người lao động làm thêm giờ
>   không quá **300 giờ trong 01 năm**

**Trường hợp được làm đến 300h/năm (Khoản 3):**
- Sản xuất, gia công hàng xuất khẩu
- Điện, viễn thông, thăm dò khai thác dầu khí
- Cấp thoát nước, phòng chống thiên tai
- Một số ngành đặc thù khác theo Chính phủ quy định

**Ngưỡng phát hiện vi phạm:**
```sql
-- Vi phạm tháng
HAVING SUM(OT_HOURS) > 50

-- Vi phạm năm (mức chuẩn)
HAVING SUM(OT_HOURS) > 200

-- Cảnh báo sớm (80% giới hạn năm)
HAVING SUM(OT_HOURS) > 160
```

---

## Điều 108 — Điều kiện làm thêm giờ

> Khoản 2: Số giờ làm thêm của người lao động trong **01 ngày** không quá
> **50% số giờ làm việc bình thường** trong ngày đó.

**Ví dụ:** Làm bình thường 8h/ngày → OT tối đa **4h/ngày**

**Ngưỡng phát hiện vi phạm:**
```sql
-- Vi phạm OT ngày (giả sử 8h/ngày bình thường)
WHERE OT_HOURS > (WORK_HOURS_PER_DAY * 0.5)
```

---

## Điều 109 — Nghỉ trong giờ làm việc

> Khoản 1: Người làm việc liên tục từ **06 giờ trở lên** trong một ngày
> được nghỉ giữa giờ ít nhất **30 phút liên tục**, tính vào giờ làm việc.

> Khoản 2: Người làm việc **ca đêm** được nghỉ giữa giờ ít nhất **45 phút**.

---

## Điều 110 — Nghỉ chuyển ca

> Người lao động làm việc theo ca được nghỉ ít nhất **12 giờ trước khi
> chuyển sang ca làm việc khác**.

**Ngưỡng phát hiện vi phạm:**
```sql
-- Phát hiện ca liên tiếp không đủ 12h nghỉ
-- (So sánh CHECK_OUT ngày trước với CHECK_IN ngày sau cho cùng nhân viên)
WHERE DATEDIFF(HOUR, prev_checkout, curr_checkin) < 12
```

---

## Điều 111 — Nghỉ hằng tuần

> Khoản 1: Mỗi tuần, người lao động được nghỉ ít nhất **24 giờ liên tục**.

> Khoản 2: Ngày nghỉ hằng tuần là ngày Chủ nhật. Trường hợp đặc biệt,
> có thể bố trí ngày nghỉ hằng tuần vào một ngày khác trong tuần.

---

## Điều 112 — Nghỉ lễ, tết

Ngày nghỉ lễ, tết có hưởng lương:
- Tết Dương lịch: 01 ngày (01/01)
- Tết Âm lịch: 05 ngày
- Ngày Chiến thắng: 01 ngày (30/4)
- Ngày Quốc tế Lao động: 01 ngày (01/5)
- Ngày Quốc khánh: 02 ngày (02/9 + 01 ngày liền kề)
- Ngày Giỗ Tổ Hùng Vương: 01 ngày (10/3 Âm lịch)

**Tổng: 11 ngày/năm**

---

## Điều 113 — Nghỉ hằng năm ⭐

> Khoản 1: Người lao động làm đủ **12 tháng** cho một người sử dụng lao động
> thì được nghỉ hằng năm, hưởng nguyên lương:
> - **12 ngày** làm việc (làm việc trong điều kiện bình thường)
> - **14 ngày** (làm nghề, công việc nặng nhọc, độc hại, nguy hiểm)
> - **16 ngày** (làm nghề, công việc đặc biệt nặng nhọc)

> Khoản 2: Cứ đủ **05 năm** làm việc thêm **01 ngày** nghỉ hằng năm.

**Công thức tính:**
```
Ngày phép = 12 + FLOOR(năm_thâm_niên / 5)
```

---

## Điều 115 — Nghỉ việc riêng, nghỉ không hưởng lương

Nghỉ có hưởng lương:
- Kết hôn: **03 ngày**
- Con kết hôn: **01 ngày**
- Bố/mẹ (kể cả bên vợ/chồng), vợ/chồng, con mất: **03 ngày**

---

## Tóm tắt các ngưỡng số để hardcode vào query

| Quy định | Giá trị | Điều |
|----------|---------|------|
| Giờ làm bình thường/ngày | ≤ 8h (hoặc ≤ 10h nếu tính theo tuần) | 105 |
| Giờ làm bình thường/tuần | ≤ 48h | 105 |
| OT tối đa/ngày | ≤ 50% giờ bình thường (= 4h nếu 8h/ngày) | 108 |
| OT tối đa/tháng | ≤ 50h | 107 |
| OT tối đa/năm (thông thường) | ≤ 200h | 107 |
| OT tối đa/năm (đặc thù) | ≤ 300h | 107 |
| Nghỉ giữa ca | ≥ 30 phút | 109 |
| Nghỉ giữa 2 ca | ≥ 12h | 110 |
| Nghỉ hằng tuần | ≥ 24h liên tục | 111 |
| Nghỉ hằng năm (≥ 1 năm, thông thường) | ≥ 12 ngày | 113 |
