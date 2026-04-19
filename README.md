# nlap-nfi-agent — PMS Labor Law Compliance Agent

> **Dự án cá nhân**
> Agent Chatbot tra cứu vi phạm Luật Lao động VN dựa trên dữ liệu chấm công PMS.

---

## 🏗️ Kiến trúc tổng thể

```
User (Web Browser)
       │  AG-UI streaming
       ▼
Orchestrator Agent  ◄──── LangChain + GPT:20b
  ├── MCP Tool          → MCP Server → MS SQL (PMS DB)
  ├── RAG Tool          → Vector DB  → Bộ luật Lao động 2019
  └── A2A Tools         → Sub-agents (OT / Leave / Compliance)
```

## 📁 Cấu trúc thư mục

```
nlap-nfi-agent/
├── orchestrator/           # Agent chính điều phối toàn bộ
│   ├── main.py             # Entry point (FastAPI + AG-UI)
│   ├── agent.py            # LangChain AgentExecutor
│   ├── tools.py            # Khai báo các Tool cho Agent
│   └── prompts.py          # System prompt + templates
│
├── mcp_server/             # MCP Server kết nối MS SQL PMS
│   ├── main.py             # MCP Server entry point
│   ├── db.py               # SQLAlchemy connection pool
│   └── queries/            # SQL queries theo nghiệp vụ
│       ├── overtime.py     # Query phát hiện vi phạm OT
│       ├── attendance.py   # Query chấm công
│       └── employee.py     # Query thông tin nhân viên
│
├── rag/                    # RAG pipeline - Luật Lao động VN
│   ├── indexer.py          # Build vector index từ PDF
│   ├── retriever.py        # Semantic search
│   └── data/               # Đặt file PDF luật tại đây
│
├── agents/                 # A2A Sub-agents (mỗi cái = 1 server)
│   ├── overtime_agent/     # Chuyên phân tích OT
│   ├── leave_agent/        # Chuyên ngày nghỉ phép
│   └── compliance_agent/   # Tổng hợp báo cáo vi phạm
│
├── frontend/               # Web UI (AG-UI)
├── docs/                   # Tài liệu: schema DB, luật tham chiếu
├── .env.example
├── docker-compose.yml
└── requirements.txt
```

## 🚀 Quickstart

### 1. Cài đặt môi trường

```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Cấu hình biến môi trường

```bash
cp .env.example .env
# Chỉnh sửa .env với thông tin DB và API key thực tế
```

### 3. Build Knowledge Base (RAG)

```bash
# Đặt file PDF luật lao động vào rag/data/
python rag/indexer.py
```

### 4. Khởi động các service

```bash
# Terminal 1: MCP Server
python mcp_server/main.py

# Terminal 2: OT Agent (A2A)
python agents/overtime_agent/main.py

# Terminal 3: Leave Agent (A2A)
python agents/leave_agent/main.py

# Terminal 4: Compliance Agent (A2A)
python agents/compliance_agent/main.py

# Terminal 5: Orchestrator (main app)
python orchestrator/main.py
```

### 5. Hoặc dùng Docker Compose (khuyến nghị)

```bash
docker-compose up --build
```

## 📖 Tài liệu tham khảo

- [LangChain Docs](https://python.langchain.com/)
- [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)
- [AG-UI Protocol](https://docs.ag-ui.com)
- [LangChain A2A](https://docs.langchain.com/langsmith/server-a2a)
- Bộ luật Lao động 2019 — Điều 105–115 (Thời giờ làm việc)

## ⚖️ Các điều luật tham chiếu chính

| Điều luật | Nội dung | Giới hạn |
|-----------|----------|----------|
| Điều 105  | Thời giờ làm việc bình thường | ≤ 8h/ngày, ≤ 48h/tuần |
| Điều 107  | Làm thêm giờ | ≤ 50h/tháng, ≤ 200h/năm (≤ 300h ngành đặc thù) |
| Điều 108  | Làm thêm trong 1 ngày | ≤ 50% giờ làm việc bình thường/ngày |
| Điều 109  | Thời giờ nghỉ ngơi | ≥ 30 phút/ca, ≥ 12h giữa 2 ca |
| Điều 113  | Nghỉ hằng năm | ≥ 12 ngày/năm (≥ 5 năm: +1 ngày/5 năm) |
