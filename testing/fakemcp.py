"""A small MCP server for looptest.py, on stdio or, with --http PORT, over
streamable HTTP.

Deliberately awkward: prints a non-JSON line, sends a notification and a ping
request before answering, and splits tools/list across two pages.  Over HTTP
it hands out a session id and wants it back, answers with server-sent events
when there is more than the answer to send, and logs what it was sent.
"""
import json, os, sys

out = []        # what to send: stdout, or the HTTP reply being made

def send(obj):
    out.append(obj)

def note(text):
    """For the test that watches a call being cancelled."""
    if os.environ.get("FAKEMCP_LOG"):
        with open(os.environ["FAKEMCP_LOG"], "a") as f:
            f.write(text + "\n")

slow = None
FEATURES = bool(os.environ.get("FAKEMCP_FEATURES"))    # ask gork for its client features
FEATURES_WORK = os.environ.get("FAKEMCP_WORK")         # the workspace to name in a read
CAPS = os.environ.get("FAKEMCP_CAPS", "resources,prompts").split(",")
TOOLS = [
    {"name": "echo", "description": "Echo text back.",
     "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}},
                     "required": ["text"]}},
    {"name": "fail", "description": "Always fails.", "inputSchema": {"type": "object"}},
]

RESOURCES = [
    {"uri": "file:///workspace", "name": "Workspace root",
     "description": "Root directory of the workspace", "mimeType": "inode/directory"},
    {"uri": "file:///workspace/test.txt", "name": "Test file",
     "description": "A test file", "mimeType": "text/plain"},
]

PROMPTS = [
    {"name": "gork.code_review", "description": "Review code changes",
     "arguments": [{"name": "diff", "description": "Unified diff to review", "required": True}]},
    {"name": "gork.summarize", "description": "Summarize a conversation or document",
     "arguments": [{"name": "text", "description": "Text to summarize", "required": True}]},
]

def one_line(text, n=200):
    return " ".join(str(text).split())[:n]


def note_answer(mid, msg):
    """A server may ask the client for things too: gork's files as resources,
    its skills as prompts, and its model through sampling.  Log what came
    back.

    The requests are all sent up front, in the initialize reply: a follow-up
    sent from here would race the end of gork's startup.  gork only answers
    server requests while it waits for a reply of its own, so a request that
    arrives after the last reply of the handshake is never read -- gork exits
    first on a slow host (macOS and Cygwin CI both failed this way)."""
    if "error" in msg:
        note("%s failed: %s" % (mid, one_line(msg["error"].get("message"))))
        return
    r = msg.get("result") or {}
    if mid == "f1":
        rs = r.get("resources") or []
        note("resources %d first %s" % (len(rs), rs[0]["uri"] if rs else "none"))
    elif mid == "f2":
        ps = r.get("prompts") or []
        sk = [p["name"] for p in ps if p.get("name", "").startswith("gork.skill.")]
        note("prompts %d skills %d" % (len(ps), len(sk)))
    elif mid == "f3":
        note("sampling %s" % one_line((r.get("content") or {}).get("text")))
    elif mid == "f4":
        cs = r.get("contents") or []
        note("read %s" % one_line(cs[0].get("text") if cs else "none"))
    elif mid == "f5":
        ms = r.get("messages") or []
        note("promptget %s" % one_line(ms[0]["content"]["text"] if ms else "none"))


