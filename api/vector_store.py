# api/vector_store.py
import os
from typing import List, Optional
from dotenv import load_dotenv

load_dotenv()

# Global instances
_embeddings = None
_pinecone_client = None


def get_embeddings():
    """Get or create the embeddings model"""
    global _embeddings
    if _embeddings is None:
        try:
            from langchain.embeddings import HuggingFaceEmbeddings
            _embeddings = HuggingFaceEmbeddings(
                model_name="sentence-transformers/all-MiniLM-L6-v2",
                model_kwargs={'device': 'cpu'},
                encode_kwargs={'normalize_embeddings': True}
            )
        except Exception as e:
            print(f"Error loading embeddings: {e}")
            _embeddings = None
    return _embeddings


def get_pinecone_client():
    """Get or create Pinecone client"""
    global _pinecone_client
    if _pinecone_client is None:
        try:
            from pinecone import Pinecone
            api_key = os.getenv("PINECONE_API_KEY")
            if not api_key:
                raise ValueError("PINECONE_API_KEY not found")
            _pinecone_client = Pinecone(api_key=api_key)
        except Exception as e:
            print(f"Error creating Pinecone client: {e}")
            _pinecone_client = None
    return _pinecone_client


class VectorStoreManager:
    def __init__(self):
        self.embeddings = get_embeddings()
        self.pc = get_pinecone_client()
        self.index_name = os.getenv("PINECONE_INDEX_NAME", "indian-constitution-ipc")

    def check_index_exists(self) -> bool:
        """Check if vector store exists in Pinecone"""
        try:
            if self.pc is None:
                return False
            return self.index_name in self.pc.list_indexes().names()
        except Exception as e:
            print(f"Error checking index existence: {e}")
            return False

    def get_vector_store(self):
        """Get existing vector store from Pinecone"""
        try:
            if not self.check_index_exists():
                raise Exception("No vector store found. Please create vector store first.")

            from langchain_pinecone import PineconeVectorStore

            vector_store = PineconeVectorStore.from_existing_index(
                index_name=self.index_name,
                embedding=self.embeddings
            )
            return vector_store

        except Exception as e:
            raise Exception(f"Failed to get vector store: {str(e)}")

    def search_documents(self, query: str, k: int = 5) -> List:
        """Direct document search"""
        try:
            vector_store = self.get_vector_store()
            results = vector_store.similarity_search(query, k=k)
            return results
        except Exception as e:
            print(f"Search error: {e}")
            return []