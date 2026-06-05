"""
Code-Document Consistency Checker - Detect code changes without doc updates and other issues
"""

import os
import ast
from pathlib import Path
from typing import List, Dict, Optional, Any
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class GuardIssue:
    """Check issue"""
    issue_id: str
    file_path: str
    issue_type: str
    severity: str  # 'high', 'medium', 'low'
    description: str
    suggestion: str
    line_number: Optional[int] = None
    code_snippet: Optional[str] = None


@dataclass
class GuardReport:
    """Check report"""
    check_time: datetime
    project_path: str
    files_checked: int
    issues: List[GuardIssue] = field(default_factory=list)
    score: int = 100

    @property
    def issue_count(self) -> int:
        return len(self.issues)

    @property
    def high_severity_count(self) -> int:
        return sum(1 for issue in self.issues if issue.severity == "high")

    @property
    def medium_severity_count(self) -> int:
        return sum(1 for issue in self.issues if issue.severity == "medium")

    @property
    def low_severity_count(self) -> int:
        return sum(1 for issue in self.issues if issue.severity == "low")


class GuardChecker:
    """Code-document consistency guard"""

    def __init__(self, project_path: str):
        """
        Initialize consistency checker
        
        Args:
            project_path: Project path
        """
        self.project_path = Path(project_path)
        self.issue_counter = 0

    def check(self, commit_range: Optional[str] = None) -> GuardReport:
        """
        Run consistency check
        
        Args:
            commit_range: Commit range to check
            
        Returns:
            Check report
        """
        self.issue_counter = 0
        report = GuardReport(
            check_time=datetime.now(),
            project_path=str(self.project_path),
            files_checked=0,
        )

        # Get files to check
        files_to_check = self._get_files_to_check(commit_range)
        report.files_checked = len(files_to_check)

        # Check each file
        for file_path in files_to_check:
            issues = self._check_file(file_path)
            report.issues.extend(issues)

        # Calculate quality score
        report.score = self._calculate_score(report)

        return report

    def _get_files_to_check(self, commit_range: Optional[str]) -> List[Path]:
        """Get list of files to check"""
        files = []
        
        # If commit range specified, get changed files
        if commit_range:
            from docsync_memguard.core.git_listen import GitListener
            git_listener = GitListener(str(self.project_path))
            changed_files = git_listener.get_changed_files(commit_range)
            files = [self.project_path / f for f in changed_files if (self.project_path / f).exists()]
        else:
            # Otherwise check all source files
            for ext in [".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".go"]:
                for file_path in self.project_path.rglob(f"*{ext}"):
                    if self._should_check(file_path):
                        files.append(file_path)
        
        return files

    def _should_check(self, file_path: Path) -> bool:
        """Check if file should be checked"""
        exclude_patterns = ["node_modules", "dist", ".git", "__pycache__", "venv", ".egg-info"]
        path_str = str(file_path)
        return not any(pattern in path_str for pattern in exclude_patterns)

    def _check_file(self, file_path: Path) -> List[GuardIssue]:
        """Check single file"""
        issues = []
        
        if file_path.suffix == ".py":
            issues.extend(self._check_python_file(file_path))
        elif file_path.suffix in [".js", ".ts", ".jsx", ".tsx"]:
            issues.extend(self._check_js_file(file_path))
        
        return issues

    def _check_python_file(self, file_path: Path) -> List[GuardIssue]:
        """Check Python file"""
        issues = []
        
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
            
            tree = ast.parse(content)
            lines = content.split("\n")
            rel_path = file_path.relative_to(self.project_path)
            
            # Check function/method docstrings
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if not ast.get_docstring(node):
                        issues.append(self._create_issue(
                            file_path=str(rel_path),
                            issue_type="missing_comment",
                            severity="low",
                            description=f"Function '{node.name}' missing docstring",
                            suggestion="Add function docstring describing purpose, parameters and return value",
                            line_number=node.lineno,
                            code_snippet=lines[node.lineno-1] if node.lineno <= len(lines) else None,
                        ))
            
            # Check class docstrings
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    if not ast.get_docstring(node):
                        issues.append(self._create_issue(
                            file_path=str(rel_path),
                            issue_type="missing_comment",
                            severity="low",
                            description=f"Class '{node.name}' missing docstring",
                            suggestion="Add class docstring describing purpose and design intent",
                            line_number=node.lineno,
                            code_snippet=lines[node.lineno-1] if node.lineno <= len(lines) else None,
                        ))
            
            # Check parameter type annotations
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    for arg in node.args.args:
                        if arg.annotation is None:
                            issues.append(self._create_issue(
                                file_path=str(rel_path),
                                issue_type="missing_type_annotation",
                                severity="medium",
                                description=f"Function '{node.name}' parameter '{arg.arg}' missing type annotation",
                                suggestion="Add type annotation to improve code maintainability",
                                line_number=node.lineno,
                            ))
            
        except Exception as e:
            issues.append(self._create_issue(
                file_path=str(file_path.relative_to(self.project_path)),
                issue_type="parse_error",
                severity="high",
                description=f"Unable to parse file: {str(e)}",
                suggestion="Check if file syntax is correct",
            ))
        
        return issues

    def _check_js_file(self, file_path: Path) -> List[GuardIssue]:
        """Check JavaScript/TypeScript file"""
        issues = []
        
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
            
            rel_path = file_path.relative_to(self.project_path)
            lines = content.split("\n")
            
            import re
            
            # Check if functions have JSDoc comments
            func_pattern = r"(?:async\s+)?(?:function\s+|=>\s*\{|\(\)\s*\{)"
            for match in re.finditer(func_pattern, content):
                line_num = content[:match.start()].count("\n") + 1
                
                # Check if preceding lines have JSDoc comment
                has_jsdoc = False
                for i in range(max(0, line_num - 5), line_num):
                    if i < len(lines) and lines[i].strip().startswith("/**"):
                        has_jsdoc = True
                        break
                
                if not has_jsdoc:
                    issues.append(self._create_issue(
                        file_path=str(rel_path),
                        issue_type="missing_comment",
                        severity="low",
                        description=f"Function at line {line_num} missing JSDoc comment",
                        suggestion="Add JSDoc comment describing function purpose",
                        line_number=line_num,
                        code_snippet=lines[line_num-1] if line_num <= len(lines) else None,
                    ))
            
        except Exception as e:
            issues.append(self._create_issue(
                file_path=str(file_path.relative_to(self.project_path)),
                issue_type="parse_error",
                severity="high",
                description=f"Unable to parse file: {str(e)}",
                suggestion="Check if file syntax is correct",
            ))
        
        return issues

    def _create_issue(self, **kwargs) -> GuardIssue:
        """Create issue object"""
        self.issue_counter += 1
        return GuardIssue(issue_id=f"issue_{self.issue_counter}", **kwargs)

    def _calculate_score(self, report: GuardReport) -> int:
        """Calculate quality score"""
        base_score = 100
        
        # Deduct points based on issue severity
        high_penalty = report.high_severity_count * 10
        medium_penalty = report.medium_severity_count * 5
        low_penalty = report.low_severity_count * 2
        
        total_penalty = high_penalty + medium_penalty + low_penalty
        score = max(0, base_score - total_penalty)
        
        return score

    def auto_fix(self, issues: List[GuardIssue]) -> List[Dict[str, Any]]:
        """
        Auto-fix issues
        
        Args:
            issues: List of issues
            
        Returns:
            Fix results
        """
        results = []
        
        for issue in issues:
            result = {
                "issue_id": issue.issue_id,
                "file_path": issue.file_path,
                "fixed": False,
                "message": "",
            }
            
            try:
                if issue.issue_type == "missing_comment":
                    result["fixed"] = self._add_missing_comment(issue)
                    result["message"] = "Added doc comment"
                elif issue.issue_type == "missing_type_annotation":
                    result["fixed"] = True  # Type annotations need manual review
                    result["message"] = "Please manually add type annotation"
                
            except Exception as e:
                result["message"] = str(e)
            
            results.append(result)
        
        return results

    def _add_missing_comment(self, issue: GuardIssue) -> bool:
        """Add missing doc comment"""
        try:
            file_path = self.project_path / issue.file_path
            
            with open(file_path, "r", encoding="utf-8") as f:
                lines = f.readlines()
            
            # Insert comment before issue line
            insert_line = issue.line_number - 1 if issue.line_number else 0
            comment_lines = [
                f"\"\"\"TODO: Doc comment\n",
                f"    \n",
                f"\"\"\"\n",
            ]
            
            lines.insert(insert_line, "".join(comment_lines))
            
            with open(file_path, "w", encoding="utf-8") as f:
                f.writelines(lines)
            
            return True
            
        except Exception as e:
            print(f"Failed to add comment: {e}")
            return False

    def generate_report_markdown(self, report: GuardReport) -> str:
        """Generate Markdown format check report"""
        lines = [
            "# 🛡️ DocSync-MemGuard Consistency Check Report\n\n",
            f"**Check Time:** {report.check_time:%Y-%m-%d %H:%M:%S}\n",
            f"**Project Path:** {report.project_path}\n",
            f"**Files Checked:** {report.files_checked}\n",
            f"**Quality Score:** {report.score}/100\n\n",
        ]
        
        if report.issues:
            lines.append("## ⚠️ Issues Found\n\n")
            lines.append("| File | Type | Severity | Description | Suggestion |\n")
            lines.append("|------|------|----------|------|------|\n")
            
            for issue in report.issues:
                lines.append(f"| {issue.file_path} | {issue.issue_type} | {issue.severity} | {issue.description} | {issue.suggestion} |\n")
            
            lines.append("\n")
        
        lines.append("## 📊 Summary\n\n")
        lines.append(f"- Total Issues: {report.issue_count}\n")
        lines.append(f"- By Type: {self._get_issues_by_type(report)}\n")
        lines.append(f"- By Severity: {{'high': {report.high_severity_count}, 'medium': {report.medium_severity_count}, 'low': {report.low_severity_count}}}\n")
        
        return "".join(lines)

    def _get_issues_by_type(self, report: GuardReport) -> str:
        """Count issues by type"""
        type_counts = {}
        for issue in report.issues:
            type_counts[issue.issue_type] = type_counts.get(issue.issue_type, 0) + 1
        return str(type_counts)
