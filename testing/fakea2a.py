"""Checks for the A2A front end: gork as a remote agent server.

Usage:  python3 testing/fakea2a.py ./gork
Exits 0 only if every check passes.  Fails loudly on anything else.

gork --a2a PORT serves HTTP+JSON-RPC on that port, publishing an Agent Card
at /.well-known/agent-card.json and handling message/send, tasks/get,
tasks/cancel.  This script drives the whole path against a fake Messages API.

    agent card -> message/send -> task completes -> tasks/get -> tasks/cancel
"""
import json, os, subprocess, sys, tempfile, time, threading
import http.server, socketserver

BINARY = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "./gork")


def ok(what):
    print("ok: " + what)


def fail(what):
    raise AssertionError(what)


# ------------------------------------------------------------------ fake API

class Turn:
    """One scripted answer from the fake Messages API."""

    def __init__(self, body, delay=0.0):
        self.body, self.delay = body, delay


class FakeAPI:
    """A Messages API that answers from a list, and records the requests."""

    def __init__(self, port):
        self.port, self.turns, self.seen = port, [], []
        outer = self

        class H(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.0"

            def do_POST(self):
                n = int(self.headers.get("content-length", "0"))
                try:
                    req = json.loads(self.rfile.read(n))
                except ValueError:
                    req = None
                outer.seen.append(req)
                turn = outer.turns[len(outer.seen) - 1] \
                    if len(outer.seen) <= len(outer.turns) else None
                if turn is None:
                    fail("the fake API has no answer for request %d"
                         % len(outer.seen))
                if turn.delay:
                    time.sleep(turn.delay)
                body = json.dumps(turn.body).encode()
                try:
                    self.send_response(200)
                    self.send_header("content-type", "application/json")
                    self.send_header("content-length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError):
                    pass            # gork stopped waiting: the cancel check

            def log_message(self, *a):
                pass

        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), H)
        self.srv.daemon_threads = True
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def add(self, *turns):
        self.turns.extend(turns)


def answer(text):
    return Turn({"id": "msg_1", "stop_reason": "end_turn", "content": [
        {"type": "text", "text": text}]})


def tool_use(tool_id, name, inp):
    return Turn({"id": "msg_t", "stop_reason": "tool_use", "content": [
        {"type": "tool_use", "id": tool_id, "name": name, "input": inp}]})


# ------------------------------------------------------------------ A2A client

class A2AClient:
    """HTTP client for gork --a2a."""

    def __init__(self, base_url, bearer=None):
        self.base = base_url.rstrip("/")
        self.bearer = bearer
        self.id = 0

    def _post(self, path, body, expect_code=200):
        import urllib.request
        url = self.base + path
        data = json.dumps(body).encode()
        req = urllib.request.Request(url, data=data, method="POST")
        req.add_header("Content-Type", "application/json")
        req.add_header("A2A-Version", "1.0")
        if self.bearer:
            req.add_header("Authorization", "Bearer " + self.bearer)
        with urllib.request.urlopen(req, timeout=10) as resp:
            assert resp.status == expect_code, (resp.status, body)
            return json.loads(resp.read().decode())

    def get(self, path, expect_code=200):
        import urllib.request
        url = self.base + path
        req = urllib.request.Request(url, method="GET")
        req.add_header("A2A-Version", "1.0")
        if self.bearer:
            req.add_header("Authorization", "Bearer " + self.bearer)
        with urllib.request.urlopen(req, timeout=10) as resp:
            assert resp.status == expect_code, resp.status
            return json.loads(resp.read().decode())

    def rpc(self, method, params=None):
        self.id += 1
        return self._post("/", {"jsonrpc": "2.0", "id": self.id, "method": method, "params": params or {}})

    def card(self):
        return self.get("/.well-known/agent-card.json")

    def send(self, message, task_id=None, context_id=None):
        # taskId and contextId belong inside the message object (A2A 1.0,
        # Message.taskId); put at the top level they were ignored, and every
        # send started a fresh task.
        msg = dict(message)
        if task_id:
            msg["taskId"] = task_id
        if context_id:
            msg["contextId"] = context_id
        return self.rpc("message/send", {"message": msg})

    def stream(self, message, timeout=20):
        """message/stream: returns (content-type, raw body, parsed events)."""
        import urllib.request
        body = {"jsonrpc": "2.0", "id": 99, "method": "message/stream",
                "params": {"message": message}}
        req = urllib.request.Request(self.base + "/", method="POST",
                                     data=json.dumps(body).encode())
        req.add_header("Content-Type", "application/json")
        req.add_header("A2A-Version", "1.0")
        if self.bearer:
            req.add_header("Authorization", "Bearer " + self.bearer)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            ctype = resp.headers.get("Content-Type", "")
            raw = resp.read().decode(errors="replace")
        events = []
        for line in raw.splitlines():
            if line.startswith("data: "):
                payload = line[6:]
                events.append(payload if payload == "[DONE]" else json.loads(payload))
        return ctype, raw, events

    def get_task(self, task_id):
        return self.rpc("tasks/get", {"id": task_id})

    def cancel(self, task_id):
        return self.rpc("tasks/cancel", {"id": task_id})


