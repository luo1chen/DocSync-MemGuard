"""
DocSync-MemGuard CLI - Command Line Entry Point
"""

import click
from pathlib import Path
from rich.console import Console
from rich.table import Table
from rich.progress import Progress

from docsync_memguard import DocSyncMemGuard, __version__

console = Console()


@click.group()
@click.version_option(version=__version__, prog_name="docsync")
def main():
    """DocSync-MemGuard - Code-Document Linked Memory Guard System"""
    pass


@main.command()
@click.argument("project_path", default=".")
@click.option("--exclude", "-e", multiple=True, help="File/directory patterns to exclude")
def import_knowledge(project_path, exclude):
    """Dual-source knowledge base import"""
    console.print("🔄 Starting dual-source knowledge import...", style="bold blue")
    
    try:
        memguard = DocSyncMemGuard(project_path)
        
        with Progress(console=console) as progress:
            task = progress.add_task("Processing...", total=4)
            
            result = memguard.import_knowledge(exclude_patterns=list(exclude))
            
            console.print(f"\n✅ Knowledge import completed!", style="bold green")
            console.print(f"   - Documents: {result['docs_count']}")
            console.print(f"   - Code entities: {result['code_entities_count']}")
            console.print(f"   - Code relations: {result['code_relations_count']}")
            
    except Exception as e:
        console.print(f"❌ Import failed: {e}", style="bold red")


@main.command()
@click.argument("project_path", default=".")
@click.argument("query")
@click.option("--top-k", "-k", default=5, help="Number of results to return")
def query(project_path, query, top_k):
    """Cross-document & code joint intelligent retrieval"""
    console.print(f"🔍 Querying: {query}", style="bold blue")
    
    try:
        memguard = DocSyncMemGuard(project_path)
        result = memguard.query(query, top_k)
        
        console.print(f"\n📊 Results (total {len(result['combined'])}):", style="bold green")
        
        table = Table(show_header=True, header_style="bold magenta")
        table.add_column("Source", style="cyan")
        table.add_column("Content Preview", style="white")
        table.add_column("Path", style="yellow")
        
        for item in result["combined"]:
            content_preview = item.get("content", "")[:100] + "..." if len(item.get("content", "")) > 100 else item.get("content", "")
            table.add_row(
                item.get("source", "unknown"),
                content_preview,
                item.get("source_path", "")
            )
        
        console.print(table)
        
    except Exception as e:
        console.print(f"❌ Query failed: {e}", style="bold red")


@main.command()
@click.argument("project_path", default=".")
@click.option("--check-commits", help="Commit range to check")
@click.option("--auto-fix", is_flag=True, help="Auto-fix issues")
@click.option("--output", "-o", help="Output report file")
def guard(project_path, check_commits, auto_fix, output):
    """Code-document consistency guard"""
    console.print("🛡️ Running consistency check...", style="bold blue")
    
    try:
        memguard = DocSyncMemGuard(project_path)
        result = memguard.guard(check_commits, auto_fix)
        
        report = result["report"]
        
        console.print(f"\n📋 Check Report:", style="bold green")
        console.print(f"   - Files checked: {report.files_checked}")
        console.print(f"   - Issues found: {report.issue_count}")
        console.print(f"   - Quality score: {report.score}/100")
        
        if report.issues:
            console.print("\n⚠️ Issues Found:", style="bold yellow")
            
            table = Table(show_header=True, header_style="bold magenta")
            table.add_column("File", style="cyan")
            table.add_column("Type", style="white")
            table.add_column("Severity", style="white")
            table.add_column("Description", style="white")
            
            for issue in report.issues:
                severity_color = {
                    "high": "bold red",
                    "medium": "bold yellow",
                    "low": "bold green"
                }.get(issue.severity, "white")
                
                table.add_row(
                    issue.file_path,
                    issue.issue_type,
                    console.render_str(f"[{severity_color}]{issue.severity}[/{severity_color}]"),
                    issue.description
                )
            
            console.print(table)
            
            if auto_fix and "fix_results" in result:
                console.print("\n🔧 Auto-fix Results:", style="bold green")
                for fix in result["fix_results"]:
                    status = "✅" if fix["fixed"] else "❌"
                    console.print(f"   {status} {fix['file_path']}: {fix['message']}")
        
        if output:
            report_md = memguard.guard_checker.generate_report_markdown(report)
            with open(output, "w", encoding="utf-8") as f:
                f.write(report_md)
            console.print(f"\n📝 Report saved to: {output}", style="bold green")
        
    except Exception as e:
        console.print(f"❌ Check failed: {e}", style="bold red")


@main.command()
@click.argument("project_path", default=".")
def evolve(project_path):
    """Knowledge base self-evolution engine"""
    console.print("🧬 Starting knowledge base evolution...", style="bold blue")
    
    try:
        memguard = DocSyncMemGuard(project_path)
        result = memguard.evolve()
        
        console.print("\n✅ Evolution completed!", style="bold green")
        console.print(f"   - Merged duplicates: {result['merged_duplicates']}")
        console.print(f"   - Removed expired: {result['removed_expired']}")
        console.print(f"   - Optimized weights: {result['optimized_weights']}")
        
    except Exception as e:
        console.print(f"❌ Evolution failed: {e}", style="bold red")


