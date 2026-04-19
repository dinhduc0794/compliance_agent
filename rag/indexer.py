"""
rag/indexer.py
==============
Xây dựng Vector Index từ PDF Bộ luật Lao động VN.

Chạy script này 1 lần để build index:
  python rag/indexer.py

Sau đó index sẽ được lưu vào thư mục CHROMA_PERSIST_DIR
và tái sử dụng mỗi khi Agent cần tra cứu luật.

=== PIPELINE RAG INDEXING ===

1. Load PDF (pypdf)
       ↓
2. Split thành chunks (~500 tokens, overlap 100 tokens)
       ↓
3. Embed mỗi chunk thành vector số (Embedding model)
       ↓
4. Lưu vector vào ChromaDB (persistent trên disk)
"""

import os
import glob
from pathlib import Path
from dotenv import load_dotenv
from loguru import logger

from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import HuggingFaceEmbeddings

load_dotenv()

DATA_DIR = Path(__file__).parent / "data"
CHROMA_PERSIST_DIR = os.getenv("CHROMA_PERSIST_DIR", "./rag/chroma_db")
COLLECTION_NAME = os.getenv("CHROMA_COLLECTION_NAME", "labor_law_vn")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "BAAI/bge-m3")


def load_pdf_documents(data_dir: Path) -> list:
    """
    Load tất cả file PDF trong thư mục data/.
    Mỗi trang PDF = 1 Document object với metadata:
      - source: tên file
      - page: số trang
    """
    pdf_files = list(data_dir.glob("*.pdf"))
    if not pdf_files:
        raise FileNotFoundError(
            f"Không tìm thấy file PDF trong {data_dir}. "
            f"Hãy đặt file PDF Bộ luật Lao động vào thư mục rag/data/"
        )

    all_docs = []
    for pdf_path in pdf_files:
        logger.info(f"Loading: {pdf_path.name}")
        loader = PyPDFLoader(str(pdf_path))
        docs = loader.load()
        # Thêm metadata để biết điều luật nào thuộc file nào
        for doc in docs:
            doc.metadata["source"] = pdf_path.stem
        all_docs.extend(docs)
        logger.info(f"  → {len(docs)} trang")

    logger.info(f"Tổng cộng: {len(all_docs)} trang từ {len(pdf_files)} file PDF")
    return all_docs


def split_documents(docs: list) -> list:
    """
    Chia documents thành các chunks nhỏ hơn để embedding hiệu quả.

    Tại sao phải chia nhỏ?
    - Embedding model có giới hạn input length (thường 512-8192 tokens)
    - Chunk nhỏ → embedding chính xác hơn → tìm kiếm tốt hơn
    - Overlap giữa chunks → không mất context ở ranh giới

    RecursiveCharacterTextSplitter chia theo thứ tự ưu tiên:
      "\n\n" (đoạn văn) → "\n" (dòng) → ". " (câu) → " " (từ)
    """
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=800,          # Số ký tự mỗi chunk
        chunk_overlap=150,       # Overlap giữa 2 chunk liên tiếp
        length_function=len,
        separators=["\n\n", "\n", ".", " ", ""],
    )

    chunks = splitter.split_documents(docs)
    logger.info(f"Chia thành {len(chunks)} chunks (chunk_size=800, overlap=150)")
    return chunks


def build_embeddings():
    """
    Khởi tạo Embedding model.

    BAAI/bge-m3: model đa ngôn ngữ chất lượng cao, hỗ trợ tiếng Việt tốt.
    Chạy local, không cần API key, miễn phí.

    Lần đầu chạy sẽ tự download model (~570MB) về local cache.
    """
    logger.info(f"Loading embedding model: {EMBEDDING_MODEL}")
    embeddings = HuggingFaceEmbeddings(
        model_name=EMBEDDING_MODEL,
        model_kwargs={"device": "cpu"},  # Đổi thành "cuda" nếu có GPU
        encode_kwargs={"normalize_embeddings": True},  # Tốt hơn cho cosine similarity
    )
    return embeddings


def build_index():
    """Main function: Build và lưu Vector Index."""
    logger.info("=== Bắt đầu build RAG Index ===")

    # Bước 1: Load PDF
    docs = load_pdf_documents(DATA_DIR)

    # Bước 2: Chia chunks
    chunks = split_documents(docs)

    # Bước 3: Build embeddings model
    embeddings = build_embeddings()

    # Bước 4: Tạo Vector Store và lưu vào disk
    logger.info(f"Đang embed {len(chunks)} chunks và lưu vào ChromaDB...")
    logger.info(f"Thư mục lưu: {CHROMA_PERSIST_DIR}")

    vectorstore = Chroma.from_documents(
        documents=chunks,
        embedding=embeddings,
        persist_directory=CHROMA_PERSIST_DIR,
        collection_name=COLLECTION_NAME,
    )

    # ChromaDB tự động persist khi dùng persist_directory
    count = vectorstore._collection.count()
    logger.info(f"✅ Index hoàn thành! Đã lưu {count} vectors vào ChromaDB.")
    logger.info(f"Thư mục: {CHROMA_PERSIST_DIR}")


if __name__ == "__main__":
    build_index()