# ------------------------------------------------------------------- checks

def check_agent_card(base, bearer, port):
    """Agent Card at /.well-known/agent-card.json has the right shape."""
    c = A2AClient(base, bearer)
    card = c.card()
    assert card["name"] == "gork", card
    assert "version" in card, card
    assert card["capabilities"]["streaming"] is True, card
    assert card["capabilities"]["pushNotifications"] is True, card
    assert card["securitySchemes"]["bearer"]["type"] == "http", card
    assert card["supportedInterfaces"] == ["jsonrpc"], card
    ok("agent card has name, version, skills, capabilities, security, interfaces")


def check_message_send(base, bearer, api, tmp):
    """message/send creates a task, runs it, returns Task with artifact."""
    c = A2AClient(base, bearer)
    api.add(answer("hello from A2A"))

    r = c.send({"role": "user", "parts": [{"type": "text", "text": "hi"}]})
    task = r["result"]
    tid = task["id"]
    assert task["contextId"], task
    assert task["status"] == "completed", task
    assert task["artifacts"], task
    art = task["artifacts"][0]
    assert art["parts"][0]["type"] == "text", art
    assert "hello from A2A" in art["parts"][0]["text"], art
    ok("message/send creates task, runs it, returns Task with artifact")
    return tid


def check_tasks_get(base, bearer, task_id):
    """tasks/get returns the same task with artifact."""
    c = A2AClient(base, bearer)
    r = c.get_task(task_id)
    task = r["result"]
    assert task["id"] == task_id, task
    assert task["status"] == "completed", task
    assert task["artifacts"], task
    ok("tasks/get returns the task with artifact")


def check_tasks_cancel(base, bearer, api):
    """tasks/cancel marks a task canceled."""
    c = A2AClient(base, bearer)
    api.add(answer("too late"))

    r = c.send({"role": "user", "parts": [{"type": "text", "text": "slow"}]})
    tid = r["result"]["id"]
    time.sleep(0.2)

    r = c.cancel(tid)
    assert r["result"]["status"] == "canceled", r
    ok("tasks/cancel marks the task canceled")


def check_auth_required(base, port):
    """Without bearer token, non-card endpoints return 401."""
    c = A2AClient(f"http://127.0.0.1:{port}")  # no bearer
    import urllib.request
    url = f"http://127.0.0.1:{port}/"
    data = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "message/send",
                       "params": {"message": {"role": "user",
                       "parts": [{"type": "text", "text": "x"}]}}}).encode()
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("A2A-Version", "1.0")
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            fail("expected 401, got %d" % resp.status)
    except urllib.error.HTTPError as e:
        assert e.code == 401, (e.code, e.read())
    ok("auth required: non-card endpoints return 401 without bearer")


