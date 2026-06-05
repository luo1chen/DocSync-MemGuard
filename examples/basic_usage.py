"""
Example project - Demonstrating basic usage of DocSync-MemGuard
"""

from docsync_memguard import DocSyncMemGuard


def main():
    """Basic usage example"""
    # Initialize
    project_path = "./example_project"
    memguard = DocSyncMemGuard(project_path)

    # Dual-source import
    print("=== Dual-source Import ===")
    result = memguard.import_knowledge()
    print(f"Documents imported: {result['docs_count']}")
    print(f"Code entities: {result['code_entities_count']}")

    # Intelligent retrieval
    print("\n=== Cross-source Retrieval ===")
    results = memguard.query("User login")
    print(f"Retrieval results: {results}")

    # Consistency guard
    print("\n=== Consistency Guard ===")
    report = memguard.guard(check_commits="HEAD~1")
    print(f"Quality score: {report.score}/100")
    print(f"Issues found: {report.issue_count}")


if __name__ == "__main__":
    main()