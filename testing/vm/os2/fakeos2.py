#!/usr/bin/env python3
"""Fake Messages API for the OS/2 guest: the first request of each
conversation gets every tool call at once, the next one "done".  Every
request body is appended to /vm/req.jsonl."""
import http.server, json
CALLS = [
    ("read_file", {"path": "Sub\\in.txt"}),
    ("read_file", {"path": "sub/IN.TXT"}),
    ("write_file", {"path": "out.txt", "content": "a\nb\n"}),
    ("edit_file", {"path": "Sub/in.txt", "old_text": "one\ntwo", "new_text": "1\n2"}),
    ("write_file", {"path": "..\\escape.txt", "content": "x"}),
    ("read_file", {"path": "C:\\CONFIG.SYS"}),
    ("list_dir", {"path": "."}),
    ("run_command", {"command": "echo hello"}),
    ("run_command", {"command": "ver"}),
    ("run_command", {"command": "exit 3"}),
    ("run_command", {"command": "dir /b"}),
]
class H(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"
    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["content-length"])))
        with open("/vm/req.jsonl", "a") as f:
            f.write(json.dumps({"headers": dict(self.headers), "req": req}) + "\n")
        last = req["messages"][-1]["content"]
        one = {"w1": ("write_file", {"path": "w1.txt", "content": "x"}),
               "r1": ("run_command", {"command": "echo hi"}),
               "m1": ("mcp__fake__echo", {"text": "hello over MCP"})}
        if isinstance(last, str) and last in one:
            n, a = one[last]
            rep = {"id": "m1", "stop_reason": "tool_use", "content": [
                {"type": "tool_use", "id": "t0", "name": n, "input": a}]}
        elif isinstance(last, str) and last.startswith("go"):
            rep = {"id": "m1", "stop_reason": "tool_use", "content": [{"type": "text", "text": "Working."}] + [
                {"type": "tool_use", "id": "t%d" % i, "name": n, "input": a} for i, (n, a) in enumerate(CALLS)]}
        else:
            rep = {"id": "m2", "stop_reason": "end_turn", "content": [{"type": "text", "text": "PONG from the fake API"}],
                   "usage": {"input_tokens": 1200, "output_tokens": 9}}
        b = json.dumps(rep).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def log_message(self, *a): pass
http.server.HTTPServer(("0.0.0.0", 8099), H).serve_forever()