def check_no_trust_declines(base, bearer, api, tmp):
    """No --trust: a tool call that would ask is declined, not approved."""
    c = A2AClient(base, bearer)
    path = os.path.join(tmp, "denied.txt")
    api.add(tool_use("toolu_d", "write_file",
                     {"path": path, "content": "no\n"}),
            answer("the write was declined"))

    r = c.send({"role": "user", "parts": [{"type": "text", "text": "write it"}]})
    task = r["result"]
    assert task["status"] == "completed", task
    assert not os.path.exists(path), "the write ran without --trust"
    ok("without --trust a write is declined")


def check_trust_mode(base, bearer, api, tmp):
    """--a2a --trust approves the tool calls that would otherwise ask."""
    c = A2AClient(base, bearer)
    path = os.path.join(tmp, "trusted.txt")
    api.add(tool_use("toolu_t", "write_file",
                     {"path": path, "content": "trusted\n"}),
            answer("wrote it"))

    r = c.send({"role": "user", "parts": [{"type": "text", "text": "write it"}]})
    task = r["result"]
    assert task["status"] == "completed", task
    assert task["artifacts"], task
    assert os.path.exists(path), "trust mode did not auto-approve write"
    with open(path) as f:
        assert f.read() == "trusted\n", f.read()
    ok("trust mode: tool call auto-approved, file written")


# ------------------------------------------------------------------ webhook

