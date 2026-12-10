"""Read-only research bridge for StarNet using MCP over stdio. Python 3.11+."""
import json
import subprocess
import sys
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = "2024-11-05"
TOOLS = [
    {"name":"dominion_quant_run","description":"Run Dominion's fixed broad-crypto historical Quant and Risk Review. Uses public market data. No orders or credentials.",
     "inputSchema":{"type":"object","properties":{"end_date":{"type":"string","description":"Exclusive UTC end date YYYY-MM-DD"}}}},
    {"name":"dominion_market_brief","description":"Create a dated summary of returns and volatility across Dominion's crypto universe.",
     "inputSchema":{"type":"object","properties":{"as_of":{"type":"string","description":"Completed UTC date YYYY-MM-DD"}}}},
    {"name":"dominion_read_contract","description":"Read the frozen Quant strategy and promotion rules." ,
     "inputSchema":{"type":"object","properties":{}}},
    {"name":"dominion_read_report","description":"Read a recent local Quant report saved by this bridge.",
     "inputSchema":{"type":"object","properties":{"report_id":{"type":"string","description":"Report ID returned by dominion_quant_run"}}}},
]
REPORTS = ROOT / ".dominion-mcp-reports"


def valid_date(value, allow_today=False):
    parsed = date.fromisoformat(value)
    if parsed > datetime.now(timezone.utc).date() or (not allow_today and parsed == datetime.now(timezone.utc).date()):
        raise ValueError("Date must be completed UTC date")
    return parsed.isoformat()


def call_tool(name, args):
    if not isinstance(args,dict):
        raise ValueError("Arguments must be an object")
    if name == "dominion_read_contract":
        return json.loads((ROOT/"contracts"/"quant_contract.json").read_text())
    if name == "dominion_market_brief":
        day=valid_date(args.get("as_of", (datetime.now(timezone.utc).date()-__import__("datetime").timedelta(days=1)).isoformat()))
        result=subprocess.run([sys.executable,"-m","dominion.agents.research","--as-of",day],cwd=ROOT.parent,
                              capture_output=True,text=True,timeout=180,check=True)
        return {"as_of":day,"brief":result.stdout}
    if name == "dominion_quant_run":
        end=valid_date(args.get("end_date",datetime.now(timezone.utc).date().isoformat()),allow_today=True)
        result=subprocess.run([sys.executable,"-m","dominion.quant.quant_team","--end",end],cwd=ROOT.parent,
                              capture_output=True,text=True,timeout=300)
        if result.returncode not in (0,2):
            raise RuntimeError(result.stderr or result.stdout or f"Quant exited {result.returncode}")
        REPORTS.mkdir(exist_ok=True)
        report_id=f"quant-{end}-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
        report=json.loads(result.stdout)
        (REPORTS/f"{report_id}.json").write_text(json.dumps(report,indent=2)+"\n")
        return {"report_id":report_id,"report":report}
    if name == "dominion_read_report":
        report_id=args.get("report_id","")
        if not isinstance(report_id,str) or not report_id.startswith("quant-") or "/" in report_id or "\\" in report_id:
            raise ValueError("Unknown report ID")
        path=REPORTS/f"{report_id}.json"
        if not path.is_file():
            raise ValueError("Report not found")
        return json.loads(path.read_text())
    raise ValueError("Tool not found")


def response(request_id, result=None, error=None):
    packet={"jsonrpc":"2.0","id":request_id}
    if error:
        packet["error"]={"code":-32000,"message":str(error)}
    else:
        packet["result"]=result
    sys.stdout.write(json.dumps(packet,separators=(",",":"))+"\n")
    sys.stdout.flush()


def handle(message):
    request_id=message.get("id")
    method=message.get("method")
    if method=="initialize":
        response(request_id,{"protocolVersion":PROTOCOL,"capabilities":{"tools":{}},
                             "serverInfo":{"name":"dominion-research","version":"0.1.0"}})
    elif method=="notifications/initialized":
        return
    elif method=="ping":
        response(request_id,{})
    elif method=="tools/list":
        response(request_id,{"tools":TOOLS})
    elif method=="tools/call":
        params=message.get("params",{})
        try:
            result=call_tool(params.get("name"),params.get("arguments",{}))
            response(request_id,{"content":[{"type":"text","text":json.dumps(result,indent=2)}],
                                 "structuredContent":result,"isError":False})
        except Exception as exc:
            response(request_id,{"content":[{"type":"text","text":str(exc)}],"isError":True})
    elif request_id is not None:
        response(request_id,error=f"Unsupported method {method}")


def main():
    for line in sys.stdin:
        try:
            message=json.loads(line)
            if isinstance(message,dict):
                handle(message)
        except Exception as exc:
            sys.stderr.write(f"Dominion MCP request failed: {exc}\n")
            sys.stderr.flush()


if __name__=="__main__":
    main()