@main.command()
@click.argument("project_path", default=".")
@click.option("--message", "-m", help="Snapshot message")
def snapshot(project_path, message):
    """Create knowledge base snapshot"""
    console.print("📸 Creating snapshot...", style="bold blue")
    
    try:
        memguard = DocSyncMemGuard(project_path)
        commit_hash = memguard.snapshot(message)
        
        if commit_hash:
            console.print(f"✅ Snapshot created!", style="bold green")
            console.print(f"   Commit: {commit_hash}")
        else:
            console.print("⚠️ No changes to snapshot", style="bold yellow")
            
    except Exception as e:
        console.print(f"❌ Snapshot failed: {e}", style="bold red")


@main.command()
@click.argument("project_path", default=".")
@click.argument("commit_hash")
def restore(project_path, commit_hash):
    """Restore knowledge base from snapshot"""
    console.print(f"🔄 Restoring from snapshot: {commit_hash}", style="bold blue")
    
    try:
        memguard = DocSyncMemGuard(project_path)
        success = memguard.restore(commit_hash)
        
        if success:
            console.print(f"✅ Restore successful!", style="bold green")
        else:
            console.print("❌ Restore failed", style="bold red")
            
    except Exception as e:
        console.print(f"❌ Restore failed: {e}", style="bold red")


@main.command()
@click.argument("project_path", default=".")
def setup_hooks(project_path):
    """Setup Git hooks"""
    console.print("🔗 Setting up Git hooks...", style="bold blue")
    
    try:
        memguard = DocSyncMemGuard(project_path)
        result = memguard.setup_git_hooks()
        
        console.print("\n✅ Hooks setup completed!", style="bold green")
        console.print(f"   - pre-commit: {'✅' if result['pre_commit'] else '❌'}")
        console.print(f"   - post-commit: {'✅' if result['post_commit'] else '❌'}")
        
    except Exception as e:
        console.print(f"❌ Setup failed: {e}", style="bold red")


@main.command()
@click.argument("project_path", default=".")
def status(project_path):
    """Get system status"""
    console.print("📊 Getting system status...", style="bold blue")
    
    try:
        memguard = DocSyncMemGuard(project_path)
        status = memguard.get_status()
        
        console.print("\nSystem Status:", style="bold green")
        
        table = Table(show_header=True, header_style="bold magenta")
        table.add_column("Module", style="cyan")
        table.add_column("Status", style="white")
        
        # Ollama status
        ollama_status = status.get("ollama_status", {})
        ollama_text = f"{ollama_status.get('status', 'unknown')}"
        if ollama_status.get("available_models"):
            ollama_text += f" ({len(ollama_status['available_models'])} models)"
        table.add_row("Ollama", ollama_text)
        
        # Git status
        git_status = "✅ Git repo" if status.get("is_git_repo") else "❌ Not a Git repo"
        table.add_row("Git", git_status)
        
        # Storage status
        storage = status.get("storage_stats", {})
        table.add_row("Documents", str(storage.get("total_documents", 0)))
        table.add_row("Code entities", str(storage.get("total_code_entities", 0)))
        table.add_row("Total entries", str(storage.get("total_entries", 0)))
        
        console.print(table)
        
    except Exception as e:
        console.print(f"❌ Failed to get status: {e}", style="bold red")


@main.command()
@click.argument("project_path", default=".")
def init(project_path):
    """Initialize project"""
    console.print("🚀 Initializing DocSync-MemGuard project...", style="bold blue")
    
    try:
        memguard = DocSyncMemGuard(project_path)
        
        # Check Git repo
        if not memguard.git_listener.is_git_repo():
            memguard.git_listener.init_repo()
            console.print("✅ Created Git repo", style="bold green")
        
        # Setup hooks
        memguard.setup_git_hooks()
        console.print("✅ Setup Git hooks", style="bold green")
        
        # Create config file
        config_path = Path(project_path) / "config.yaml"
        if not config_path.exists():
            default_config = """# DocSync-MemGuard Configuration

ollama:
  base_url: "http://localhost:11434"
  model: "qwen3.5:14b"
  embedding: "nomic-embed-text"

storage:
  vector_db: "./.project_memory/index"
  doc_store: "./.project_memory/docs"
  code_graph_store: "./.project_memory/code_graph"

memory:
  hot_threshold: 10
  cold_retention_days: 30

git:
  auto_snapshot: true
  snapshot_on_import: true

guard:
  auto_check_on_commit: true
  score_threshold: 80
"""
            config_path.write_text(default_config, encoding="utf-8")
            console.print("✅ Created config file", style="bold green")
        
        console.print("\n🎉 Project initialized!", style="bold green")
        console.print("   Run `docsync import .` to start importing knowledge")
        
    except Exception as e:
        console.print(f"❌ Initialization failed: {e}", style="bold red")


@main.command()
def version():
    """Show version info"""
    console.print(f"DocSync-MemGuard v{__version__}", style="bold blue")
    console.print("Code-Document Linked Memory Guard System")


if __name__ == "__main__":
    main()