class Webhook:
    """A local HTTP endpoint that keeps every request a push delivers to it."""

    def __init__(self):
        outer = self
        self.seen = []

        class H(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.0"

            def do_POST(self):
                n = int(self.headers.get("content-length", "0"))
                outer.seen.append({"path": self.path,
                                   "auth": self.headers.get("authorization"),
                                   "body": self.rfile.read(n)})
                self.send_response(204)
                self.send_header("content-length", "0")
                self.end_headers()

            def log_message(self, *a):
                pass

        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.srv.daemon_threads = True
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def url(self, path="/hook"):
        return "http://127.0.0.1:%d%s" % (self.port, path)

    def wait_for(self, count, seconds=10.0):
        """Wait until `count` notifications have arrived, or give up."""
        deadline = time.time() + seconds
        while time.time() < deadline:
            if len(self.seen) >= count:
                return list(self.seen)
            time.sleep(0.05)
        fail("%d push notifications arrived, wanted %d"
             % (len(self.seen), count))

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


def check_message_stream(base, bearer, api):
    """message/stream answers as an event stream and carries the artifact."""
    c = A2AClient(base, bearer)
    # Long enough that a chunk built in a small buffer would be cut in half.
    text = "streamed answer: " + "x" * 120
    api.add(answer(text))

    ctype, raw, events = c.stream(
        {"role": "user", "parts": [{"type": "text", "text": "hi"}]})

    assert ctype.startswith("text/event-stream"), ctype
    assert events, "no SSE events: %r" % raw[:300]
    assert events[-1] == "[DONE]", events[-1]
    chunks = events[:-1]

    statuses = [c_["result"]["status"] for c_ in chunks if "result" in c_]
    assert "working" in statuses, statuses
    assert "completed" in statuses, statuses

    final = [c_ for c_ in chunks if "result" in c_][-1]["result"]
    assert final["artifacts"], final
    got = final["artifacts"][0]["parts"][0]["text"]
    assert got == text, (len(got), len(text), got)
    ok("message/stream: SSE events, working -> completed, artifact intact")


def check_push_notification(base, bearer, api):
    """A webhook registered with pushNotificationConfig gets every status."""
    hook = Webhook()
    try:
        c = A2AClient(base, bearer)
        api.add(answer("hello from A2A"))
        task = c.send({"role": "user",
                       "parts": [{"type": "text", "text": "first"}]})["result"]
        tid = task["id"]

        r = c.rpc("tasks/pushNotificationConfig/set",
                  {"id": tid, "pushNotificationConfig":
                   {"url": hook.url(), "secret": "s3cret"}})
        assert r["result"]["id"] == tid, r

        r = c.rpc("tasks/pushNotificationConfig/get", {"id": tid})
        cfg = r["result"]["pushNotificationConfig"]
        assert cfg["url"] == hook.url(), cfg
        assert cfg["secret"] == "s3cret", cfg
        ok("pushNotificationConfig: set and get round trip")

        # A second message on the same task must notify the webhook, and the
        # URL must survive being used: it used to be chopped up by the first
        # delivery, so the second one went to the wrong host and port.
        api.add(answer("second answer"))
        c.send({"role": "user", "parts": [{"type": "text", "text": "again"}]},
               task_id=tid)

        seen = hook.wait_for(2)
        bodies = [json.loads(s["body"]) for s in seen]
        assert all(b["taskId"] == tid for b in bodies), bodies
        assert bodies[-1]["status"] == "completed", bodies
        assert bodies[-1]["artifacts"][0]["parts"][0]["text"] == "second answer", bodies
        assert seen[-1]["auth"] == "Bearer s3cret", seen[-1]["auth"]
        assert seen[-1]["path"] == "/hook", seen[-1]["path"]
        ok("push: webhook got both statuses, with the secret and the path")
    finally:
        hook.close()


def main():
    out = subprocess.run([BINARY, "--version"], capture_output=True, text=True)
    if out.returncode != 0:
        fail("this is not a gork binary: %r" % out)

    # Test without trust mode first
    tmp = tempfile.mkdtemp(prefix="fakea2a.")
    api_port = 8211
    a2a_port = 8212
    api = FakeAPI(api_port)

    conf = os.path.join(tmp, "k.conf")
    with open(conf, "w") as f:
        f.write("relay = 127.0.0.1:%d\napi_key = sk-test\nmodel = claude-opus-5\n"
                "a2a_token = test-token\n" % api_port)
    os.chmod(conf, 0o600)

    proc = None
    try:
        env = dict(os.environ, HOME=tmp, GORK_CONFIG=conf, TERM="dumb")
        for k in ("GORK_ALLOW_RUN", "AGENT_MODEL", "AGENT_PATH"):
            env.pop(k, None)
        proc = subprocess.Popen([BINARY, "--a2a", str(a2a_port)], cwd=tmp, env=env,
                                 stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL)

        # wait for server
        time.sleep(2)

        base = f"http://127.0.0.1:{a2a_port}"
        bearer = "test-token"

        check_agent_card(base, bearer, a2a_port)
        tid = check_message_send(base, bearer, api, tmp)
        check_tasks_get(base, bearer, tid)
        check_no_trust_declines(base, bearer, api, tmp)
        check_message_stream(base, bearer, api)
        check_push_notification(base, bearer, api)
        check_tasks_cancel(base, bearer, api)
        check_auth_required(base, a2a_port)

    finally:
        if proc and proc.poll() is None:
            proc.kill()
            proc.wait()
        api.srv.shutdown()
        api.srv.server_close()
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)

    # Test with trust mode
    tmp2 = tempfile.mkdtemp(prefix="fakea2a-trust.")
    api_port2 = 8213
    a2a_port2 = 8214
    api2 = FakeAPI(api_port2)

    conf2 = os.path.join(tmp2, "k.conf")
    with open(conf2, "w") as f:
        f.write("relay = 127.0.0.1:%d\napi_key = sk-test\nmodel = claude-opus-5\n"
                "a2a_token = test-token\n" % api_port2)
    os.chmod(conf2, 0o600)

    proc2 = None
    try:
        env = dict(os.environ, HOME=tmp2, GORK_CONFIG=conf2, TERM="dumb")
        for k in ("GORK_ALLOW_RUN", "AGENT_MODEL", "AGENT_PATH"):
            env.pop(k, None)
        proc2 = subprocess.Popen([BINARY, "--a2a", "--trust", str(a2a_port2)],
                                  cwd=tmp2, env=env,
                                  stdin=subprocess.DEVNULL,
                                  stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL)

        time.sleep(2)

        base2 = f"http://127.0.0.1:{a2a_port2}"
        bearer2 = "test-token"

        check_trust_mode(base2, bearer2, api2, tmp2)

    finally:
        if proc2 and proc2.poll() is None:
            proc2.kill()
            proc2.wait()
        api2.srv.shutdown()
        api2.srv.server_close()
        import shutil
        shutil.rmtree(tmp2, ignore_errors=True)

    print("all checks passed")


if __name__ == "__main__":
    main()