"""Local web panel (stdlib only), bound to 127.0.0.1. Task flow, agent traces, approvals, cost."""
from __future__ import annotations

import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .config import ROOT
from .tools.ledger import budget_snapshot

UI = ROOT / "ui" / "index.html"


def make_handler(office):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):  # quiet
            pass

        def _send(self, code: int, body, ctype="application/json"):
            data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False, default=str).encode()
            self.send_response(code)
            self.send_header("Content-Type", f"{ctype}; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            m, path = office.memory, self.path.split("?")[0]
            if path in ("/", "/index.html"):
                return self._send(200, UI.read_bytes(), "text/html")
            if path == "/api/agents":
                status = {r["agent"]: r for r in office.model_status()}
                return self._send(200, [{"name": a.name, "title": a.title, "department": a.department,
                                         "model": a.model, "active": status[a.name]["active"], "enabled": a.enabled,
                                         "reports_to": a.reports_to, "role": a.role}
                                        for a in office.cfg.agents.values()])
            if path == "/api/tasks":
                return self._send(200, m.tasks(40))
            if mt := re.fullmatch(r"/api/task/(\d+)", path):
                return self._send(200, {"task": m.task(int(mt[1])), "steps": m.steps(int(mt[1]))})
            if path == "/api/approvals":
                return self._send(200, m.approvals("pending"))
            if path == "/api/budget":
                snap = budget_snapshot(m, office.cfg)
                snap["by_agent"] = m.spend_by("agent")
                snap["by_model"] = m.spend_by("model")
                return self._send(200, snap)
            if path == "/api/reports":
                return self._send(200, m.reports(20))
            return self._send(404, {"error": "not found"})

        def do_POST(self):
            # Only same-origin requests from the panel (blocks drive-by POSTs from other sites).
            origin = self.headers.get("Origin", "")
            if origin and not re.match(r"^http://(localhost|127\.0\.0\.1)(:\d+)?$", origin):
                return self._send(403, {"error": "forbidden origin"})
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(length) or b"{}") if length else {}
            path = self.path.split("?")[0]
            if path == "/api/ask":
                text = (body.get("text") or "").strip()
                if not text:
                    return self._send(400, {"error": "empty task"})
                ans = office.ask(text, source="panel")
                return self._send(200, {"task_id": ans.task_id, "status": ans.status, "text": ans.text,
                                        "agents": ans.agents})
            if mt := re.fullmatch(r"/api/(approve|reject)/(\d+)", path):
                fn = office.approve if mt[1] == "approve" else office.reject
                return self._send(200, {"result": fn(int(mt[2]))})
            return self._send(404, {"error": "not found"})
    return H


def serve(office, port: int = 8765, scheduler: bool = True) -> None:
    if scheduler:
        from .scheduler import start_background
        start_background(office)
    host = os.environ.get("OFFICE_HOST", "127.0.0.1")  # Docker sets 0.0.0.0; compose publishes on 127.0.0.1 only
    httpd = ThreadingHTTPServer((host, port), make_handler(office))
    print(f"Agent Office panel → http://localhost:{port}  (scheduler {'on' if scheduler else 'off'}, Ctrl+C to stop)")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
