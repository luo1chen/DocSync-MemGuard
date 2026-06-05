"""
Advanced Vector Embedder - Generate text embeddings using Ollama with caching and rate limiting
"""

import httpx
import asyncio
import hashlib
from typing import List, Optional, Dict, Any, Tuple
from pathlib import Path
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import lru_cache
import logging

logger = logging.getLogger(__name__)


@dataclass
class ChunkResult:
    """Text chunk result with metadata"""
    text: str
    chunk_id: str
    embedding: Optional[List[float]] = None
    metadata: Optional[Dict[str, Any]] = None


@dataclass
class EmbeddingCache:
    """In-memory cache for embeddings"""
    cache: Dict[str, Tuple[List[float], datetime]] = field(default_factory=dict)
    max_size: int = 10000
    ttl: timedelta = field(default_factory=lambda: timedelta(hours=24))

    def get(self, key: str) -> Optional[List[float]]:
        """Get embedding from cache"""
        if key in self.cache:
            embedding, timestamp = self.cache[key]
            if datetime.now() - timestamp < self.ttl:
                return embedding
            else:
                del self.cache[key]
        return None

    def set(self, key: str, embedding: List[float]) -> None:
        """Set embedding in cache"""
        if len(self.cache) >= self.max_size:
            oldest_key = min(self.cache.keys(), key=lambda k: self.cache[k][1])
            del self.cache[oldest_key]
        self.cache[key] = (embedding, datetime.now())

    def clear(self) -> None:
        """Clear all cache"""
        self.cache.clear()


