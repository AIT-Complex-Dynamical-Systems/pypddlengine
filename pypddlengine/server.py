"""
MCP Server for PDDL Engine

Provides tools for AI agents to interactively explore PDDL planning problems.
"""

import asyncio
import json
from pathlib import Path
from typing import Any
from mcp.server import Server
from mcp.types import Tool, TextContent, ImageContent, EmbeddedResource
from mcp.server.stdio import stdio_server

from .api import PDDLExplorationAPI


class PDDLMCPServer:
    """MCP Server wrapping the PDDL Exploration API"""

    def __init__(self):
        self.server = Server("pddl-engine")
        self.api: PDDLExplorationAPI | None = None
        self.domain_str: str | None = None
        self.problem_str: str | None = None

        # Register handlers
        self.server.list_tools()(self.list_tools)
        self.server.call_tool()(self.call_tool)

    async def list_tools(self) -> list[Tool]:
        """List available PDDL exploration tools"""
        return [
            Tool(
                name="pddl_init",
                description="Initialize a PDDL exploration session with a domain and problem. Must be called first before using other tools.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "domain": {
                            "type": "string",
                            "description": "PDDL domain definition string"
                        },
                        "problem": {
                            "type": "string",
                            "description": "PDDL problem definition string"
                        }
                    },
                    "required": ["domain", "problem"]
                }
            ),
            Tool(
                name="pddl_init_from_files",
                description="Initialize a PDDL exploration session by reading domain and problem from files. Use this instead of pddl_init when the PDDL definitions are available as files, to avoid duplicating large strings in the conversation.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "domain_path": {
                            "type": "string",
                            "description": "Path to the PDDL domain file"
                        },
                        "problem_path": {
                            "type": "string",
                            "description": "Path to the PDDL problem file"
                        }
                    },
                    "required": ["domain_path", "problem_path"]
                }
            ),
            Tool(
                name="pddl_get_available_actions",
                description="Get all actions that can be executed in the current state. Returns action names and arguments.",
                inputSchema={
                    "type": "object",
                    "properties": {},
                    "required": []
                }
            ),
            Tool(
                name="pddl_execute_action",
                description="Execute a PDDL action with given arguments. Returns success status, new state summary, and whether goal is reached.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "action_name": {
                            "type": "string",
                            "description": "Name of the action to execute (e.g., 'move', 'pickup', 'left')"
                        },
                        "args": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Arguments for the action (empty array for parameterless actions)",
                            "default": []
                        }
                    },
                    "required": ["action_name"]
                }
            ),
            Tool(
                name="pddl_get_current_state",
                description="Get the complete current state, including all true predicates and fluents.",
                inputSchema={
                    "type": "object",
                    "properties": {},
                    "required": []
                }
            ),
            Tool(
                name="pddl_is_goal_reached",
                description="Check if the goal state has been reached.",
                inputSchema={
                    "type": "object",
                    "properties": {},
                    "required": []
                }
            ),
            Tool(
                name="pddl_reset",
                description="Reset to the initial state and clear action history. Use this to try a different approach.",
                inputSchema={
                    "type": "object",
                    "properties": {},
                    "required": []
                }
            ),
            Tool(
                name="pddl_get_action_history",
                description="Get the history of all actions taken so far in this session.",
                inputSchema={
                    "type": "object",
                    "properties": {},
                    "required": []
                }
            ),
            Tool(
                name="pddl_get_domain",
                description="Get the PDDL domain string used to initialize this session. Useful for re-reading action schemas, predicates, and types.",
                inputSchema={
                    "type": "object",
                    "properties": {},
                    "required": []
                }
            ),
            Tool(
                name="pddl_get_problem",
                description="Get the PDDL problem string used to initialize this session. Useful for re-reading objects, initial state, and goal conditions.",
                inputSchema={
                    "type": "object",
                    "properties": {},
                    "required": []
                }
            )
        ]

    async def call_tool(self, name: str, arguments: Any) -> list[TextContent]:
        """Handle tool calls"""
        try:
            if name == "pddl_init":
                return await self._handle_init(arguments)
            if name == "pddl_init_from_files":
                return await self._handle_init_from_files(arguments)

            # Check if API is initialized for all other tools
            if self.api is None:
                return [TextContent(
                    type="text",
                    text=json.dumps({
                        "error": True,
                        "message": "PDDL session not initialized. Please call pddl_init first with domain and problem strings."
                    }, indent=2)
                )]

            # Route to appropriate handler
            if name == "pddl_get_available_actions":
                result = self.api.get_available_actions()
            elif name == "pddl_execute_action":
                action_name = arguments.get("action_name")
                args = arguments.get("args", [])
                result = self.api.execute_action(action_name, args)
            elif name == "pddl_get_current_state":
                result = self.api.get_current_state()
            elif name == "pddl_is_goal_reached":
                result = self.api.is_goal_reached()
            elif name == "pddl_reset":
                result = self.api.reset()
            elif name == "pddl_get_action_history":
                result = self.api.get_action_history()
            elif name == "pddl_get_domain":
                result = self.api.get_domain()
            elif name == "pddl_get_problem":
                result = self.api.get_problem()
            else:
                result = {
                    "error": True,
                    "message": f"Unknown tool: {name}"
                }

            return [TextContent(
                type="text",
                text=json.dumps(result, indent=2)
            )]

        except Exception as e:
            return [TextContent(
                type="text",
                text=json.dumps({
                    "error": True,
                    "message": f"Tool execution failed: {str(e)}"
                }, indent=2)
            )]

    def _init_session(self, domain: str, problem: str) -> dict:
        """Shared initialization logic. Returns result dict."""
        self.domain_str = domain
        self.problem_str = problem
        self.api = PDDLExplorationAPI(domain, problem)

        state = self.api.get_current_state()
        available = self.api.get_available_actions()

        return {
            "success": True,
            "message": "PDDL session initialized successfully",
            "initial_state": {
                "predicate_count": state["predicate_count"],
                "goal_reached": state["goal_reached"],
                "available_actions_count": available["count"]
            }
        }

    async def _handle_init(self, arguments: Any) -> list[TextContent]:
        """Initialize the PDDL exploration session from strings"""
        try:
            domain = arguments.get("domain")
            problem = arguments.get("problem")

            if not domain or not problem:
                return [TextContent(
                    type="text",
                    text=json.dumps({
                        "error": True,
                        "message": "Both 'domain' and 'problem' are required"
                    }, indent=2)
                )]

            result = self._init_session(domain, problem)
            return [TextContent(type="text", text=json.dumps(result, indent=2))]

        except Exception as e:
            self.api = None
            return [TextContent(
                type="text",
                text=json.dumps({
                    "error": True,
                    "message": f"Failed to initialize PDDL session: {str(e)}"
                }, indent=2)
            )]

    async def _handle_init_from_files(self, arguments: Any) -> list[TextContent]:
        """Initialize the PDDL exploration session from file paths"""
        try:
            domain_path = arguments.get("domain_path")
            problem_path = arguments.get("problem_path")

            if not domain_path or not problem_path:
                return [TextContent(
                    type="text",
                    text=json.dumps({
                        "error": True,
                        "message": "Both 'domain_path' and 'problem_path' are required"
                    }, indent=2)
                )]

            domain_file = Path(domain_path)
            problem_file = Path(problem_path)

            if not domain_file.is_file():
                return [TextContent(
                    type="text",
                    text=json.dumps({
                        "error": True,
                        "message": f"Domain file not found: {domain_path}"
                    }, indent=2)
                )]

            if not problem_file.is_file():
                return [TextContent(
                    type="text",
                    text=json.dumps({
                        "error": True,
                        "message": f"Problem file not found: {problem_path}"
                    }, indent=2)
                )]

            domain = domain_file.read_text()
            problem = problem_file.read_text()

            result = self._init_session(domain, problem)
            result["domain_path"] = str(domain_file.resolve())
            result["problem_path"] = str(problem_file.resolve())
            return [TextContent(type="text", text=json.dumps(result, indent=2))]

        except Exception as e:
            self.api = None
            return [TextContent(
                type="text",
                text=json.dumps({
                    "error": True,
                    "message": f"Failed to initialize PDDL session from files: {str(e)}"
                }, indent=2)
            )]

    async def run(self):
        """Run the MCP server"""
        async with stdio_server() as (read_stream, write_stream):
            await self.server.run(
                read_stream,
                write_stream,
                self.server.create_initialization_options()
            )


def main():
    """Entry point for the MCP server"""
    server = PDDLMCPServer()
    asyncio.run(server.run())


if __name__ == "__main__":
    main()
