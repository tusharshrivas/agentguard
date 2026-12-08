"""Governed MCP server over stdio, for Claude Desktop. Needs DATABASE_URL (and optionally COMPANY_DOMAIN) in env or backend/.env."""
import logging
import sys

logging.basicConfig(stream=sys.stderr, level=logging.INFO)  # stdout is reserved for the MCP protocol

from app.mcp_server import build_server  # noqa: E402

if __name__ == "__main__":
    build_server("claude-desktop").run(transport="stdio")
