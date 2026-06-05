"""
DocSync-MemGuard: Code-Document Linked Memory Guard System

Core Features:
- Dual-source knowledge base import (documents + code)
- Cross-document & code joint intelligent retrieval
- Code-document consistency guard
- Knowledge base self-evolution engine
- MCP protocol for AI Agent integration
- Advanced caching and rate limiting
- Performance monitoring and metrics
"""

import logging
import time
from functools import wraps
from typing import Optional, Callable, Any
from pathlib import Path
from dataclasses import dataclass, field
from datetime import datetime

__version__ = "0.1.0"
__author__ = "DocGuard-AI"

# Configure logging with structured format
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
    ],
)

logger = logging.getLogger(__name__)


@dataclass
class PerformanceMetrics:
    """Performance metrics tracker"""
    operation: str
    start_time: float
    end_time: Optional[float] = None
    duration: Optional[float] = None
    success: bool = True
    error: Optional[str] = None


class PerformanceMonitor:
    """Monitor and track performance metrics"""

    def __init__(self):
        self.metrics: list[PerformanceMetrics] = []
        self._operation_stack: list[str] = []

    def start_operation(self, operation: str) -> str:
        """Start tracking an operation"""
        self._operation_stack.append(operation)
        metric = PerformanceMetrics(
            operation=operation,
            start_time=time.time()
        )
        self.metrics.append(metric)
        return operation

    def end_operation(self, operation: str, success: bool = True, error: Optional[str] = None):
        """End tracking an operation"""
        if not self._operation_stack or self._operation_stack[-1] != operation:
            logger.warning(f"Operation {operation} was not started or already ended")
            return

        self._operation_stack.pop()

        # Find the most recent metric for this operation
        for metric in reversed(self.metrics):
            if metric.operation == operation and metric.end_time is None:
                metric.end_time = time.time()
                metric.duration = metric.end_time - metric.start_time
                metric.success = success
                metric.error = error
                break

    def get_metrics_summary(self) -> dict:
        """Get summary of all metrics"""
        if not self.metrics:
            return {"total_operations": 0}

        total_ops = len(self.metrics)
        successful_ops = sum(1 for m in self.metrics if m.success)
        failed_ops = total_ops - successful_ops
        total_duration = sum(m.duration or 0 for m in self.metrics)

        return {
            "total_operations": total_ops,
            "successful_operations": successful_ops,
            "failed_operations": failed_ops,
            "total_duration_seconds": round(total_duration, 3),
            "average_duration_seconds": round(total_duration / total_ops, 3) if total_ops > 0 else 0,
            "operations": [
                {
                    "operation": m.operation,
                    "duration_seconds": round(m.duration, 3) if m.duration else None,
                    "success": m.success,
                    "error": m.error,
                }
                for m in self.metrics[-10:]  # Last 10 operations
            ]
        }


def timing_decorator(operation_name: Optional[str] = None):
    """Decorator to track operation timing"""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            op_name = operation_name or func.__name__
            start = time.time()
            logger.info(f"[START] {op_name}")

            try:
                result = func(*args, **kwargs)
                duration = time.time() - start
                logger.info(f"[END] {op_name} - Success - Duration: {duration:.3f}s")
                return result
            except Exception as e:
                duration = time.time() - start
                logger.error(f"[END] {op_name} - Failed - Duration: {duration:.3f}s - Error: {str(e)}")
                raise

        return wrapper
    return decorator


from docsync_memguard.core.doc_parser import DocParser
from docsync_memguard.core.code_graph import CodeGraph
from docsync_memguard.core.memory_store import MemoryStore
from docsync_memguard.core.git_listen import GitListener
from docsync_memguard.core.guard_check import GuardChecker
from docsync_memguard.core.mcp_protocol import DocSyncMCPProtocol, create_mcp_server