class ChunkProcessor:
    """Advanced text chunk processor with semantic splitting"""

    def __init__(
        self,
        chunk_size: int = 512,
        chunk_overlap: int = 50,
        min_chunk_size: int = 50
    ):
        """
        Initialize chunk processor with advanced options

        Args:
            chunk_size: Maximum chunk size in characters
            chunk_overlap: Overlap size between chunks
            min_chunk_size: Minimum chunk size to keep
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.min_chunk_size = min_chunk_size

    def split_text(self, text: str) -> List[str]:
        """
        Split text into semantically coherent chunks

        Args:
            text: Original text

        Returns:
            List of chunks
        """
        if not text or len(text.strip()) == 0:
            return []

        chunks = []
        start = 0
        text_length = len(text)

        while start < text_length:
            end = min(start + self.chunk_size, text_length)

            # Try to break at semantic boundary
            if end < text_length:
                for delimiter in [". ", "! ", "? ", "\n\n", "\n", "。", "！", "？"]:
                    idx = text.rfind(delimiter, start, end)
                    if idx != -1:
                        end = idx + len(delimiter)
                        break

            chunk = text[start:end].strip()

            # Only keep chunks that meet minimum size
            if len(chunk) >= self.min_chunk_size:
                chunks.append(chunk)

            # Move to next chunk (considering overlap)
            start = end - self.chunk_overlap
            if start <= 0 or start >= text_length:
                break

        return chunks

    def process_document(self, content: str, doc_id: str) -> List[ChunkResult]:
        """
        Process document and generate chunk results with metadata

        Args:
            content: Document content
            doc_id: Document ID

        Returns:
            List of chunk results
        """
        chunks = self.split_text(content)
        results = []

        for i, chunk in enumerate(chunks):
            result = ChunkResult(
                text=chunk,
                chunk_id=f"{doc_id}_{i}",
                metadata={
                    "doc_id": doc_id,
                    "chunk_index": i,
                    "total_chunks": len(chunks),
                    "chunk_length": len(chunk),
                },
            )
            results.append(result)

        return results


class RateLimiter:
    """Token bucket rate limiter"""

    def __init__(self, rate: int = 10, period: float = 1.0):
        """
        Initialize rate limiter

        Args:
            rate: Maximum requests per period
            period: Time period in seconds
        """
        self.rate = rate
        self.period = period
        self.tokens = rate
        self.last_update = datetime.now()
        self.lock = asyncio.Lock()

    async def acquire(self) -> None:
        """Acquire permission to make a request"""
        async with self.lock:
            now = datetime.now()
            elapsed = (now - self.last_update).total_seconds()

            # Refill tokens
            self.tokens = min(
                self.rate,
                self.tokens + elapsed * (self.rate / self.period)
            )
            self.last_update = now

            if self.tokens < 1:
                wait_time = (1 - self.tokens) * (self.period / self.rate)
                await asyncio.sleep(wait_time)
                self.tokens = 0
            else:
                self.tokens -= 1


class Embedder:
    """Advanced Ollama embedder with caching and rate limiting"""

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model: str = "nomic-embed-text",
        cache_size: int = 10000,
        rate_limit: int = 10,
        max_retries: int = 3,
        retry_delay: float = 1.0
    ):
        """
        Initialize advanced embedder

        Args:
            base_url: Ollama service URL
            model: Embedding model to use
            cache_size: Maximum cache size for embeddings
            rate_limit: Maximum requests per second
            max_retries: Maximum retry attempts
            retry_delay: Delay between retries in seconds
        """
        self.base_url = base_url
        self.model = model
        self.max_retries = max_retries
        self.retry_delay = retry_delay

        # Initialize components
        self.client = httpx.AsyncClient(timeout=60.0)
        self.chunk_processor = ChunkProcessor()
        self.cache = EmbeddingCache(max_size=cache_size)
        self.rate_limiter = RateLimiter(rate=rate_limit)

    def _get_cache_key(self, text: str) -> str:
        """Generate cache key from text"""
        return hashlib.sha256(text.encode()).hexdigest()

    async def generate_embedding(
        self,
        text: str,
        use_cache: bool = True
    ) -> Optional[List[float]]:
        """
        Generate text embedding vector with caching and retries

        Args:
            text: Input text
            use_cache: Whether to use cache

        Returns:
            Embedding vector or None if failed
        """
        # Check cache first
        if use_cache:
            cache_key = self._get_cache_key(text)
            cached = self.cache.get(cache_key)
            if cached is not None:
                logger.debug(f"Cache hit for text: {text[:50]}...")
                return cached

        # Apply rate limiting
        await self.rate_limiter.acquire()

        # Retry logic
        for attempt in range(self.max_retries):
            try:
                response = await self.client.post(
                    f"{self.base_url}/api/embeddings",
                    json={
                        "model": self.model,
                        "prompt": text,
                    },
                )

                if response.status_code == 200:
                    result = response.json()
                    embedding = result.get("embedding")

                    # Cache successful result
                    if use_cache and embedding:
                        self.cache.set(cache_key, embedding)

                    return embedding

                logger.warning(
                    f"Embedding request failed with status {response.status_code}, "
                    f"attempt {attempt + 1}/{self.max_retries}"
                )

            except httpx.TimeoutException:
                logger.warning(
                    f"Embedding request timed out, "
                    f"attempt {attempt + 1}/{self.max_retries}"
                )
            except httpx.ConnectError as e:
                logger.warning(
                    f"Connection error: {e}, "
                    f"attempt {attempt + 1}/{self.max_retries}"
                )
            except Exception as e:
                logger.error(f"Unexpected error generating embedding: {e}")

            # Wait before retry with exponential backoff
            if attempt < self.max_retries - 1:
                await asyncio.sleep(self.retry_delay * (2 ** attempt))

        logger.error(f"Failed to generate embedding after {self.max_retries} attempts")
        return None

    async def generate_embeddings_batch(
        self,
        texts: List[str],
        use_cache: bool = True,
        show_progress: bool = False
    ) -> List[Optional[List[float]]]:
        """
        Batch generate embedding vectors with concurrency control

        Args:
            texts: List of texts
            use_cache: Whether to use cache
            show_progress: Whether to show progress

        Returns:
            List of embedding vectors
        """
        if not texts:
            return []

        # Process in batches to avoid overwhelming the service
        batch_size = 10
        results = []

        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            tasks = [
                self.generate_embedding(text, use_cache)
                for text in batch
            ]
            batch_results = await asyncio.gather(*tasks)
            results.extend(batch_results)

            if show_progress:
                logger.info(
                    f"Processed {min(i + batch_size, len(texts))}/{len(texts)} embeddings"
                )

        return results

    def check_ollama_status(self) -> Dict[str, Any]:
        """
        Check Ollama service status

        Returns:
            Status information
        """
        try:
            response = httpx.get(f"{self.base_url}/api/tags", timeout=10)

            if response.status_code == 200:
                models = response.json().get("models", [])
                model_names = [m["name"] for m in models]

                # Check if our model is available
                model_available = self.model in model_names

                return {
                    "status": "running",
                    "available_models": model_names,
                    "model_available": model_available,
                    "current_model": self.model,
                }
            else:
                return {
                    "status": "error",
                    "message": f"HTTP {response.status_code}",
                    "available_models": [],
                    "model_available": False,
                }

        except httpx.ConnectError:
            return {
                "status": "not_running",
                "message": "Ollama service not available",
                "available_models": [],
                "model_available": False,
            }
        except Exception as e:
            return {
                "status": "error",
                "message": str(e),
                "available_models": [],
                "model_available": False,
            }

    async def embed_document(
        self,
        content: str,
        doc_id: str,
        use_cache: bool = True
    ) -> List[ChunkResult]:
        """
        Process document and generate embeddings with caching

        Args:
            content: Document content
            doc_id: Document ID
            use_cache: Whether to use cache

        Returns:
            Chunk results with embeddings
        """
        chunks = self.chunk_processor.process_document(content, doc_id)
        texts = [chunk.text for chunk in chunks]
        embeddings = await self.generate_embeddings_batch(texts, use_cache)

        for chunk, embedding in zip(chunks, embeddings):
            chunk.embedding = embedding

        return chunks

    def clear_cache(self) -> int:
        """
        Clear embedding cache

        Returns:
            Number of cached items cleared
        """
        size = len(self.cache.cache)
        self.cache.clear()
        return size

    async def close(self) -> None:
        """Close HTTP client"""
        await self.client.aclose()

    def __del__(self):
        """Cleanup on deletion"""
        try:
            asyncio.create_task(self.close())
        except RuntimeError:
            pass

    @classmethod
    def from_config(cls, config: Dict[str, Any]) -> "Embedder":
        """
        Create embedder from configuration

        Args:
            config: Configuration dictionary

        Returns:
            Embedder instance
        """
        ollama_config = config.get("ollama", {})
        storage_config = config.get("storage", {})

        return cls(
            base_url=ollama_config.get("base_url", "http://localhost:11434"),
            model=ollama_config.get("embedding", "nomic-embed-text"),
            cache_size=storage_config.get("cache_size", 10000),
            rate_limit=storage_config.get("rate_limit", 10),
            max_retries=storage_config.get("max_retries", 3),
            retry_delay=storage_config.get("retry_delay", 1.0),
        )
