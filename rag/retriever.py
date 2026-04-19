"""
rag/retriever.py
================
Tra cứu (Retrieval) từ Vector DB đã build sẵn.

Được dùng bởi orchestrator/tools.py khi Agent cần tra cứu luật.

=== RETRIEVAL STRATEGIES ===

1. Similarity Search (cơ bản):
   - Embed câu hỏi → tìm top-K chunk gần nhất (cosine similarity)
   - Nhanh, đơn giản, đủ tốt cho hầu hết trường hợp

2. MMR - Maximum Marginal Relevance (nâng cao):
   - Vừa liên quan vừa đa dạng (tránh trả về chunks quá giống nhau)
   - Tốt khi muốn coverage rộng hơn

3. Self-Query Retriever (nâng cao):
   - LLM tự phân tích câu hỏi → tạo metadata filter
   - Ví dụ: "điều 107" → filter metadata["article"] == "107"
"""

import os
from dotenv import load_dotenv
from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_core.documents import Document
from loguru import logger

load_dotenv()

CHROMA_PERSIST_DIR = os.getenv("CHROMA_PERSIST_DIR", "./rag/chroma_db")
COLLECTION_NAME = os.getenv("CHROMA_COLLECTION_NAME", "labor_law_vn")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "BAAI/bge-m3")


class LaborLawRetriever:
    """
    Wrapper quanh ChromaDB để tra cứu luật lao động.
    Được khởi tạo 1 lần và tái sử dụng (lazy singleton trong tools.py).
    """

    def __init__(self):
        logger.info("Khởi tạo LaborLawRetriever...")

        # Load embedding model (cùng model với lúc index)
        self.embeddings = HuggingFaceEmbeddings(
            model_name=EMBEDDING_MODEL,
            model_kwargs={"device": "cpu"},
            encode_kwargs={"normalize_embeddings": True},
        )

        # Kết nối ChromaDB đã có sẵn
        self.vectorstore = Chroma(
            persist_directory=CHROMA_PERSIST_DIR,
            collection_name=COLLECTION_NAME,
            embedding_function=self.embeddings,
        )

        count = self.vectorstore._collection.count()
        logger.info(f"✅ Loaded ChromaDB: {count} vectors")

        if count == 0:
            logger.warning(
                "Vector DB trống! Hãy chạy: python rag/indexer.py "
                "để build index từ PDF trước."
            )

    def search(self, query: str, k: int = 3) -> list[Document]:
        """
        Tìm kiếm semantic: trả về top-K đoạn luật liên quan nhất.

        Args:
            query: câu hỏi bằng tiếng Việt
            k: số đoạn luật trả về

        Returns:
            List Document với page_content và metadata
        """
        try:
            # similarity_search_with_score trả về (Document, score)
            # score là khoảng cách cosine (0 = giống nhất)
            results = self.vectorstore.similarity_search_with_score(query, k=k)

            # Filter kết quả quá xa (score > 1.0 nghĩa là không liên quan)
            relevant = [doc for doc, score in results if score < 1.0]

            logger.debug(f"Query: '{query}' → {len(relevant)} kết quả")
            return relevant

        except Exception as e:
            logger.error(f"Retrieval error: {e}")
            return []

    def search_with_mmr(self, query: str, k: int = 3, fetch_k: int = 10) -> list[Document]:
        """
        Tìm kiếm với MMR để đảm bảo kết quả đa dạng.
        Tốt hơn similarity_search khi muốn cover nhiều khía cạnh của câu hỏi.

        fetch_k: số lượng fetch ban đầu trước khi MMR chọn k kết quả tốt nhất
        """
        return self.vectorstore.max_marginal_relevance_search(
            query, k=k, fetch_k=fetch_k
        )