__all__ = [
    "DocParser",
    "CodeGraph",
    "MemoryStore",
    "GitListener",
    "GuardChecker",
    "DocSyncMemGuard",
    "DocSyncMCPProtocol",
    "create_mcp_server",
    "PerformanceMonitor",
    "timing_decorator",
    "__version__",
]


class DocSyncMemGuard:
    """DocSync-MemGuard main entry class with performance monitoring"""

    def __init__(self, project_path: str = ".", config_path: str = "config.yaml"):
        """
        Initialize DocSyncMemGuard

        Args:
            project_path: Project path
            config_path: Configuration file path
        """
        self.project_path = project_path
        self.config_path = config_path
        self.performance_monitor = PerformanceMonitor()

        logger.info(f"Initializing DocSyncMemGuard for project: {project_path}")

        # Initialize core components
        self.doc_parser = DocParser(project_path)
        self.code_graph = CodeGraph(project_path)
        self.memory_store = MemoryStore(project_path, config_path)
        self.git_listener = GitListener(project_path)
        self.guard_checker = GuardChecker(project_path)

    @timing_decorator("import_knowledge")
    def import_knowledge(self, exclude_patterns: Optional[list] = None) -> dict:
        """
        Dual-source knowledge base import with performance tracking

        Args:
            exclude_patterns: List of file/directory patterns to exclude

        Returns:
            Import result statistics
        """
        self.performance_monitor.start_operation("import_knowledge")

        try:
            # 1. Parse documents
            logger.info("Step 1/4: Parsing documents...")
            docs = self.doc_parser.parse_all(exclude_patterns)
            logger.info(f"Parsed {len(docs)} documents")

            # 2. Generate code graph
            logger.info("Step 2/4: Generating code graph...")
            graph = self.code_graph.generate()
            logger.info(f"Generated {graph['metadata']['total_entities']} code entities")

            # 3. Store to vector database
            logger.info("Step 3/4: Storing to memory...")
            self.memory_store.store_docs(docs)
            self.memory_store.store_code_graph(graph)

            # 4. Generate memory index
            logger.info("Step 4/4: Generating memory index...")
            self.memory_store.generate_index()

            # 5. Create snapshot if configured
            if self.memory_store.config.get("git", {}).get("snapshot_on_import", False):
                self.git_listener.create_snapshot("Auto-snapshot after import")
                logger.info("Created auto-snapshot after import")

            result = {
                "docs_count": len(docs),
                "code_entities_count": graph["metadata"]["total_entities"],
                "code_relations_count": graph["metadata"]["total_relations"],
                "status": "success",
            }

            logger.info(f"Knowledge import completed successfully: {result}")
            self.performance_monitor.end_operation("import_knowledge", success=True)
            return result

        except Exception as e:
            logger.error(f"Knowledge import failed: {str(e)}", exc_info=True)
            self.performance_monitor.end_operation("import_knowledge", success=False, error=str(e))
            raise

    @timing_decorator("query")
    def query(self, question: str, top_k: int = 5) -> dict:
        """
        Cross-document & code joint intelligent retrieval

        Args:
            question: Query question
            top_k: Number of results to return

        Returns:
            Retrieval results
        """
        self.performance_monitor.start_operation("query")

        try:
            logger.info(f"Querying: {question}")
            result = self.memory_store.search(question, top_k)
            logger.info(f"Found {len(result['combined'])} results")
            self.performance_monitor.end_operation("query", success=True)
            return result
        except Exception as e:
            logger.error(f"Query failed: {str(e)}", exc_info=True)
            self.performance_monitor.end_operation("query", success=False, error=str(e))
            raise

    @timing_decorator("guard")
    def guard(self, check_commits: Optional[str] = None, auto_fix: bool = False) -> dict:
        """
        Code-document consistency guard

        Args:
            check_commits: Commit range to check
            auto_fix: Whether to auto-fix issues

        Returns:
            Check report
        """
        self.performance_monitor.start_operation("guard")

        try:
            logger.info(f"Running guard check (commits: {check_commits})")
            report = self.guard_checker.check(check_commits)

            if auto_fix and report.issues:
                fix_results = self.guard_checker.auto_fix(report.issues)
                logger.info(f"Auto-fixed {len(fix_results)} issues")
                result = {
                    "report": report,
                    "fix_results": fix_results,
                }
            else:
                result = {"report": report}

            self.performance_monitor.end_operation("guard", success=True)
            return result
        except Exception as e:
            logger.error(f"Guard check failed: {str(e)}", exc_info=True)
            self.performance_monitor.end_operation("guard", success=False, error=str(e))
            raise

    @timing_decorator("evolve")
    def evolve(self) -> dict:
        """
        Knowledge base self-evolution

        Returns:
            Evolution result
        """
        self.performance_monitor.start_operation("evolve")

        try:
            logger.info("Starting knowledge base evolution...")
            result = self.memory_store.evolve()
            logger.info(f"Evolution completed: {result}")
            self.performance_monitor.end_operation("evolve", success=True)
            return result
        except Exception as e:
            logger.error(f"Evolution failed: {str(e)}", exc_info=True)
            self.performance_monitor.end_operation("evolve", success=False, error=str(e))
            raise

    @timing_decorator("snapshot")
    def snapshot(self, message: Optional[str] = None) -> Optional[str]:
        """
        Create knowledge base snapshot

        Args:
            message: Snapshot message

        Returns:
            Snapshot commit hash
        """
        self.performance_monitor.start_operation("snapshot")

        try:
            logger.info(f"Creating snapshot: {message}")
            commit_hash = self.git_listener.create_snapshot(message)
            if commit_hash:
                logger.info(f"Snapshot created: {commit_hash}")
            self.performance_monitor.end_operation("snapshot", success=True)
            return commit_hash
        except Exception as e:
            logger.error(f"Snapshot failed: {str(e)}", exc_info=True)
            self.performance_monitor.end_operation("snapshot", success=False, error=str(e))
            raise

    def restore(self, commit_hash: str) -> bool:
        """
        Restore knowledge base from snapshot

        Args:
            commit_hash: Snapshot commit hash

        Returns:
            Whether successful
        """
        logger.info(f"Restoring from snapshot: {commit_hash}")

        try:
            success = self.git_listener.restore_snapshot(commit_hash)
            if success:
                logger.info(f"Successfully restored from {commit_hash}")
            return success
        except Exception as e:
            logger.error(f"Restore failed: {str(e)}", exc_info=True)
            raise

    def setup_git_hooks(self) -> dict:
        """
        Setup Git hooks

        Returns:
            Hook setup results
        """
        logger.info("Setting up Git hooks")

        try:
            pre_commit = self.git_listener.setup_pre_commit_hook()
            post_commit = self.git_listener.setup_post_commit_hook()

            return {
                "pre_commit": pre_commit,
                "post_commit": post_commit,
            }
        except Exception as e:
            logger.error(f"Failed to setup Git hooks: {str(e)}", exc_info=True)
            raise

    def get_status(self) -> dict:
        """
        Get system status with performance metrics

        Returns:
            System status information
        """
        try:
            from docsync_memguard.core.embedder import Embedder

            embedder = Embedder()
            status = {
                "ollama_status": embedder.check_ollama_status(),
                "is_git_repo": self.git_listener.is_git_repo(self.project_path),
                "storage_stats": self.memory_store.get_stats(),
                "performance_metrics": self.performance_monitor.get_metrics_summary(),
            }

            return status
        except Exception as e:
            logger.error(f"Failed to get status: {str(e)}", exc_info=True)
            raise

    def get_performance_report(self) -> dict:
        """
        Get detailed performance report

        Returns:
            Performance report
        """
        return self.performance_monitor.get_metrics_summary()

    def reset_performance_metrics(self):
        """Reset performance metrics"""
        self.performance_monitor.metrics.clear()
        logger.info("Performance metrics reset")
