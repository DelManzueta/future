"""Compatibility entry point for existing StarNet MCP configurations."""
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from dominion.integrations.dominion_mcp import main
    main()
