"""
orchestrator/agent.py
=====================
Agent chính của hệ thống — LangChain AgentExecutor với ReAct pattern.

Luồng hoạt động:
  User message
    → Agent nhận, suy nghĩ (Thought)
    → Quyết định gọi Tool nào (Action)
    → Nhận kết quả (Observation)
    → Lặp lại cho đến khi có câu trả lời cuối (Final Answer)
"""

import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain.agents import AgentExecutor, create_react_agent
from langchain.memory import ConversationBufferWindowMemory
from langchain_core.messages import SystemMessage

from orchestrator.tools import get_all_tools
from orchestrator.prompts import SYSTEM_PROMPT, REACT_PROMPT_TEMPLATE

load_dotenv()


def build_llm() -> ChatOpenAI:
    """
    Khởi tạo LLM client.
    GPT:20b của công ty expose endpoint tương thích OpenAI API,
    nên ta dùng ChatOpenAI và chỉ override base_url.
    """
    return ChatOpenAI(
        model=os.getenv("LLM_MODEL_NAME", "gpt-20b"),
        openai_api_base=os.getenv("OPENAI_API_BASE"),
        openai_api_key=os.getenv("OPENAI_API_KEY"),
        temperature=0,          # Temperature=0: output nhất quán, ít "sáng tạo"
        streaming=True,         # Bật streaming cho AG-UI
        max_tokens=4096,
    )


def build_memory() -> ConversationBufferWindowMemory:
    """
    Bộ nhớ hội thoại — lưu K turn gần nhất.
    Agent cần nhớ context để trả lời câu hỏi tiếp theo liên quan.

    Ví dụ:
      Turn 1: "Nhân viên nào OT nhiều nhất tháng 3?"
      Turn 2: "Họ có vi phạm luật không?"  ← Agent cần nhớ "họ" là ai
    """
    max_history = int(os.getenv("MAX_CONVERSATION_HISTORY", 20))
    return ConversationBufferWindowMemory(
        k=max_history,
        memory_key="chat_history",
        return_messages=True,
        output_key="output",
    )


def build_agent_executor() -> AgentExecutor:
    """
    Tạo AgentExecutor — "bộ não" điều phối toàn bộ hệ thống.

    AgentExecutor nhận:
      - agent: LLM + prompt → quyết định hành động tiếp theo
      - tools: danh sách công cụ Agent có thể dùng
      - memory: lịch sử hội thoại

    Vòng lặp ReAct:
      1. Agent nhận input + history + tool descriptions
      2. LLM sinh ra: Thought + Action + Action Input
      3. AgentExecutor gọi Tool tương ứng
      4. Tool trả về Observation
      5. Lặp lại từ bước 2 cho đến khi LLM sinh "Final Answer"
    """
    llm = build_llm()
    tools = get_all_tools()
    memory = build_memory()

    # ReAct prompt: hướng dẫn LLM cách suy luận từng bước
    agent = create_react_agent(
        llm=llm,
        tools=tools,
        prompt=REACT_PROMPT_TEMPLATE,
    )

    executor = AgentExecutor(
        agent=agent,
        tools=tools,
        memory=memory,
        verbose=True,           # In ra từng bước Thought/Action/Observation
        max_iterations=10,      # Giới hạn vòng lặp để tránh infinite loop
        handle_parsing_errors=True,  # Tiếp tục dù LLM output sai format
        return_intermediate_steps=True,  # Trả về toàn bộ bước trung gian
    )

    return executor
