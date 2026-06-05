"""
Document Parser - Convert non-standard documents to Markdown using MarkItDown
"""

import os
import subprocess
import asyncio
from pathlib import Path
from typing import List, Dict, Optional, Any
from dataclasses import dataclass
from tqdm import tqdm


@dataclass
class DocInfo:
    """Document information"""
    source_path: str
    output_path: str
    doc_type: str
    name: str
    size: int
    status: str
    error: Optional[str] = None


class DocParser:
    """Document parser, supports PDF/Word/Excel/PPT/TXT to Markdown conversion"""

    SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".xlsx", ".xls", ".pptx", ".ppt", ".txt", ".md"}

    def __init__(self, project_path: str):
        """
        Initialize document parser
        
        Args:
            project_path: Project path
        """
        self.project_path = Path(project_path)
        self.output_dir = self.project_path / ".project_memory" / "docs"
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def parse_all(self, exclude_patterns: Optional[List[str]] = None) -> List[DocInfo]:
        """
        Batch parse all documents in project directory

        Args:
            exclude_patterns: File/directory patterns to exclude

        Returns:
            List of parsed documents
        """
        exclude_patterns = exclude_patterns or ["node_modules", "dist", ".git", "__pycache__"]
        results = []

        # Collect all files to process
        files_to_process = []
        for ext in self.SUPPORTED_EXTENSIONS:
            for file_path in self.project_path.rglob(f"*{ext}"):
                if self._should_exclude(file_path, exclude_patterns):
                    continue
                files_to_process.append(file_path)

        # Batch process files
        with tqdm(total=len(files_to_process), desc="Parsing documents") as pbar:
            for file_path in files_to_process:
                result = self._parse_file(file_path)
                results.append(result)
                pbar.update(1)

        return results

    async def parse_all_async(self, exclude_patterns: Optional[List[str]] = None) -> List[DocInfo]:
        """
        Asynchronously batch parse documents

        Args:
            exclude_patterns: File/directory patterns to exclude

        Returns:
            List of parsed documents
        """
        exclude_patterns = exclude_patterns or ["node_modules", "dist", ".git", "__pycache__"]

        # Collect all files to process
        files_to_process = []
        for ext in self.SUPPORTED_EXTENSIONS:
            for file_path in self.project_path.rglob(f"*{ext}"):
                if self._should_exclude(file_path, exclude_patterns):
                    continue
                files_to_process.append(file_path)

        # Asynchronous processing
        tasks = [self._parse_file_async(file_path) for file_path in files_to_process]
        results = await asyncio.gather(*tasks)

        return results

    def _should_exclude(self, file_path: Path, patterns: List[str]) -> bool:
        """Check if file should be excluded"""
        path_str = str(file_path)
        return any(pattern in path_str for pattern in patterns)

    def _parse_file(self, file_path: Path) -> DocInfo:
        """Parse single file"""
        try:
            if file_path.suffix == ".md":
                # Copy Markdown files directly
                content = file_path.read_text(encoding="utf-8")
                output_path = self.output_dir / file_path.relative_to(self.project_path)
                output_path.parent.mkdir(parents=True, exist_ok=True)
                output_path.write_text(content, encoding="utf-8")
            else:
                # Convert using MarkItDown
                content = self._convert_with_markitdown(file_path)
                if content is None:
                    return DocInfo(
                        source_path=str(file_path),
                        output_path="",
                        doc_type=file_path.suffix[1:].upper(),
                        name=file_path.name,
                        size=0,
                        status="failed",
                        error="MarkItDown conversion failed",
                    )

                output_path = self.output_dir / f"{file_path.stem}.md"
                output_path.parent.mkdir(parents=True, exist_ok=True)
                output_path.write_text(content, encoding="utf-8")

            return DocInfo(
                source_path=str(file_path),
                output_path=str(output_path),
                doc_type=file_path.suffix[1:].upper(),
                name=file_path.name,
                size=len(content),
                status="success",
            )
            
        except Exception as e:
            return DocInfo(
                source_path=str(file_path),
                output_path="",
                doc_type=file_path.suffix[1:].upper(),
                name=file_path.name,
                size=0,
                status="failed",
                error=str(e),
            )

    async def _parse_file_async(self, file_path: Path) -> DocInfo:
        """Asynchronously parse single file"""
        return self._parse_file(file_path)

    def _convert_with_markitdown(self, file_path: Path) -> Optional[str]:
        """
        Convert document to Markdown using MarkItDown

        Args:
            file_path: Source file path

        Returns:
            Converted Markdown content
        """
        try:
            result = subprocess.run(
                ["markitdown", str(file_path)],
                capture_output=True,
                text=True,
                timeout=120,
            )
            if result.returncode == 0:
                return result.stdout
            else:
                print(f"MarkItDown error for {file_path}: {result.stderr}")
                return None
        except FileNotFoundError:
            print("MarkItDown not found. Install: pip install markitdown")
            return None
        except subprocess.TimeoutExpired:
            print(f"MarkItDown timeout for {file_path}")
            return None

    def generate_memory_index(self, docs: List[DocInfo]) -> Path:
        """
        Generate memory_index.md memory index file

        Args:
            docs: List of parsed documents

        Returns:
            Index file path
        """
        index_path = self.project_path / "memory_index.md"

        # Group by type
        docs_by_type = {}
        for doc in docs:
            if doc.doc_type not in docs_by_type:
                docs_by_type[doc.doc_type] = []
            docs_by_type[doc.doc_type].append(doc)
        
        lines = [
            "# 🧠 Memory Index\n",
            "> This file is auto-generated by DocSync-MemGuard\n",
            f"> Generated: {__import__('datetime').datetime.now():%Y-%m-%d %H:%M:%S}\n\n",
        ]

        # Add statistics
        total_docs = len(docs)
        total_size = sum(doc.size for doc in docs)
        success_count = sum(1 for doc in docs if doc.status == "success")
        failed_count = total_docs - success_count

        lines.append("## 📊 Statistics\n\n")
        lines.append(f"- **Total documents:** {total_docs}\n")
        lines.append(f"- **Successfully parsed:** {success_count}\n")
        lines.append(f"- **Failed:** {failed_count}\n")
        lines.append(f"- **Total size:** {total_size / 1024:.2f} KB\n\n")

        # Add document list
        lines.append("## 📄 Documents\n\n")
        
        for doc_type, doc_list in sorted(docs_by_type.items()):
            lines.append(f"### {doc_type}\n\n")
            
            for doc in doc_list:
                status_icon = "✓" if doc.status == "success" else "✗"
                rel_path = Path(doc.output_path).relative_to(self.project_path) if doc.output_path else "N/A"
                
                lines.append(f"- [{status_icon}] [{doc.name}]({rel_path})")
                if doc.error:
                    lines.append(f"  > Error: {doc.error}")
                lines.append("\n")
        
        index_path.write_text("".join(lines), encoding="utf-8")
        return index_path

    def get_supported_formats(self) -> List[str]:
        """Get supported document formats"""
        return sorted(list(self.SUPPORTED_EXTENSIONS))

    def validate_document(self, file_path: str) -> bool:
        """
        Validate if document can be parsed

        Args:
            file_path: File path

        Returns:
            Whether the format is supported
        """
        ext = Path(file_path).suffix.lower()
        return ext in self.SUPPORTED_EXTENSIONS
