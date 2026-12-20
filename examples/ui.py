#!/usr/bin/env python3
"""Serve the animated 100 -> k narrowing UI at http://127.0.0.1:8766"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mcp_tool_router.ui import serve

if __name__ == "__main__":
    serve()
