import math
import re
import hashlib
from typing import List, Dict, Any, Tuple, Optional

try:
    from core.schema import RAGDocument
    from rag.knowledge_base import STATIC_REGULATORY_DOCS
except ImportError:
    from schema import RAGDocument
    from knowledge_base import STATIC_REGULATORY_DOCS


def generate_dense_embedding(text: str, dim: int = 384) -> List[float]:
    """Generate a normalized 384-dimensional dense vector embedding from text."""
    vec = [0.0] * dim
    words = [w for w in re.findall(r'\w+', text.lower()) if len(w) > 2]
    if not words:
        return vec
    for word in words:
        h = int(hashlib.md5(word.encode('utf-8')).hexdigest(), 16)
        idx = h % dim
        val = ((h >> 8) % 100) / 100.0 + 0.1
        vec[idx] += val
    norm = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [round(x / norm, 6) for x in vec]


class LightweightVectorStore:
    """TF-IDF & dense vector store indexing static regulations and uploaded user documents (PDFs/Images)."""

    def __init__(self):
        self.documents: List[RAGDocument] = list(STATIC_REGULATORY_DOCS)
        self.user_documents: List[RAGDocument] = []
        self.vocabulary: Dict[str, int] = {}
        self.doc_vectors: List[Dict[int, float]] = []

    def add_user_document(self, doc: RAGDocument):
        """Add an uploaded user document (PDF / Image) to the RAG knowledge store."""
        self.user_documents = [d for d in self.user_documents if d.doc_id != doc.doc_id]
        self.user_documents.append(doc)
        self.documents = list(STATIC_REGULATORY_DOCS) + self.user_documents
        self.build_index()

    def load_user_chunks_from_db(self, user_id: str, db_adapter: Any) -> int:
        """Load user knowledge chunks from MongoDB into vector store."""
        try:
            chunks = db_adapter.get_knowledge_chunks(user_id)
            for chunk in chunks:
                self.add_user_document(chunk)
            return len(chunks)
        except Exception:
            return 0

    def _tokenize(self, text: str) -> List[str]:
        return [w.lower() for w in re.findall(r'\w+', text) if len(w) > 2]

    def build_index(self):
        vocab_set = set()
        tokenized_docs = []

        for doc in self.documents:
            tokens = self._tokenize(doc.title + " " + doc.content)
            tokenized_docs.append(tokens)
            vocab_set.update(tokens)

        self.vocabulary = {word: idx for idx, word in enumerate(sorted(vocab_set))}
        N = len(self.documents)

        # IDF
        idf = {}
        for word, idx in self.vocabulary.items():
            df = sum(1 for doc_tokens in tokenized_docs if word in doc_tokens)
            idf[idx] = math.log((N + 1) / (df + 1)) + 1.0

        # TF-IDF vectors
        self.doc_vectors = []
        for doc_tokens in tokenized_docs:
            vector = {}
            total = len(doc_tokens) or 1
            for word in doc_tokens:
                if word in self.vocabulary:
                    idx = self.vocabulary[word]
                    vector[idx] = vector.get(idx, 0.0) + (1.0 / total)
            
            # Apply IDF & Normalize
            norm = 0.0
            for idx, tf in vector.items():
                tfidf = tf * idf[idx]
                vector[idx] = tfidf
                norm += tfidf ** 2
            norm = math.sqrt(norm) or 1.0

            for idx in vector:
                vector[idx] /= norm
            self.doc_vectors.append(vector)

    def search(self, query: str, top_k: int = 2) -> List[Tuple[RAGDocument, float]]:
        if not self.doc_vectors:
            self.build_index()

        q_tokens = self._tokenize(query)
        q_vector = {}
        total = len(q_tokens) or 1

        for word in q_tokens:
            if word in self.vocabulary:
                idx = self.vocabulary[word]
                q_vector[idx] = q_vector.get(idx, 0.0) + (1.0 / total)

        # Normalize query vector
        norm = sum(val ** 2 for val in q_vector.values()) ** 0.5 or 1.0
        for idx in q_vector:
            q_vector[idx] /= norm

        scores = []
        for d_idx, doc_vec in enumerate(self.doc_vectors):
            dot_product = sum(val * doc_vec.get(idx, 0.0) for idx, val in q_vector.items())
            if dot_product > 0:
                scores.append((self.documents[d_idx], dot_product))

        scores.sort(key=lambda x: x[1], reverse=True)
        return scores[:top_k]

    def get_all_documents(self) -> List[RAGDocument]:
        return self.documents