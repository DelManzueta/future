# Connect Dominion to StarNet

Dominion exposes a small local MCP server over standard input and output. StarNet can launch it as an external MCP connector. It requires Python 3.11+, the Dominion checkout, and public market-data access for research runs. It has no exchange keys and no order-placement tools.

## Start StarNet with the connector

Use the MCP connector settings available in your StarNet build and add a local stdio server. Configure the command as the full path to your Python executable and pass the full path to `dominion_mcp.py` as its argument.

Windows example:

```json
{
  "mcpServers": {
    "dominion": {
      "command": "C:\\Users\\YOUR_NAME\\AppData\\Local\\Programs\\Python\\Python311\\python.exe",
      "args": ["C:\\Users\\YOUR_NAME\\Documents\\GitHub\\future\\dominion\\dominion_mcp.py"]
    }
  }
}
```

Use the actual paths on your machine. Keep the server local to your StarNet installation. Restart the MCP connection after saving it.

## Tools exposed to StarNet agents

- `dominion_read_contract` returns the strategy universe, assumptions, and promotion rules.
- `dominion_market_brief` downloads or reads cached public data and returns a dated market brief.
- `dominion_quant_run` runs the fixed historical Quant and Risk Review, then saves the structured report locally.
- `dominion_read_report` reads a report by the ID returned from the Quant run.

The Quant run may take several minutes on first use while it downloads daily data. It has a five-minute process limit. Reports are stored in the untracked `.dominion-mcp-reports` directory next to the script. The MCP server writes protocol messages only to stdout and diagnostics to stderr.

## Connection check

With StarNet connected, ask its agent to call `dominion_read_contract`, then `dominion_quant_run`. Check the returned report ID and status. If market data is unavailable, the run returns an error and the agent should report it without inventing results.

This bridge runs research scripts only. It cannot execute trades, connect to private exchange APIs, or alter the Quant contract.