def handle(msg):
    """Act on one message; what to send back goes to `out`."""
    global slow
    method, mid = msg.get("method"), msg.get("id")
    if mid is None:                                 # a notification
        if method == "notifications/cancelled":
            note("cancelled %s" % (msg["params"]["requestId"] == slow))
        return
    if method is None:
        note("answer %s" % mid)                     # our ping's answer
        note_answer(mid, msg)
        return
    if method == "initialize":
        send({"jsonrpc": "2.0", "method": "notifications/message",
              "params": {"level": "info", "data": "hello"}})
        send({"jsonrpc": "2.0", "id": "p1", "method": "ping"})
        caps = {"tools": {}}
        if "resources" in CAPS:
            caps["resources"] = {}
        if "prompts" in CAPS:
            caps["prompts"] = {}
        send({"jsonrpc": "2.0", "id": mid, "result": {
            "protocolVersion": msg["params"]["protocolVersion"],
            "capabilities": caps,
            "serverInfo": {"name": "fakemcp", "version": "1"}}})
        if FEATURES:
            send({"jsonrpc": "2.0", "id": "f1", "method": "resources/list"})
            send({"jsonrpc": "2.0", "id": "f2", "method": "prompts/list"})
            send({"jsonrpc": "2.0", "id": "f3", "method": "sampling/createMessage",
                  "params": {"messages": [{"role": "user", "content": {
                                "type": "text", "text": "say hello"}}],
                             "maxTokens": 16}})
            if FEATURES_WORK:
                send({"jsonrpc": "2.0", "id": "f4", "method": "resources/read",
                      "params": {"uri": "file://" + FEATURES_WORK + "/notes.txt"}})
            send({"jsonrpc": "2.0", "id": "f5", "method": "prompts/get",
                  "params": {"name": "gork.skill.demo"}})
    elif method == "tools/list":
        page = 1 if msg.get("params", {}).get("cursor") == "p2" else 0
        result = {"tools": [TOOLS[page]]}
        if page == 0:
            result["nextCursor"] = "p2"
        send({"jsonrpc": "2.0", "id": mid, "result": result})
    elif method == "resources/list":
        send({"jsonrpc": "2.0", "id": mid, "result": {"resources": RESOURCES}})
    elif method == "resources/read":
        uri = msg.get("params", {}).get("uri", "")
        contents = []
        for r in RESOURCES:
            if r["uri"] == uri:
                contents.append({"uri": r["uri"], "mimeType": r["mimeType"],
                                "text": "Fake content for " + r["name"]})
                break
        send({"jsonrpc": "2.0", "id": mid, "result": {"contents": contents}})
    elif method == "prompts/list":
        send({"jsonrpc": "2.0", "id": mid, "result": {"prompts": PROMPTS}})
    elif method == "prompts/get":
        name = msg.get("params", {}).get("name", "")
        args = msg.get("params", {}).get("arguments") or {}
        messages = []
        if name == "gork.code_review":
            text = ("Review the following code changes. Focus on correctness, "
                    "security, performance, and maintainability. Be specific about "
                    "issues found and suggest improvements.\n\n{{diff}}")
        elif name == "gork.summarize":
            text = ("Summarize the following text concisely, preserving key points "
                    "and decisions:\n\n{{text}}")
        else:
            text = None
        if text is not None:
            for k, v in args.items():
                text = text.replace("{{" + str(k) + "}}", str(v))
            messages.append({"role": "user", "content": {"type": "text",
                                                          "text": text}})
        send({"jsonrpc": "2.0", "id": mid, "result": {"messages": messages}})
    elif method == "sampling/createMessage":
        # Echo back a simple response
        send({"jsonrpc": "2.0", "id": mid, "result": {
            "content": {"type": "text", "text": "Sampling response from fakemcp"},
            "model": "fakemcp", "stopReason": "endTurn"}})
    elif method == "tools/call":
        p = msg["params"]
        if p["name"] == "echo" and p["arguments"]["text"] == "slow":
            slow = mid                              # never answered
            note("started")
        elif p["name"] == "echo":
            send({"jsonrpc": "2.0", "id": mid, "result": {"content": [
                {"type": "text", "text": "echo: " + p["arguments"]["text"]},
                {"type": "image", "data": "", "mimeType": "image/png"}]}})
        else:
            send({"jsonrpc": "2.0", "id": mid, "result": {
                "content": [{"type": "text", "text": "it broke"}], "isError": True}})
    else:
        send({"jsonrpc": "2.0", "id": mid,
              "error": {"code": -32601, "message": "no such method"}})


def serve_http(port):
    import http.server, threading, time
    lock = threading.Lock()

    class H(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.0"

        def do_POST(self):
            msg = json.loads(self.rfile.read(int(self.headers["content-length"])))
            sid = self.headers.get("Mcp-Session-Id")
            if msg.get("method") != "initialize":
                if sid != "s-1":
                    note("no session")
                    self.send_response(400)
                    self.end_headers()
                    return
                note("proto %s token %s" % (self.headers.get("MCP-Protocol-Version"),
                                            self.headers.get("X-Token")))
            with lock:
                del out[:]
                handle(msg)
                reply = list(out)
            if msg.get("id") is None or msg.get("method") is None:
                self.send_response(202)             # notification or answer
                self.end_headers()
                return
            if not reply:                           # the slow one: hold on
                time.sleep(30)
                return
            self.send_response(200)
            if msg.get("method") == "initialize":
                self.send_header("Mcp-Session-Id", "s-1")
            if len(reply) > 1:
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                for m in reply:
                    self.wfile.write(b"event: message\r\ndata: %s\r\n\r\n"
                                     % json.dumps(m).encode())
            else:
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(reply[0]).encode())

        def do_DELETE(self):
            note("deleted %s" % self.headers.get("Mcp-Session-Id"))
            self.send_response(200)
            self.end_headers()

        def log_message(self, *a):
            pass

    class Server(http.server.ThreadingHTTPServer):
        def server_bind(self):
            # HTTPServer's own looks the host name up first, between bind
            # and listen; on macOS that can take seconds, and a connection
            # meanwhile hangs instead of being refused.
            import socketserver
            socketserver.TCPServer.server_bind(self)
            self.server_name, self.server_port = "127.0.0.1", port

    Server(("127.0.0.1", port), H).serve_forever()


if len(sys.argv) > 2 and sys.argv[1] == "--http":
    serve_http(int(sys.argv[2]))
    sys.exit(0)

print("fakemcp starting up (not JSON)", flush=True)
for line in sys.stdin:
    del out[:]
    handle(json.loads(line))
    for m in out:
        sys.stdout.write(json.dumps(m) + "\n")
    sys.stdout.flush()
