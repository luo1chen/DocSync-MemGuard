# DocSync-MemGuard

<div align="center">

![GitHub stars](https://img.shields.io/github/stars/DocGuard-AI/DocSync-MemGuard)
![GitHub forks](https://img.shields.io/github/forks/DocGuard-AI/DocSync-MemGuard)
![License](https://img.shields.io/github/license/DocGuard-AI/DocSync-MemGuard)
![Python](https://img.shields.io/badge/python-3.10+-blue)

**代码文档联动记忆守卫系统 - 打通源码与文档的双向同步、智能检索与AI自优化**

中文文档 | [English](./README.md)

</div>

---

## 📋 项目简介

DocSync-MemGuard 是 [DocGuard-AI](https://github.com/luo1chen/DocGuard-AI) 的子项目，专注于**源码+全格式文档一体化知识库、版本联动校验、本地离线记忆**，面向开发者&AI编程Agent。

### 🌟 核心特性

| 特性 | 描述 |
|---------|-------------|
| 🔄 **双源导入** | PDF/Word/Excel/PPT转Markdown + 源码知识图谱，存入向量记忆 |
| 🔍 **联合检索** | 自然语言查询文档与代码实现 |
| 🛡️ **一致性守卫** | Git提交时自动校验文档-代码匹配度 |
| 🧬 **自进化** | 从用户修正中自动优化知识库 |
| 🔒 **完全本地** | Ollama本地大模型+Embedding，数据不出本机 |

---

## 🎯 四大核心模块

### 1️⃣ ds-import | 双源知识库一键入库

```bash
docsync import ./myproject
```

- 批量转换非MD格式文档为标准Markdown
- 扫描项目源码生成代码知识图谱
- 本地Ollama生成向量并存入LanceDB
- 自动生成 `memory_index.md`

### 2️⃣ ds-query | 跨文档&代码联合智能检索

```bash
docsync query ./myproject "查找用户登录接口的文档和后端代码"
```

- 自然语言双源查询
- 分层记忆调度：热数据常驻上下文，冷数据按需加载

### 3️⃣ ds-guard | 代码文档一致性守卫

```bash
docsync guard ./myproject --check-commits HEAD~1
```

- Git提交钩子自动触发
- 检测过时文档、参数不匹配、缺失注释
- 输出修复清单和质量评分报告

### 4️⃣ ds-mem-evolve | 知识库自进化引擎

```bash
docsync evolve ./myproject
```

- 记录用户查询修正
- 自动合并冗余记忆、清理过期数据
- 优化分块规则和检索权重

---

## 🛠️ 技术栈

| 类别 | 依赖 | 用途 |
|----------|------------|---------|
| 文档解析 | Microsoft MarkItDown | PDF/Word/Excel/PPT转Markdown |
| 代码解析 | CodeGraph | 源码知识图谱生成 |
| 本地大模型 | Ollama + Qwen3.5 | 本地LLM推理+Embedding |
| 记忆存储 | AgentMemory + LanceDB | 分层持久化向量记忆 |
| Git集成 | GitPython | 监听Git提交、自动快照 |

---

## 🚀 快速开始

### 安装

```bash
# Python依赖
pip install docsync-memguard

# 安装Ollama模型
ollama pull qwen3.5:14b
ollama pull nomic-embed-text
```

### 初始化项目

```bash
# 在项目根目录初始化
docsync init

# 查看状态
docsync status
```

### 基本使用

```bash
# 双源导入
docsync import ./myproject

# 智能检索
docsync query ./myproject "用户登录逻辑"

# 一致性检查
docsync guard ./myproject

# 设置Git钩子
docsync setup-hooks
```

---

## 🔧 配置

创建 `config.yaml`:

```yaml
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
  hook_precommit: true

guard:
  auto_check_on_commit: true
  score_threshold: 80
```

---

## 📁 项目结构

```
DocSync-MemGuard/
├── docsync_memguard/
│   ├── __init__.py              # 主入口
│   ├── core/                    # 核心模块
│   │   ├── doc_parser.py        # MarkItDown文档转换
│   │   ├── code_graph.py        # CodeGraph源码解析
│   │   ├── memory_store.py      # AgentMemory+向量库
│   │   ├── git_listen.py        # Git提交监听钩子
│   │   ├── guard_check.py       # 文档-代码一致性检查
│   │   └── embedder.py          # Ollama向量化
│   ├── cli/                     # CLI入口
│   │   └── docsync-cli.py
│   └── agent_rules/             # Cursor/Claude配置
│       ├── cursor_rules.yaml
│       └── claude_commands.yaml
├── config.yaml                  # 配置文件
├── pyproject.toml
├── requirements.txt
└── README.md
```

---

## 🔌 多端接入

### Cursor / Claude Code

```bash
# Cursor
cp docsync_memguard/agent_rules/cursor_rules.yaml ~/.cursor/rules/

# Claude Code
cp docsync_memguard/agent_rules/claude_commands.yaml ~/.claude/commands/
```

### OpenClaw / MCP协议

DocSync-MemGuard 支持通过MCP协议接入OpenClaw、OpenManus等通用AI Agent。

---

## 📖 使用示例

### 示例1：双源导入

```python
from docsync_memguard import DocSyncMemGuard

# 初始化
memguard = DocSyncMemGuard("./myproject")

# 导入文档和代码
result = memguard.import_knowledge(
    exclude_patterns=["node_modules", "dist", ".git"]
)

print(f"文档数: {result['docs_count']}")
print(f"代码实体: {result['code_entities_count']}")
print(f"代码关系: {result['code_relations_count']}")
```

### 示例2：智能检索

```python
# 查询
result = memguard.query(
    "用户登录接口的实现和文档",
    top_k=5
)

for item in result["combined"]:
    print(f"来源: {item['source']}")
    print(f"路径: {item['source_path']}")
    print(f"内容: {item['content'][:100]}...")
```

### 示例3：一致性检查

```python
# Git提交前检查
report = memguard.guard(check_commits="HEAD~1")

print(f"检查文件数: {report.files_checked}")
print(f"发现问题: {report.issue_count}")
print(f"质量评分: {report.score}/100")

for issue in report.issues:
    print(f"[{issue.severity}] {issue.file_path}: {issue.description}")
```

---

## 🤝 贡献指南

欢迎贡献代码、报告问题或提出建议！

1. Fork 本仓库
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 创建 Pull Request

---

## 📄 许可证

本项目采用 MIT 许可证 - 详见 [LICENSE](LICENSE) 文件

---

## 🙏 致谢

本项目基于以下开源技术构建：

- [MarkItDown](https://github.com/microsoft/markitdown) - Microsoft文档转换工具
- [CodeGraph](https://github.com/codegraph-project/codegraph) - 代码知识图谱
- [Ollama](https://github.com/ollama/ollama) - 本地大模型运行时
- [LanceDB](https://github.com/lancedb/lancedb) - 向量数据库

---

## 📮 联系方式

- 项目主页: [https://github.com/DocGuard-AI/DocSync-MemGuard](https://github.com/DocGuard-AI/DocSync-MemGuard)
- 问题反馈: [GitHub Issues](https://github.com/DocGuard-AI/DocSync-MemGuard/issues)

---

<div align="center">

**⭐ 如果这个项目对你有帮助，请给一个Star支持一下！⭐**

Made with ❤️ by DocGuard-AI Team

</div>