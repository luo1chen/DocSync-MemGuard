"""
Memory Storage - AgentMemory + LanceDB hierarchical persistent vector memory
"""

import lancedb
import json
import asyncio
from pathlib import Path
from typing import List, Dict, Optional, Any
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from tqdm import tqdm


@dataclass
class MemoryEntry:
    """Memory entry"""
    id: str
    content: str
    embedding: List[float]
    source_type: str  # 'document' or 'code'
    source_path: str
    chunk_id: str
    created_at: datetime = field(default_factory=datetime.now)
    accessed_at: datetime = field(default_factory=datetime.now)
    access_count: int = 0
    is_hot: bool = False


class MemoryStore:
    """Hierarchical persistent vector memory storage"""

    def __init__(self, project_path: str, config_path: str = "config.yaml"):
        """
        Initialize memory storage
        
        Args:
            project_path: Project path
            config_path: Configuration file path
        """
        self.project_path = Path(project_path)
        self.config = self._load_config(config_path)
        
        # Initialize storage directories
        self.memory_dir = self.project_path / ".project_memory"
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize LanceDB
        self.db = lancedb.connect(str(self.memory_dir / "index"))
        
        # Initialize/get tables
        self._init_tables()
        
        # Import embedder (lazy import to avoid circular dependency)
        from docsync_memguard.core.embedder import Embedder
        self.embedder = Embedder.from_config(self.config)

    def _load_config(self, config_path: str) -> Dict[str, Any]:
        """Load configuration file"""
        import yaml
        config_path = Path(config_path)
        if config_path.exists():
            with open(config_path, "r", encoding="utf-8") as f:
                return yaml.safe_load(f)
        return self._get_default_config()

    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration"""
        return {
            "ollama": {
                "base_url": "http://localhost:11434",
                "model": "qwen3.5:14b",
                "embedding": "nomic-embed-text",
            },
            "storage": {
                "vector_db": "./.project_memory/index",
                "doc_store": "./.project_memory/docs",
                "code_graph_store": "./.project_memory/code_graph",
            },
            "memory": {
                "hot_threshold": 10,
                "cold_retention_days": 30,
            },
            "git": {
                "auto_snapshot": True,
                "snapshot_on_import": True,
            },
            "guard": {
                "auto_check_on_commit": True,
                "score_threshold": 80,
            },
        }

    def _init_tables(self):
        """Initialize LanceDB tables"""
        # Create documents table
        if "documents" not in self.db.table_names():
            self.db.create_table("documents", data=[{
                "id": "init",
                "content": "",
                "vector": [0.0] * 768,
                "source_type": "document",
                "source_path": "",
                "chunk_id": "",
                "created_at": datetime.now().isoformat(),
                "accessed_at": datetime.now().isoformat(),
                "access_count": 0,
            }])
        
        # Create code_graph table
        if "code_graph" not in self.db.table_names():
            self.db.create_table("code_graph", data=[{
                "id": "init",
                "content": "",
                "vector": [0.0] * 768,
                "source_type": "code",
                "source_path": "",
                "chunk_id": "",
                "created_at": datetime.now().isoformat(),
                "accessed_at": datetime.now().isoformat(),
                "access_count": 0,
            }])
        
        self.docs_table = self.db["documents"]
        self.code_table = self.db["code_graph"]

    def store_docs(self, docs: List[Any]) -> None:
        """
        Store documents to vector database
        
        Args:
            docs: List of documents (DocInfo objects)
        """
        asyncio.run(self._store_docs_async(docs))

    async def _store_docs_async(self, docs: List[Any]) -> None:
        """Async store documents"""
        records = []
        
        for doc in tqdm(docs, desc="Storing documents"):
            if doc.status != "success" or not doc.output_path:
                continue
            
            try:
                with open(doc.output_path, "r", encoding="utf-8") as f:
                    content = f.read()
                
                chunks = await self.embedder.embed_document(content, doc.name)
                
                for chunk in chunks:
                    if chunk.embedding:
                        records.append({
                            "id": chunk.chunk_id,
                            "content": chunk.text,
                            "vector": chunk.embedding,
                            "source_type": "document",
                            "source_path": str(Path(doc.source_path).relative_to(self.project_path)),
                            "chunk_id": chunk.chunk_id,
                            "created_at": datetime.now().isoformat(),
                            "accessed_at": datetime.now().isoformat(),
                            "access_count": 0,
                        })
            except Exception as e:
                print(f"Error storing document {doc.name}: {e}")
        
        if records:
            self.docs_table.add(records)

    def store_code_graph(self, graph: Dict[str, Any]) -> None:
        """
        Store code graph to vector database
        
        Args:
            graph: Code graph data
        """
        asyncio.run(self._store_code_graph_async(graph))

    async def _store_code_graph_async(self, graph: Dict[str, Any]) -> None:
        """Async store code graph"""
        records = []
        
        for entity in tqdm(graph.get("entities", []), desc="Storing code entities"):
            # Build entity description text
            content_parts = []
            content_parts.append(f"{entity['type']}: {entity['name']}")
            if entity.get("docstring"):
                content_parts.append(f"Description: {entity['docstring']}")
            if entity.get("params"):
                content_parts.append(f"Params: {', '.join(entity['params'])}")
            if entity.get("return_type"):
                content_parts.append(f"Returns: {entity['return_type']}")
            content_parts.append(f"File: {entity['file_path']}:{entity.get('line_number', 1)}")
            
            content = "\n".join(content_parts)
            
            embedding = await self.embedder.generate_embedding(content)
            
            if embedding:
                records.append({
                    "id": entity["id"],
                    "content": content,
                    "vector": embedding,
                    "source_type": "code",
                    "source_path": entity["file_path"],
                    "chunk_id": entity["id"],
                    "created_at": datetime.now().isoformat(),
                    "accessed_at": datetime.now().isoformat(),
                    "access_count": 0,
                })
        
        if records:
            self.code_table.add(records)

    def search(self, query: str, top_k: int = 5) -> Dict[str, Any]:
        """
        Cross-document & code joint retrieval
        
        Args:
            query: Query question
            top_k: Number of results to return
            
        Returns:
            Retrieval results
        """
        import numpy as np
        
        # Generate query vector
        embedding = asyncio.run(self.embedder.generate_embedding(query))
        
        if not embedding:
            return {"document_results": [], "code_results": [], "combined": []}
        
        # Query documents
        doc_results = self.docs_table.search(embedding).limit(top_k).to_list()
        
        # Query code
        code_results = self.code_table.search(embedding).limit(top_k).to_list()
        
        # Merge and sort results
        combined = []
        for r in doc_results:
            combined.append({**r, "score": r.get("_distance", 0), "source": "document"})
        for r in code_results:
            combined.append({**r, "score": r.get("_distance", 0), "source": "code"})
        
        # Sort by distance (smaller distance = more relevant)
        combined.sort(key=lambda x: x["score"])
        
        # Update access count
        for r in combined[:top_k]:
            self._update_access(r["id"], r.get("source_type", "document"))
        
        return {
            "document_results": doc_results,
            "code_results": code_results,
            "combined": combined[:top_k],
        }

    def _update_access(self, record_id: str, source_type: str):
        """Update record access information"""
        table = self.docs_table if source_type == "document" else self.code_table
        
        try:
            # Get current record
            records = table.search().where(f"id = '{record_id}'").to_list()
            if records:
                record = records[0]
                record["access_count"] = record.get("access_count", 0) + 1
                record["accessed_at"] = datetime.now().isoformat()
                
                # Update record
                table.update(record, f"id = '{record_id}'")
        except Exception as e:
            print(f"Error updating access count: {e}")

    def generate_index(self) -> Path:
        """
        Generate memory_index.md memory index file
        
        Returns:
            Index file path
        """
        index_path = self.project_path / "memory_index.md"
        
        # Get statistics
        doc_count = len(self.docs_table.search().to_list()) - 1  # Subtract init record
        code_count = len(self.code_table.search().to_list()) - 1
        
        lines = [
            "# 🧠 Memory Index\n",
            "> This file is auto-generated by DocSync-MemGuard\n",
            f"> Generated: {datetime.now():%Y-%m-%d %H:%M:%S}\n\n",
            "## 📊 Statistics\n\n",
            f"- **Documents indexed:** {doc_count}\n",
            f"- **Code entities indexed:** {code_count}\n",
            f"- **Total entries:** {doc_count + code_count}\n\n",
            "## 📁 Project Structure\n\n",
            "```\nThis index tracks:\n- Documents: PDF, Word, Excel, PPT, Markdown\n- Code: Python, JavaScript, TypeScript, Java, Go, Rust, C++\n```\n\n",
            "## 🔄 Last Updated\n\n",
            f"> Index auto-syncs with Git commits\n",
        ]
        
        index_path.write_text("".join(lines), encoding="utf-8")
        return index_path

    def evolve(self) -> Dict[str, Any]:
        """
        Knowledge base self-evolution
        
        Returns:
            Evolution result
        """
        results = {
            "merged_duplicates": 0,
            "removed_expired": 0,
            "optimized_weights": 0,
        }
        
        # Merge duplicate memories
        results["merged_duplicates"] = self._merge_duplicates()
        
        # Remove expired data
        results["removed_expired"] = self._remove_expired()
        
        # Optimize retrieval weights
        results["optimized_weights"] = self._optimize_weights()
        
        return results

    def _merge_duplicates(self) -> int:
        """Merge duplicate memory entries"""
        # Simplified implementation: check records with same content
        merged_count = 0
        try:
            # Get all records
            doc_records = self.docs_table.search().to_list()
            code_records = self.code_table.search().to_list()
            
            # Simple duplicate detection (based on content hash)
            content_hashes = set()
            
            for record in doc_records + code_records:
                content = record.get("content", "")
                if content:
                    content_hash = hash(content)
                    if content_hash in content_hashes:
                        merged_count += 1
                    else:
                        content_hashes.add(content_hash)
        except Exception as e:
            print(f"Error merging duplicates: {e}")
        
        return merged_count

    def _remove_expired(self) -> int:
        """Remove expired data"""
        removed_count = 0
        retention_days = self.config.get("memory", {}).get("cold_retention_days", 30)
        cutoff_date = (datetime.now() - timedelta(days=retention_days)).isoformat()
        
        try:
            # Remove expired document records
            expired_docs = self.docs_table.search().where(f"accessed_at < '{cutoff_date}'").to_list()
            removed_count += len(expired_docs)
            for doc in expired_docs:
                self.docs_table.delete(f"id = '{doc['id']}'")
            
            # Remove expired code records
            expired_code = self.code_table.search().where(f"accessed_at < '{cutoff_date}'").to_list()
            removed_count += len(expired_code)
            for code in expired_code:
                self.code_table.delete(f"id = '{code['id']}'")
        except Exception as e:
            print(f"Error removing expired records: {e}")
        
        return removed_count

    def _optimize_weights(self) -> int:
        """Optimize retrieval weights"""
        # Mark hot data based on access frequency
        optimized_count = 0
        hot_threshold = self.config.get("memory", {}).get("hot_threshold", 10)
        
        try:
            # Update document table
            hot_docs = self.docs_table.search().where(f"access_count >= {hot_threshold}").to_list()
            for doc in hot_docs:
                doc["is_hot"] = True
                self.docs_table.update(doc, f"id = '{doc['id']}'")
            optimized_count += len(hot_docs)
            
            # Update code table
            hot_code = self.code_table.search().where(f"access_count >= {hot_threshold}").to_list()
            for code in hot_code:
                code["is_hot"] = True
                self.code_table.update(code, f"id = '{code['id']}'")
            optimized_count += len(hot_code)
        except Exception as e:
            print(f"Error optimizing weights: {e}")
        
        return optimized_count

    def get_stats(self) -> Dict[str, Any]:
        """Get storage statistics"""
        doc_count = len(self.docs_table.search().to_list()) - 1
        code_count = len(self.code_table.search().to_list()) - 1
        
        return {
            "total_documents": doc_count,
            "total_code_entities": code_count,
            "total_entries": doc_count + code_count,
            "storage_path": str(self.memory_dir),
        }

    def clear(self) -> None:
        """Clear all memories"""
        if "documents" in self.db.table_names():
            self.db.drop_table("documents")
        if "code_graph" in self.db.table_names():
            self.db.drop_table("code_graph")
        self._init_tables()