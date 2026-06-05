"""
Test cases for DocSync-MemGuard
"""

import pytest
from pathlib import Path
import tempfile
import shutil


class TestDocParser:
    """Document parser tests"""

    def setup_method(self):
        """Setup before test"""
        self.test_dir = tempfile.mkdtemp()

    def teardown_method(self):
        """Cleanup after test"""
        if Path(self.test_dir).exists():
            shutil.rmtree(self.test_dir)

    def test_parser_init(self):
        """Test parser initialization"""
        from docsync_memguard.core.doc_parser import DocParser

        parser = DocParser(self.test_dir)
        assert parser.project_path == Path(self.test_dir)
        assert parser.output_dir.exists()


class TestCodeGraph:
    """Code graph tests"""

    def setup_method(self):
        """Setup before test"""
        self.test_dir = tempfile.mkdtemp()

        # Create test file
        test_file = Path(self.test_dir) / "test.py"
        test_file.write_text("""
def hello():
    '''Test function'''
    return "Hello"

class TestClass:
    def method(self):
        pass
""")

    def teardown_method(self):
        """Cleanup after test"""
        if Path(self.test_dir).exists():
            shutil.rmtree(self.test_dir)

    def test_code_graph_init(self):
        """Test code graph generator initialization"""
        from docsync_memguard.core.code_graph import CodeGraph

        generator = CodeGraph(self.test_dir)
        assert generator.project_path == Path(self.test_dir)

    def test_code_graph_generate(self):
        """Test code graph generation"""
        from docsync_memguard.core.code_graph import CodeGraph

        generator = CodeGraph(self.test_dir)
        graph = generator.generate()

        assert "entities" in graph
        assert "relations" in graph
        assert graph["metadata"]["total_entities"] > 0


class TestEmbedder:
    """Embedder tests"""

    def test_embedder_init(self):
        """Test embedder initialization"""
        from docsync_memguard.core.embedder import Embedder

        embedder = Embedder()
        assert embedder.base_url == "http://localhost:11434"
        assert embedder.model == "nomic-embed-text"


class TestChunkProcessor:
    """Chunk processor tests"""

    def test_chunk_text_small(self):
        """Test small text chunking"""
        from docsync_memguard.core.embedder import ChunkProcessor

        processor = ChunkProcessor(chunk_size=100)
        text = "Hello world"
        chunks = processor.chunk_text(text)

        assert len(chunks) == 1
        assert chunks[0]["text"] == text

    def test_chunk_text_large(self):
        """Test large text chunking"""
        from docsync_memguard.core.embedder import ChunkProcessor

        processor = ChunkProcessor(chunk_size=10, overlap=2)
        text = "A" * 100
        chunks = processor.chunk_text(text)

        assert len(chunks) > 1

    def test_chunk_by_structure(self):
        """Test structure-based chunking"""
        from docsync_memguard.core.embedder import ChunkProcessor

        processor = ChunkProcessor()
        text = """# Title

Content here.

## Section

More content.
"""
        chunks = processor.chunk_by_structure(text)

        assert len(chunks) > 0
        assert any(c["type"] == "section" for c in chunks)


class TestGuardChecker:
    """Guard checker tests"""

    def setup_method(self):
        """Setup before test"""
        self.test_dir = tempfile.mkdtemp()

    def teardown_method(self):
        """Cleanup after test"""
        if Path(self.test_dir).exists():
            shutil.rmtree(self.test_dir)

    def test_guard_init(self):
        """Test guard initialization"""
        from docsync_memguard.core.guard_check import GuardChecker

        guard = GuardChecker(self.test_dir)
        assert guard.project_path == Path(self.test_dir)


class TestMemoryStore:
    """Memory store tests"""

    def setup_method(self):
        """Setup before test"""
        self.test_dir = tempfile.mkdtemp()

    def teardown_method(self):
        """Cleanup after test"""
        if Path(self.test_dir).exists():
            shutil.rmtree(self.test_dir)

    def test_memory_store_init(self):
        """Test memory store initialization"""
        from docsync_memguard.core.memory_store import MemoryStore

        store = MemoryStore(self.test_dir)
        assert store.project_path == Path(self.test_dir)


class TestGitListener:
    """Git listener tests"""

    def setup_method(self):
        """Setup before test"""
        self.test_dir = tempfile.mkdtemp()

    def teardown_method(self):
        """Cleanup after test"""
        if Path(self.test_dir).exists():
            shutil.rmtree(self.test_dir)

    def test_git_listener_init(self):
        """Test git listener initialization"""
        from docsync_memguard.core.git_listen import GitListener

        listener = GitListener(self.test_dir)
        assert listener.project_path == Path(self.test_dir)


class TestDocSyncMemGuard:
    """DocSyncMemGuard main class tests"""

    def setup_method(self):
        """Setup before test"""
        self.test_dir = tempfile.mkdtemp()

    def teardown_method(self):
        """Cleanup after test"""
        if Path(self.test_dir).exists():
            shutil.rmtree(self.test_dir)

    def test_main_init(self):
        """Test main class initialization"""
        from docsync_memguard import DocSyncMemGuard

        memguard = DocSyncMemGuard(self.test_dir)
        assert memguard.project_path == self.test_dir
        assert memguard.doc_parser is not None
        assert memguard.code_graph is not None
        assert memguard.memory_store is not None