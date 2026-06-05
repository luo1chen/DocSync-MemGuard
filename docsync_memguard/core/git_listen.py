"""
Git Listener - Monitor Git commit events, auto-trigger document validation & knowledge base snapshots
"""

import os
import subprocess
from pathlib import Path
from typing import Optional, Dict, Any, List
from datetime import datetime


class GitListener:
    """Git commit listener"""

    def __init__(self, project_path: str):
        """
        Initialize Git listener
        
        Args:
            project_path: Project path
        """
        self.project_path = Path(project_path)
        self.git_dir = self.project_path / ".git"
        self.hooks_dir = self.git_dir / "hooks"
        self._ensure_hooks_dir()

    def _ensure_hooks_dir(self):
        """Ensure hooks directory exists"""
        if self.git_dir.exists():
            self.hooks_dir.mkdir(parents=True, exist_ok=True)

    def is_git_repo(self, path: Optional[str] = None) -> bool:
        """
        Check if it's a Git repository
        
        Args:
            path: Path (defaults to project path)
            
        Returns:
            Whether it's a Git repository
        """
        target_path = Path(path) if path else self.project_path
        return (target_path / ".git").exists()

    def create_snapshot(self, message: Optional[str] = None) -> Optional[str]:
        """
        Create knowledge base snapshot (Git commit)
        
        Args:
            message: Commit message
            
        Returns:
            Commit hash
        """
        if not self.is_git_repo():
            print("Not a Git repository")
            return None
        
        try:
            # Check for uncommitted changes
            status = self._run_git_command("status --porcelain")
            if not status.strip():
                print("No changes to commit")
                return None
            
            # Add all changes
            self._run_git_command("add .")
            
            # Commit
            commit_msg = message or f"[DocSync-MemGuard] Auto-snapshot {datetime.now():%Y-%m-%d %H:%M:%S}"
            self._run_git_command(f'commit -m "{commit_msg}"')
            
            # Get commit hash
            commit_hash = self._run_git_command("rev-parse HEAD")
            return commit_hash.strip()
            
        except Exception as e:
            print(f"Error creating snapshot: {e}")
            return None

    def restore_snapshot(self, commit_hash: str) -> bool:
        """
        Restore knowledge base from snapshot
        
        Args:
            commit_hash: Commit hash to restore
            
        Returns:
            Whether successful
        """
        if not self.is_git_repo():
            print("Not a Git repository")
            return False
        
        try:
            # Hard reset to specified commit
            self._run_git_command(f"reset --hard {commit_hash}")
            return True
            
        except Exception as e:
            print(f"Error restoring snapshot: {e}")
            return False

    def get_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get commit history
        
        Args:
            limit: Number of commits to return
            
        Returns:
            Commit history list
        """
        if not self.is_git_repo():
            return []
        
        try:
            output = self._run_git_command(
                f"log --oneline --format='%h|%ad|%s' --date=short -n {limit}"
            )
            
            commits = []
            for line in output.strip().split("\n"):
                parts = line.split("|", 2)
                if len(parts) == 3:
                    commits.append({
                        "hash": parts[0],
                        "date": parts[1],
                        "message": parts[2],
                    })
            
            return commits
            
        except Exception as e:
            print(f"Error getting history: {e}")
            return []

    def setup_pre_commit_hook(self) -> bool:
        """
        Setup pre-commit hook (check document consistency before commit)
        
        Returns:
            Whether successful
        """
        if not self.is_git_repo():
            return False
        
        hook_path = self.hooks_dir / "pre-commit"
        
        hook_content = '''#!/bin/bash
# DocSync-MemGuard pre-commit hook
# Check documentation consistency before commit

echo "🔍 Running DocSync-MemGuard consistency check..."

# Run docsync guard check
if command -v docsync &> /dev/null; then
    docsync guard --check-commits HEAD
    if [ $? -ne 0 ]; then
        echo "❌ Documentation consistency check failed"
        echo "   Please fix issues before committing or use --no-verify to skip"
        exit 1
    fi
    echo "✅ Documentation consistency check passed"
else
    echo "⚠️ docsync not found, skipping consistency check"
fi

exit 0
'''
        
        try:
            with open(hook_path, "w") as f:
                f.write(hook_content)
            
            # Set executable permission
            hook_path.chmod(0o755)
            return True
            
        except Exception as e:
            print(f"Error setting up pre-commit hook: {e}")
            return False

    def setup_post_commit_hook(self) -> bool:
        """
        Setup post-commit hook (auto-update knowledge base after commit)
        
        Returns:
            Whether successful
        """
        if not self.is_git_repo():
            return False
        
        hook_path = self.hooks_dir / "post-commit"
        
        hook_content = '''#!/bin/bash
# DocSync-MemGuard post-commit hook
# Update knowledge base after commit

echo "🔄 Updating DocSync-MemGuard knowledge base..."

# Run docsync import to update knowledge base
if command -v docsync &> /dev/null; then
    docsync import . --quiet
    echo "✅ Knowledge base updated successfully"
else
    echo "⚠️ docsync not found, skipping knowledge base update"
fi

exit 0
'''
        
        try:
            with open(hook_path, "w") as f:
                f.write(hook_content)
            
            # Set executable permission
            hook_path.chmod(0o755)
            return True
            
        except Exception as e:
            print(f"Error setting up post-commit hook: {e}")
            return False

    def setup_hooks(self) -> Dict[str, bool]:
        """
        Setup both pre-commit and post-commit hooks
        
        Returns:
            Hook setup results
        """
        return {
            "pre_commit": self.setup_pre_commit_hook(),
            "post_commit": self.setup_post_commit_hook(),
        }

    def remove_hooks(self) -> None:
        """Remove all hooks"""
        hooks = ["pre-commit", "post-commit"]
        for hook in hooks:
            hook_path = self.hooks_dir / hook
            if hook_path.exists():
                hook_path.unlink()

    def get_diff(self, commit1: str, commit2: str) -> str:
        """
        Get diff between two commits
        
        Args:
            commit1: Start commit
            commit2: End commit
            
        Returns:
            Diff content
        """
        if not self.is_git_repo():
            return ""
        
        try:
            return self._run_git_command(f"diff {commit1}..{commit2}")
        except Exception as e:
            print(f"Error getting diff: {e}")
            return ""

    def get_changed_files(self, commit_range: Optional[str] = None) -> List[str]:
        """
        Get list of changed files
        
        Args:
            commit_range: Commit range (e.g., HEAD~1..HEAD)
            
        Returns:
            List of changed files
        """
        if not self.is_git_repo():
            return []
        
        try:
            if commit_range:
                output = self._run_git_command(f"diff --name-only {commit_range}")
            else:
                output = self._run_git_command("diff --name-only HEAD~1..HEAD")
            
            return [f for f in output.strip().split("\n") if f]
        except Exception as e:
            print(f"Error getting changed files: {e}")
            return []

    def _run_git_command(self, command: str) -> str:
        """
        Run Git command
        
        Args:
            command: Git command
            
        Returns:
            Command output
        """
        result = subprocess.run(
            ["git"] + command.split(),
            cwd=self.project_path,
            capture_output=True,
            text=True,
        )
        
        if result.returncode != 0:
            raise Exception(f"Git command failed: {result.stderr}")
        
        return result.stdout

    def init_repo(self) -> bool:
        """
        Initialize Git repository
        
        Returns:
            Whether successful
        """
        if self.is_git_repo():
            return False
        
        try:
            self._run_git_command("init")
            self._run_git_command('config user.email "docsync@memguard.local"')
            self._run_git_command('config user.name "DocSync-MemGuard"')
            return True
        except Exception as e:
            print(f"Error initializing repo: {e}")
            return False