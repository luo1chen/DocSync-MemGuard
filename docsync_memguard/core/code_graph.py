"""
Code Graph Generator - Scan project and generate source code knowledge graph using CodeGraph
"""

import os
import ast
import json
from pathlib import Path
from typing import List, Dict, Optional, Any, Set
from dataclasses import dataclass, field
from tqdm import tqdm


@dataclass
class CodeEntity:
    """Code entity"""
    id: str
    name: str
    type: str
    file_path: str
    line_number: int
    docstring: Optional[str] = None
    params: Optional[List[str]] = None
    return_type: Optional[str] = None
    parent: Optional[str] = None
    children: List[str] = field(default_factory=list)
    dependencies: List[str] = field(default_factory=list)


@dataclass
class CodeRelation:
    """Code relation"""
    source: str
    target: str
    type: str
    details: Optional[str] = None


class CodeGraph:
    """Code graph generator supporting multi-language source code parsing"""

    SUPPORTED_LANGUAGES = {
        ".py": "python",
        ".js": "javascript",
        ".ts": "typescript",
        ".jsx": "javascript",
        ".tsx": "typescript",
        ".java": "java",
        ".go": "go",
        ".rs": "rust",
        ".cpp": "cpp",
        ".c": "cpp",
    }

    def __init__(self, project_path: str):
        """
        Initialize code graph generator
        
        Args:
            project_path: Project path
        """
        self.project_path = Path(project_path)
        self.entities: Dict[str, CodeEntity] = {}
        self.relations: List[CodeRelation] = []
        self.entity_id_counter = 0

    def generate(self, exclude_patterns: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Generate project code knowledge graph
        
        Args:
            exclude_patterns: File/directory patterns to exclude
            
        Returns:
            Code graph data
        """
        exclude_patterns = exclude_patterns or ["node_modules", "dist", ".git", "__pycache__", "venv"]
        
        # Reset state
        self.entities = {}
        self.relations = []
        self.entity_id_counter = 0
        
        # Collect all source files
        source_files = []
        for ext in self.SUPPORTED_LANGUAGES:
            for file_path in self.project_path.rglob(f"*{ext}"):
                if self._should_exclude(file_path, exclude_patterns):
                    continue
                source_files.append(file_path)
        
        # Parse each file
        with tqdm(total=len(source_files), desc="Building code graph") as pbar:
            for file_path in source_files:
                lang = self.SUPPORTED_LANGUAGES[file_path.suffix]
                self._parse_file(file_path, lang)
                pbar.update(1)
        
        # Build dependency relations
        self._build_dependencies()
        
        return {
            "entities": [e.__dict__ for e in self.entities.values()],
            "relations": [r.__dict__ for r in self.relations],
            "metadata": {
                "total_entities": len(self.entities),
                "total_relations": len(self.relations),
                "project_path": str(self.project_path),
            },
        }

    def _should_exclude(self, file_path: Path, patterns: List[str]) -> bool:
        """Check if file should be excluded"""
        path_str = str(file_path)
        return any(pattern in path_str for pattern in patterns)

    def _parse_file(self, file_path: Path, lang: str) -> None:
        """Parse single source file"""
        try:
            if lang == "python":
                self._parse_python_file(file_path)
            elif lang in ["javascript", "typescript"]:
                self._parse_js_file(file_path)
            elif lang == "java":
                self._parse_java_file(file_path)
            elif lang == "go":
                self._parse_go_file(file_path)
            else:
                # For other languages, use generic parsing
                self._parse_generic_file(file_path, lang)
        except Exception as e:
            print(f"Error parsing {file_path}: {e}")

    def _parse_python_file(self, file_path: Path) -> None:
        """Parse Python file"""
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
            
            tree = ast.parse(content)
            file_relative_path = file_path.relative_to(self.project_path)
            
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    self._add_class(node, file_relative_path)
                elif isinstance(node, ast.FunctionDef):
                    self._add_function(node, file_relative_path)
                elif isinstance(node, ast.AsyncFunctionDef):
                    self._add_function(node, file_relative_path)
                    
        except Exception as e:
            print(f"Failed to parse Python file {file_path}: {e}")

    def _add_class(self, node: ast.ClassDef, file_path: Path) -> None:
        """Add class entity"""
        class_id = self._generate_id()
        docstring = ast.get_docstring(node)
        
        entity = CodeEntity(
            id=class_id,
            name=node.name,
            type="class",
            file_path=str(file_path),
            line_number=node.lineno,
            docstring=docstring,
        )
        self.entities[class_id] = entity
        
        # Record inheritance relations
        for base in node.bases:
            if isinstance(base, ast.Name):
                self._add_relation(class_id, base.id, "inherits_from")

    def _add_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef, file_path: Path) -> None:
        """Add function/method entity"""
        func_id = self._generate_id()
        docstring = ast.get_docstring(node)
        
        params = [arg.arg for arg in node.args.args]
        return_type = None
        if node.returns:
            return_type = self._get_type_name(node.returns)
        
        entity = CodeEntity(
            id=func_id,
            name=node.name,
            type="function",
            file_path=str(file_path),
            line_number=node.lineno,
            docstring=docstring,
            params=params,
            return_type=return_type,
        )
        self.entities[func_id] = entity

    def _get_type_name(self, node: ast.AST) -> str:
        """Get type name"""
        if isinstance(node, ast.Name):
            return node.id
        elif isinstance(node, ast.Attribute):
            return f"{self._get_type_name(node.value)}.{node.attr}"
        elif isinstance(node, ast.Subscript):
            return f"{self._get_type_name(node.value)}[{self._get_type_name(node.slice)}]"
        return str(node)

    def _parse_js_file(self, file_path: Path) -> None:
        """Parse JavaScript/TypeScript file"""
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
            
            file_relative_path = file_path.relative_to(self.project_path)
            
            # Use simple regex matching to extract functions and classes
            import re
            
            # Match function definitions
            func_pattern = r"(?:async\s+)?function\s+(\w+)\s*\("
            for match in re.finditer(func_pattern, content):
                func_name = match.group(1)
                line_num = content[:match.start()].count("\n") + 1
                func_id = self._generate_id()
                self.entities[func_id] = CodeEntity(
                    id=func_id,
                    name=func_name,
                    type="function",
                    file_path=str(file_relative_path),
                    line_number=line_num,
                )
            
            # Match class definitions
            class_pattern = r"class\s+(\w+)"
            for match in re.finditer(class_pattern, content):
                class_name = match.group(1)
                line_num = content[:match.start()].count("\n") + 1
                class_id = self._generate_id()
                self.entities[class_id] = CodeEntity(
                    id=class_id,
                    name=class_name,
                    type="class",
                    file_path=str(file_relative_path),
                    line_number=line_num,
                )
                
        except Exception as e:
            print(f"Failed to parse JS/TS file {file_path}: {e}")

    def _parse_java_file(self, file_path: Path) -> None:
        """Parse Java file"""
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
            
            file_relative_path = file_path.relative_to(self.project_path)
            
            import re
            
            # Match class definitions
            class_pattern = r"(?:public\s+)?(?:abstract\s+)?(?:final\s+)?class\s+(\w+)"
            for match in re.finditer(class_pattern, content):
                class_name = match.group(1)
                line_num = content[:match.start()].count("\n") + 1
                class_id = self._generate_id()
                self.entities[class_id] = CodeEntity(
                    id=class_id,
                    name=class_name,
                    type="class",
                    file_path=str(file_relative_path),
                    line_number=line_num,
                )
                
        except Exception as e:
            print(f"Failed to parse Java file {file_path}: {e}")

    def _parse_go_file(self, file_path: Path) -> None:
        """Parse Go file"""
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
            
            file_relative_path = file_path.relative_to(self.project_path)
            
            import re
            
            # Match function definitions
            func_pattern = r"func\s+(?:\(\w+\s+\*\w+\)\s+)?(\w+)\s*\("
            for match in re.finditer(func_pattern, content):
                func_name = match.group(1)
                line_num = content[:match.start()].count("\n") + 1
                func_id = self._generate_id()
                self.entities[func_id] = CodeEntity(
                    id=func_id,
                    name=func_name,
                    type="function",
                    file_path=str(file_relative_path),
                    line_number=line_num,
                )
                
        except Exception as e:
            print(f"Failed to parse Go file {file_path}: {e}")

    def _parse_generic_file(self, file_path: Path, lang: str) -> None:
        """Generic file parsing"""
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
            
            file_relative_path = file_path.relative_to(self.project_path)
            
            # Create file-level entity
            file_id = self._generate_id()
            self.entities[file_id] = CodeEntity(
                id=file_id,
                name=file_path.name,
                type="file",
                file_path=str(file_relative_path),
                line_number=1,
            )
            
        except Exception as e:
            print(f"Failed to parse {lang} file {file_path}: {e}")

    def _build_dependencies(self) -> None:
        """Build dependency relations between entities"""
        # Simplified dependency analysis: based on file names and import statements
        pass

    def _generate_id(self) -> str:
        """Generate unique entity ID"""
        self.entity_id_counter += 1
        return f"entity_{self.entity_id_counter}"

    def _add_relation(self, source_id: str, target_name: str, relation_type: str) -> None:
        """Add relation"""
        # Find target entity
        target_id = None
        for entity in self.entities.values():
            if entity.name == target_name:
                target_id = entity.id
                break
        
        if target_id:
            self.relations.append(CodeRelation(
                source=source_id,
                target=target_id,
                type=relation_type,
            ))

    def export_graph(self, output_path: str) -> None:
        """Export code graph as JSON"""
        graph_data = self.generate()
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(graph_data, f, indent=2, ensure_ascii=False)

    def get_entity_by_name(self, name: str) -> Optional[CodeEntity]:
        """Find entity by name"""
        for entity in self.entities.values():
            if entity.name == name:
                return entity
        return None

    def get_entities_by_type(self, entity_type: str) -> List[CodeEntity]:
        """Get entities by type"""
        return [e for e in self.entities.values() if e.type == entity_type]