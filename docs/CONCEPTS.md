# Giải thích kỹ thuật chi tiết — nlap-nfi-agent

> Tài liệu này dành cho intern/developer mới join dự án.
> Đọc hết file này trước khi đọc code.

---

## 1. Agent là gì? Tại sao không chỉ dùng ChatGPT?

**ChatGPT / LLM đơn thuần** chỉ có thể:
- Nhận text input → sinh text output
- Dựa vào kiến thức được train sẵn (có cutoff date)
- Không thể truy cập database thực tế, không thể thực hiện hành động

**Agent** = LLM + Tools + Memory + Planning loop

```
Agent có thể:
  ✅ Query database thực tế (qua MCP)
  ✅ Tra cứu tài liệu (qua RAG)
  ✅ Gọi API bên ngoài
  ✅ Lập kế hoạch nhiều bước để giải quyết vấn đề phức tạp
  ✅ Nhớ context hội thoại
```

---

## 2. ReAct Pattern — Não bộ của Agent

ReAct = **Re**asoning + **Act**ing. Đây là cách LLM "suy nghĩ" và "hành động":

```
User: "Tháng 4/2026 có nhân viên nào OT quá giới hạn không?"

Thought: Tôi cần query database để biết tổng OT tháng 4/2026.
         Sau đó cần biết giới hạn OT theo luật để so sánh.
Action: query_overtime_violations
Action Input: {"month": 4, "year": 2026}
Observation: [Kết quả từ DB: Nguyễn Văn A - 62h OT, Trần Thị B - 55h OT]

Thought: Tôi cần tra cứu giới hạn OT theo pháp luật để xác nhận đây là vi phạm.
Action: search_labor_law
Action Input: "giới hạn giờ làm thêm tháng"
Observation: Điều 107 BLLĐ 2019: Không quá 50h/tháng...

Thought: Tôi đã có đủ thông tin. Có 2 nhân viên vi phạm.
Final Answer: Tháng 4/2026 có 2 nhân viên vi phạm Điều 107...
```

**Vì sao điều này quan trọng?**
Agent tự quyết định cần làm gì, theo thứ tự gì — không cần programmer hardcode logic.

---

## 3. MCP (Model Context Protocol)

### Tại sao cần MCP?

Không có chuẩn, mỗi tool mỗi cách gọi → rối loạn.
MCP là giao thức chuẩn hóa, giống như HTTP chuẩn hóa web.

### Cấu trúc MCP

```
MCP Client (Agent)          MCP Server (code của bạn)
      │                              │
      │── list_tools() ─────────────>│  "Tôi có những tool gì?"
      │<── [tool definitions] ───────│
      │                              │
      │── call_tool("query_ot") ───>│  "Gọi tool này"
      │<── [result text] ───────────│
```

### Bạn sẽ implement:

```python
@server.list_tools()
async def list_tools():
    return [Tool(name="query_overtime_violations", ...)]

@server.call_tool()
async def call_tool(name, arguments):
    if name == "query_overtime_violations":
        # Chạy SQL query thực tế
        result = run_sql(...)
        return [TextContent(text=result)]
```

---

## 4. RAG (Retrieval-Augmented Generation)

### Vấn đề

LLM không biết chi tiết Bộ luật Lao động VN 2019 (có thể biết tổng quát nhưng sai chi tiết).
Giải pháp: **Đưa nội dung luật vào prompt** khi cần.

### Pipeline

```
[Pha Indexing - chạy 1 lần]
PDF Luật → Chunks → Embedding → Vector DB (ChromaDB)

[Pha Retrieval - mỗi lần query]
User query → Embed query → Tìm top-K chunks gần nhất → Nhét vào prompt

[Pha Generation]
Prompt = [System] + [Chunks luật] + [User query] → LLM → Câu trả lời có trích dẫn
```

### Embedding là gì?

