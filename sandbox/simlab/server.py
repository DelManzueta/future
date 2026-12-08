"""Local dashboard; no broker, credentials UI, shell execution or arbitrary URLs."""
from __future__ import annotations
import json
import re
import secrets
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from .common import Invalid,read,write
from .config import ROOT,defaults,validate_config
from .data import generate,validate_dataset
from .engine import prepare,execute
from .export import export_dataset
from .learning import train

def inside(path,base):
    value=(ROOT/path).resolve(); base=Path(base).resolve()
    if not value.is_relative_to(base) or not value.is_file():raise Invalid("Choose an existing sandbox file")
    return value

def build_server(port=8765):
    token=secrets.token_urlsafe(32); lock=threading.Lock(); state={"busy":False,"job":None,"error":None}
    run_pattern=re.compile(r"\d{8}T\d{6}-[0-9a-f]{8}")
    def run_folder(name):
        if not isinstance(name,str) or not run_pattern.fullmatch(name):raise Invalid("Invalid run ID")
        path=(ROOT/"runs"/name).resolve()
        if not path.is_relative_to((ROOT/"runs").resolve()) or not path.is_dir():raise Invalid("Run not found")
        return path
    def background(fn):
        with lock:
            if state["busy"]:raise Invalid("A job is already running")
            state.update(busy=True,error=None)
        def task():
            try:state["job"]=fn()
            except Exception as error:state["error"]=str(error)[:200] if isinstance(error,Invalid) else "Job failed; inspect local inputs and configuration"
            finally:state["busy"]=False
        threading.Thread(target=task,daemon=True).start()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def send(self,value,status=200,mime="application/json"):
            payload=json.dumps(value,allow_nan=False).encode() if mime=="application/json" else value
            self.send_response(status);self.send_header("Content-Type",mime+"; charset=utf-8")
            self.send_header("Content-Length",str(len(payload)));self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'")
            self.end_headers();self.wfile.write(payload)
        def authorized_host(self):
            allowed={f"127.0.0.1:{self.server.server_port}",f"localhost:{self.server.server_port}"}
            return self.headers.get("Host") in allowed
        def do_GET(self):
            if not self.authorized_host():return self.send({"error":"Invalid host"},403)
            path=urlsplit(self.path).path
            try:
                if path in {"/","/app.js","/styles.css"}:
                    file={"/":"index.html","/app.js":"app.js","/styles.css":"styles.css"}[path]
                    mime={"/":"text/html","/app.js":"text/javascript","/styles.css":"text/css"}[path]
                    return self.send((ROOT/"web"/file).read_bytes(),mime=mime)
                if path=="/api/config":
                    datasets=[str(p.relative_to(ROOT)) for p in sorted((ROOT/"data").glob("*.json"))]
                    models=[str(p.relative_to(ROOT)) for p in sorted((ROOT/"models").glob("*.json"))]
                    return self.send({"config":defaults(),"token":token,"datasets":datasets,"models":models,"worker":state})
                if path=="/api/runs":
                    rows=[]
                    for folder in sorted((ROOT/"runs").glob("*"),reverse=True):
                        if not run_pattern.fullmatch(folder.name):continue
                        try:
                            cfg=read(folder/"config.json");status=read(folder/"status.json")
                            result=read(folder/"result.json") if (folder/"result.json").exists() else {}
                            rows.append({"id":folder.name,"label":cfg["label"],"trading_enabled":cfg["trading_enabled"],"status":status,
                                         "metrics":result.get("metrics",{}),"provenance":read(folder/"manifest.json")["data_kind"],
                                         "dataset_sha256":read(folder/"manifest.json")["dataset_sha256"],"trader":cfg["agents"]["trader"]})
                        except (OSError,ValueError,KeyError):continue
                    return self.send({"runs":rows[:150],"worker":state})
                if path.startswith("/api/run/"):
                    folder=run_folder(path.removeprefix("/api/run/"));return self.send(read(folder/"result.json"))
                if path.startswith("/api/pending/"):
                    folder=run_folder(path.removeprefix("/api/pending/"));pending=read(folder/"status.json").get("pending_request")
                    if not pending:raise Invalid("No pending request")
                    return self.send(read(inside(str((folder/pending).relative_to(ROOT)),folder/"agent_io")))
                return self.send({"error":"Not found"},404)
            except (Invalid,OSError,ValueError,KeyError):return self.send({"error":"Resource unavailable"},404)
        def do_POST(self):
            origin=self.headers.get("Origin")
            expected={f"http://127.0.0.1:{self.server.server_port}",f"http://localhost:{self.server.server_port}"}
            if (not self.authorized_host() or self.headers.get("X-Sandbox-Token")!=token
                or (origin is not None and origin not in expected)):
                return self.send({"error":"Local request token required"},403)
            try:
                length=int(self.headers.get("Content-Length","0"))
                if not 0<length<=200000:raise Invalid("Invalid request size")
                value=json.loads(self.rfile.read(length));path=urlsplit(self.path).path
                if path=="/api/run":
                    cfg=validate_config(value)
                    for key,base in [("dataset",ROOT/"data"),("trained_model",ROOT/"models")]:
                        if cfg[key]:cfg[key]=str(inside(cfg[key],base))
                    # Prepare inside the background lock, so only one mutation job runs.
                    def job():
                        folder=prepare(cfg);execute(folder);return {"run_id":folder.name}
                    background(job)
                elif path=="/api/resume":
                    folder=run_folder(value["run_id"])
                    background(lambda:(execute(folder),{"run_id":folder.name})[-1])
                elif path=="/api/generate":
                    cfg=validate_config(value)
                    def job():
                        data=generate(cfg["scenario"],cfg["seed"],cfg["sessions"])
                        path=ROOT/"data"/f"synthetic-{cfg['scenario']}-{cfg['seed']}-{cfg['sessions']}.json"
                        write(path,data);return {"dataset":str(path.relative_to(ROOT))}
                    background(job)
                elif path in {"/api/train","/api/export"}:
                    dataset=inside(value["dataset"],ROOT/"data")
                    def job():
                        data=validate_dataset(read(dataset));name=data["sha256"][:12]
                        if path=="/api/train":
                            output=ROOT/"models"/("direction-"+name+".json")
                            train(data,output);return {"model":str(output.relative_to(ROOT))}
                        output=ROOT/"exports"/name
                        export_dataset(dataset,output);return {"export":str(output.relative_to(ROOT))}
                    background(job)
                else:raise Invalid("Unknown action")
                self.send({"accepted":True},202)
            except (Invalid,ValueError,TypeError,KeyError,OSError) as error:
                self.send({"error":str(error)[:200] if isinstance(error,Invalid) else "Invalid request"},400)
    return ThreadingHTTPServer(("127.0.0.1",port),Handler)

def serve(port=8765,open_browser=True):
    if not 1024<=port<=65535:raise Invalid("Port must be 1024 to 65535")
    server=build_server(port);url=f"http://127.0.0.1:{server.server_port}"
    print(f"Agent Sandbox: {url}\nLocal simulation only. Press Ctrl+C to stop.",flush=True)
    if open_browser:webbrowser.open(url)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
