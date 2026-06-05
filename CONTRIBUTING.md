# Contributing to DocSync-MemGuard

Thank you for your interest in contributing to DocSync-MemGuard!

## Development Setup

1. Clone the repository
```bash
git clone https://github.com/DocGuard-AI/DocSync-MemGuard.git
cd DocSync-MemGuard
```

2. Install dependencies
```bash
pip install -e ".[dev]"
```

3. Install Ollama models
```bash
ollama pull qwen3.5:14b
ollama pull nomic-embed-text
```

## Running Tests

```bash
pytest tests/
```

## Code Style

We use ruff for formatting and linting:

```bash
ruff format .
ruff check .
```

## Pull Request Process

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests and linting
5. Submit a pull request

## Reporting Issues

Please report issues on GitHub with:
- Clear description of the problem
- Steps to reproduce
- Expected vs actual behavior
- Environment details (OS, Python version, etc.)
