import io
import os
import uuid
from typing import List, Dict

from dotenv import load_dotenv
load_dotenv(override=True)

import PyPDF2
from google.cloud import storage
from qdrant_client import QdrantClient
from qdrant_client.models import PointStruct, VectorParams, Distance
from google import genai


class DocumentService:
    def __init__(self):
        # --- Vector DB setup ---
        self.qdrant_client = QdrantClient(
            url=os.environ.get("QDRANT_URL"),
            api_key=os.environ.get("QDRANT_API_KEY"),
        )
        self.collection_name = os.environ.get("QDRANT_COLLECTION", "documents")
        self.embedding_dim = int(os.environ.get("EMBEDDING_DIM", "768"))

        # --- Cloud Storage setup ---
        self.storage_client = storage.Client()

        # --- Gemini setup ---
        api_key = os.environ.get("GOOGLE_API_KEY")
        if not api_key:
            raise ValueError("GOOGLE_API_KEY missing")
        self.genai_client = genai.Client(api_key=api_key)

        self.embedding_model = os.environ.get("EMBEDDING_MODEL", "gemini-embedding-001")

    # Internal helpers
    @staticmethod
    def extract_text_from_pdf(file_bytes: bytes) -> str:
        reader = PyPDF2.PdfReader(io.BytesIO(file_bytes))
        return "".join(page.extract_text() or "" for page in reader.pages)

    def extract_text(self, file_bytes: bytes, filename: str) -> str:
        if filename.lower().endswith(".pdf"):
            return self.extract_text_from_pdf(file_bytes)
        return file_bytes.decode("utf-8", errors="ignore")

    @staticmethod
    def chunk_text(text: str, chunk_size: int = 512, overlap: int = 50) -> List[str]:
        words, chunks = text.split(), []
        for i in range(0, len(words), chunk_size - overlap):
            chunks.append(" ".join(words[i : i + chunk_size]))
        return chunks

    # Embedding generation
    def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        embeddings = []
        for text in texts:
            result = self.genai_client.models.embed_content(
                model=self.embedding_model,
                contents=text
            )
            embeddings.append(result.embeddings[0].values)
        return embeddings

    # Main vectorization process
    def process_document(
        self, file_bytes: bytes, filename: str, bucket_name: str
    ) -> Dict:
        text = self.extract_text(file_bytes, filename)
        if not text.strip():
            raise ValueError("No text extracted from file")

        chunks = self.chunk_text(text)
        vectors = self.generate_embeddings(chunks)

        points = [
            PointStruct(
                id=str(uuid.uuid4()),
                vector=vector,
                payload={
                    "source": filename,
                    "chunk_index": i,
                    "total_chunks": len(chunks),
                    "bucket": bucket_name,
                },
            )
            for i, vector in enumerate(vectors)
        ]

        self._ensure_collection()
        self.qdrant_client.upsert(
            collection_name=self.collection_name, points=points
        )

        return {
            "file": filename,
            "chunks": len(chunks),
            "uploaded": len(points),
            "collection": self.collection_name,
        }

    def _ensure_collection(self):
        try:
            self.qdrant_client.get_collection(self.collection_name)
        except Exception:
            self.qdrant_client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=self.embedding_dim, distance=Distance.COSINE
                ),
            )

    def download_from_gcs(self, bucket: str, name: str) -> bytes:
        blob = self.storage_client.bucket(bucket).blob(name)
        return blob.download_as_bytes()
