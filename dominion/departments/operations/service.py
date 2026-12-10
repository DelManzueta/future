"""Local operations checks; no network or model access unless explicitly requested."""
import platform
import shutil
import sqlite3
import sys
from pathlib import Path

def doctor(path):
    parent=Path(path).expanduser().resolve().parent
    existing=next(p for p in (parent,*parent.parents) if p.exists())
    return {"python":sys.version.split()[0],"python_supported":sys.version_info>=(3,11),
            "architecture":platform.machine(),"system":platform.system(),"sqlite":sqlite3.sqlite_version,
            "free_disk_bytes":shutil.disk_usage(existing).free,"ollama_binary":shutil.which("ollama"),
            "mode":"paper_only","separate_server_required":False}
