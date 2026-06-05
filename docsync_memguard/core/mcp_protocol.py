"""
Model Context Protocol (MCP) Server for DocSync-MemGuard

This module implements the MCP protocol for integrating DocSync-MemGuard
with AI coding agents like Cursor, Claude Code, OpenClaw, and OpenManus.
"""

import json
import logging
from typing import Any, Dict, List, Optional
from pathlib import Path
from dataclasses import dataclass, field
from datetime import datetime

logger = logging.getLogger(__name__)


@dataclass
class MCPMessage:
    """MCP protocol message"""
    jsonrpc: str = "2.0"
    id: Optional[str] = None
    method: Optional[str] = None
    params: Optional[Dict[str, Any]] = None
    result: Optional[Any] = None
    error: Optional[Dict[str, Any]] = None


@dataclass
class MCPTool:
    """MCP tool definition"""
    name: str
    description: str
    input_schema: Dict[str, Any]


@dataclass
class MCPServerCapabilities:
    """MCP server capabilities"""
    tools: bool = True
    resources: bool = True
    prompts: bool = False


class DocSyncMCPProtocol:
    """DocSync-MemGuard MCP Protocol Handler"""

    TOOLS = [
        MCPTool(
            name="docsync_import",
            description="Import documents and code into the knowledge base",
            input_schema={
                "type": "object",
                "properties": {
                    "project_path": {
                        "type": "string",
                        "description": "Path to the project directory"
                    },
                    "exclude_patterns": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "File/directory patterns to exclude"
                    }
                }
            }
        ),
        MCPTool(
            name="docsync_query",
            description="Query documents and code from the knowledge base",
            input_schema={
                "type": "object",
                "properties": {
                    "project_path": {
                        "type": "string",
                        "description": "Path to the project directory"
                    },
                    "query": {
                        "type": "string",
                        "description": "Natural language query"
                    },
                    "top_k": {
                        "type": "integer",
                        "description": "Number of results to return",
                        "default": 5
                    }
                },
                "required": ["query"]
            }
        ),
        MCPTool(
            name="docsync_guard",
            description="Check consistency between documents and code",
            input_schema={
                "type": "object",
                "properties": {
                    "project_path": {
                        "type": "string",
                        "description": "Path to the project directory"
                    },
                    "commit_range": {
                        "type": "string",
                        "description": "Git commit range to check"
                    },
                    "auto_fix": {
                        "type": "boolean",
                        "description": "Whether to auto-fix issues",
                        "default": False
                    }
                }
            }
        ),
        MCPTool(
            name="docsync_evolve",
            description="Self-evolve the knowledge base",
            input_schema={
                "type": "object",
                "properties": {
                    "project_path": {
                        "type": "string",
                        "description": "Path to the project directory"
                    }
                }
            }
        ),
        MCPTool(
            name="docsync_snapshot",
            description="Create a knowledge base snapshot",
            input_schema={
                "type": "object",
                "properties": {
                    "project_path": {
                        "type": "string",
                        "description": "Path to the project directory"
                    },
                    "message": {
                        "type": "string",
                        "description": "Snapshot message"
                    }
                }
            }
        ),
        MCPTool(
            name="docsync_status",
            description="Get system status and statistics",
            input_schema={
                "type": "object",
                "properties": {
                    "project_path": {
                        "type": "string",
                        "description": "Path to the project directory"
                    }
                }
            }
        ),
    ]

    def __init__(self, project_path: str = "."):
        """
        Initialize MCP protocol handler

        Args:
            project_path: Path to the project directory
        """
        self.project_path = project_path
        self.capabilities = MCPServerCapabilities()
        self._memguard = None

    def _get_memguard(self):
        """Lazy load DocSyncMemGuard instance"""
        if self._memguard is None:
            from docsync_memguard import DocSyncMemGuard
            self._memguard = DocSyncMemGuard(self.project_path)
        return self._memguard

    def handle_request(self, message: MCPMessage) -> MCPMessage:
        """
        Handle MCP protocol request

        Args:
            message: MCP message

        Returns:
            MCP response message
        """
        try:
            if message.method == "initialize":
                return self._handle_initialize(message)
            elif message.method == "tools/list":
                return self._handle_tools_list(message)
            elif message.method == "tools/call":
                return self._handle_tools_call(message)
            elif message.method == "resources/list":
                return self._handle_resources_list(message)
            elif message.method == "ping":
                return self._handle_ping(message)
            else:
                return MCPMessage(
                    id=message.id,
                    error={
                        "code": -32601,
                        "message": f"Method not found: {message.method}"
                    }
                )
        except Exception as e:
            logger.error(f"Error handling MCP request: {e}", exc_info=True)
            return MCPMessage(
                id=message.id,
                error={
                    "code": -32603,
                    "message": f"Internal error: {str(e)}"
                }
            )

    def _handle_initialize(self, message: MCPMessage) -> MCPMessage:
        """Handle initialize request"""
        return MCPMessage(
            id=message.id,
            result={
                "protocolVersion": "2024-11-05",
                "capabilities": {
                    "tools": self.capabilities.tools,
                    "resources": self.capabilities.resources,
                    "prompts": self.capabilities.prompts,
                },
                "serverInfo": {
                    "name": "docsync-memguard",
                    "version": "0.1.0",
                },
            }
        )

    def _handle_tools_list(self, message: MCPMessage) -> MCPMessage:
        """Handle tools/list request"""
        tools = [
            {
                "name": tool.name,
                "description": tool.description,
                "inputSchema": tool.input_schema,
            }
            for tool in self.TOOLS
        ]
        return MCPMessage(
            id=message.id,
            result={"tools": tools}
        )

    def _handle_tools_call(self, message: MCPMessage) -> MCPMessage:
        """Handle tools/call request"""
        params = message.params or {}
        tool_name = params.get("name")
        arguments = params.get("arguments", {})

        try:
            if tool_name == "docsync_import":
                result = self._tool_docsync_import(arguments)
            elif tool_name == "docsync_query":
                result = self._tool_docsync_query(arguments)
            elif tool_name == "docsync_guard":
                result = self._tool_docsync_guard(arguments)
            elif tool_name == "docsync_evolve":
                result = self._tool_docsync_evolve(arguments)
            elif tool_name == "docsync_snapshot":
                result = self._tool_docsync_snapshot(arguments)
            elif tool_name == "docsync_status":
                result = self._tool_docsync_status(arguments)
            else:
                return MCPMessage(
                    id=message.id,
                    error={
                        "code": -32602,
                        "message": f"Unknown tool: {tool_name}"
                    }
                )

            return MCPMessage(
                id=message.id,
                result={
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(result, indent=2, ensure_ascii=False)
                        }
                    ],
                    "isError": False,
                }
            )
        except Exception as e:
            logger.error(f"Error calling tool {tool_name}: {e}", exc_info=True)
            return MCPMessage(
                id=message.id,
                result={
                    "content": [
                        {
                            "type": "text",
                            "text": f"Error: {str(e)}"
                        }
                    ],
                    "isError": True,
                }
            )

    def _handle_resources_list(self, message: MCPMessage) -> MCPMessage:
        """Handle resources/list request"""
        resources = [
            {
                "uri": "docsync://memory/index",
                "name": "Memory Index",
                "description": "Overview of indexed documents and code",
                "mimeType": "text/markdown",
            },
            {
                "uri": "docsync://memory/stats",
                "name": "Memory Statistics",
                "description": "Statistics about the knowledge base",
                "mimeType": "application/json",
            },
        ]
        return MCPMessage(
            id=message.id,
            result={"resources": resources}
        )

    def _handle_ping(self, message: MCPMessage) -> MCPMessage:
        """Handle ping request"""
        return MCPMessage(
            id=message.id,
            result={"pong": True}
        )

    def _tool_docsync_import(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Tool: Import knowledge"""
        project_path = arguments.get("project_path", self.project_path)
        exclude_patterns = arguments.get("exclude_patterns")

        memguard = self._get_memguard()
        result = memguard.import_knowledge(exclude_patterns)

        return {
            "status": "success",
            "project_path": project_path,
            "import_result": result,
            "timestamp": datetime.now().isoformat(),
        }

    def _tool_docsync_query(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Tool: Query knowledge"""
        project_path = arguments.get("project_path", self.project_path)
        query = arguments.get("query", "")
        top_k = arguments.get("top_k", 5)

        memguard = self._get_memguard()
        result = memguard.query(query, top_k)

        return {
            "status": "success",
            "project_path": project_path,
            "query": query,
            "result_count": len(result.get("combined", [])),
            "results": result,
            "timestamp": datetime.now().isoformat(),
        }

    def _tool_docsync_guard(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Tool: Check consistency"""
        project_path = arguments.get("project_path", self.project_path)
        commit_range = arguments.get("commit_range")
        auto_fix = arguments.get("auto_fix", False)

        memguard = self._get_memguard()
        result = memguard.guard(commit_range, auto_fix)

        report = result.get("report")
        return {
            "status": "success",
            "project_path": project_path,
            "commit_range": commit_range,
            "auto_fix": auto_fix,
            "files_checked": report.files_checked if report else 0,
            "issue_count": report.issue_count if report else 0,
            "quality_score": report.score if report else 0,
            "issues": [
                {
                    "file": issue.file_path,
                    "type": issue.issue_type,
                    "severity": issue.severity,
                    "description": issue.description,
                }
                for issue in (report.issues if report else [])
            ],
            "timestamp": datetime.now().isoformat(),
        }

    def _tool_docsync_evolve(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Tool: Evolve knowledge base"""
        project_path = arguments.get("project_path", self.project_path)

        memguard = self._get_memguard()
        result = memguard.evolve()

        return {
            "status": "success",
            "project_path": project_path,
            "evolution_result": result,
            "timestamp": datetime.now().isoformat(),
        }

    def _tool_docsync_snapshot(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Tool: Create snapshot"""
        project_path = arguments.get("project_path", self.project_path)
        message = arguments.get("message", "MCP snapshot")

        memguard = self._get_memguard()
        commit_hash = memguard.snapshot(message)

        return {
            "status": "success",
            "project_path": project_path,
            "snapshot_hash": commit_hash,
            "message": message,
            "timestamp": datetime.now().isoformat(),
        }

    def _tool_docsync_status(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Tool: Get status"""
        project_path = arguments.get("project_path", self.project_path)

        memguard = self._get_memguard()
        status = memguard.get_status()

        return {
            "status": "success",
            "project_path": project_path,
            "system_status": status,
            "timestamp": datetime.now().isoformat(),
        }


def create_mcp_server(project_path: str = ".") -> DocSyncMCPProtocol:
    """
    Create MCP server instance

    Args:
        project_path: Path to the project directory

    Returns:
        MCP server instance
    """
    return DocSyncMCPProtocol(project_path)