Embedding chuyển văn bản thành vector số học:
```
"giới hạn làm thêm giờ" → [0.23, -0.45, 0.88, 0.12, ...]  (768 chiều)
"overtime maximum hours" → [0.21, -0.43, 0.86, 0.11, ...]  (gần giống!)
"màu sắc yêu thích"     → [0.89, 0.34, -0.22, 0.67, ...]  (xa)
```

Hai câu cùng nghĩa → vector gần nhau → tìm được dù dùng từ khác nhau.

---

## 5. AG-UI Protocol

AG-UI là giao thức streaming events từ Agent về Browser.
Agent gửi events theo chuẩn Server-Sent Events (SSE):

```
event: TOOL_CALL_START
data: {"tool": "query_overtime_violations", "input": "..."}

event: TEXT_MESSAGE_CONTENT
data: {"delta": "Tháng 4/2026 "}

event: TEXT_MESSAGE_CONTENT
data: {"delta": "có 2 nhân viên "}

event: RUN_FINISHED
data: {"status": "success"}
```

Browser subscribe SSE stream → nhận từng event → cập nhật UI real-time.
Người dùng thấy text xuất hiện từng chữ, thấy Agent đang dùng tool nào.

---

## 6. A2A (Agent-to-Agent)

### Tại sao cần A2A?

Thay vì 1 agent to làm hết → chia nhỏ theo chuyên môn:
- Dễ maintain: mỗi agent một file, một responsibility
- Dễ scale: agent nào bận thì tăng instance riêng
- Dễ test: test từng agent độc lập

### Cách hoạt động

```
Orchestrator                OvertimeAgent
     │                           │
     │── POST /tasks/send ──────>│
     │   {"message": "Phân tích OT Q1"}
     │                           │
     │<── {"result": "..."} ─────│
     │                           │
```

Mỗi sub-agent là một FastAPI server độc lập.
Orchestrator gọi chúng qua HTTP như gọi API bình thường.

---

## 7. Kiến trúc toàn bộ — Data Flow

```
[1] User gõ câu hỏi vào Web UI
[2] Frontend gọi POST /chat/stream (Orchestrator)
[3] Orchestrator → AgentExecutor (LangChain)
[4] LLM (GPT:20b) đọc System Prompt + Tool descriptions + User query
[5] LLM quyết định: gọi tool "query_overtime_violations"
[6] AgentExecutor gọi MCP Tool → HTTP request đến MCP Server (port 8004)
[7] MCP Server chạy SQL query trên MS SQL Server (PMS dump)
[8] Kết quả SQL trả về → AgentExecutor → LLM đọc Observation
[9] LLM quyết định: gọi thêm tool "search_labor_law"
[10] RAG Retriever tìm chunk luật liên quan từ ChromaDB
[11] LLM đọc chunk luật → sinh Final Answer
[12] Orchestrator stream answer về Frontend qua SSE (AG-UI)
[13] Frontend render text streaming, hiển thị tool events
```

---

## 8. Câu hỏi thường gặp khi mới học

**Q: LangChain là gì? Có bắt buộc không?**
A: LangChain là framework orchestrate — nó lo phần ReAct loop, tool calling, memory.
   Không bắt buộc về mặt lý thuyết, nhưng viết tay sẽ mất rất nhiều thời gian.

**Q: Tại sao dùng ChromaDB mà không phải Pinecone/Weaviate?**
A: ChromaDB chạy local, không cần đăng ký account, miễn phí, đủ dùng cho prototype.
   Production có thể migrate sang Qdrant hoặc Pinecone nếu cần scale.

**Q: GPT:20b của công ty khác gì với GPT-4 của OpenAI?**
A: Về mặt code, giống hệt — cùng gọi qua OpenAI-compatible API.
   Chỉ khác base_url và model name. Dữ liệu không ra ngoài internet.

**Q: Khi nào dùng A2A, khi nào dùng Tool trực tiếp?**
A: Tool trực tiếp: tác vụ đơn giản, nhanh, cần dùng thường xuyên (query DB).
   A2A Sub-agent: tác vụ phức tạp, cần LLM suy luận sâu, hoặc có thể chạy song song.
