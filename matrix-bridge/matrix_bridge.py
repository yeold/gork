#!/usr/bin/env python3
"""
Matrix Bridge for gork A2A.

Bridges Matrix rooms to gork's A2A HTTP endpoint (--a2a PORT).

Usage:
    python3 matrix_bridge.py --config config.json

Config example:
{
    "homeserver": "https://matrix.example.com",
    "user_id": "@gork-bot:example.com",
    "access_token": "syt_...",
    "a2a_base": "http://127.0.0.1:8445",
    "a2a_bearer": "test-token",
    "allowed_users": ["@user:example.com"],
    "sync_timeout_ms": 30000
}
"""
import json
import os
import sys
import time
import threading
import logging
import uuid
import urllib.parse
import mimetypes
from pathlib import Path
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from enum import Enum

try:
    import requests
except ImportError:
    print("ERROR: requests library required. Install: pip install requests", file=sys.stderr)
    sys.exit(1)

try:
    from requests_toolbelt.multipart.encoder import MultipartEncoder
    HAS_MULTIPART = True
except ImportError:
    HAS_MULTIPART = False
    MultipartEncoder = None

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s"
)
log = logging.getLogger("matrix-bridge")


class Config:
    def __init__(self, path: str):
        with open(path) as f:
            data = json.load(f)
        self.homeserver = data["homeserver"].rstrip("/")
        self.user_id = data["user_id"]
        self.access_token = data["access_token"]
        self.a2a_base = data["a2a_base"].rstrip("/")
        self.a2a_bearer = data.get("a2a_bearer")
        self.allowed_users = set(data.get("allowed_users", []))
        self.sync_timeout_ms = data.get("sync_timeout_ms", 30000)
        self.device_id = data.get("device_id", "GORKBRIDGE")
        self.store_path = Path(data.get("store_path", "bridge_store"))
        self.media_path = self.store_path / "media"
        self.push_webhook = data.get("push_webhook")  # optional: {url, secret}

        self.store_path.mkdir(parents=True, exist_ok=True)
        self.media_path.mkdir(parents=True, exist_ok=True)
        self.next_batch_file = self.store_path / "next_batch.txt"
        self.user_tokens_file = self.store_path / "user_tokens.json"
        self.pending_approvals_file = self.store_path / "pending_approvals.json"

    def load_next_batch(self) -> Optional[str]:
        if self.next_batch_file.exists():
            return self.next_batch_file.read_text().strip()
        return None

    def save_next_batch(self, token: str):
        self.next_batch_file.write_text(token)

    def load_user_tokens(self) -> Dict[str, str]:
        if self.user_tokens_file.exists():
            return json.loads(self.user_tokens_file.read_text())
        return {}

    def save_user_tokens(self, tokens: Dict[str, str]):
        self.user_tokens_file.write_text(json.dumps(tokens))

    def load_pending_approvals(self) -> Dict:
        if self.pending_approvals_file.exists():
            return json.loads(self.pending_approvals_file.read_text())
        return {}

    def save_pending_approvals(self, approvals: Dict):
        self.pending_approvals_file.write_text(json.dumps(approvals))


class A2AClient:
    def __init__(self, base_url: str, bearer: Optional[str]):
        self.base = base_url.rstrip("/")
        self.bearer = bearer
        self.session = requests.Session()
        self.session.headers.update({
            "Content-Type": "application/json",
            "A2A-Version": "1.0",
        })
        if self.bearer:
            self.session.headers["Authorization"] = f"Bearer {self.bearer}"

    def send(self, message: Dict, task_id: Optional[str] = None, context_id: Optional[str] = None) -> Dict:
        payload = {"jsonrpc": "2.0", "id": str(uuid.uuid4()), "method": "message/send", "params": {"message": message}}
        if task_id:
            payload["params"]["taskId"] = task_id
        if context_id:
            payload["params"]["contextId"] = context_id
        r = self.session.post(f"{self.base}/", json=payload, timeout=60)
        r.raise_for_status()
        return r.json()

    def send_stream(self, message: Dict, task_id: Optional[str] = None, context_id: Optional[str] = None,
                    on_chunk: Optional[Callable[[str], None]] = None) -> Dict:
        """Send message/stream (SSE) and call on_chunk for each chunk."""
        payload = {"jsonrpc": "2.0", "id": str(uuid.uuid4()), "method": "message/stream", "params": {"message": message}}
        if task_id:
            payload["params"]["taskId"] = task_id
        if context_id:
            payload["params"]["contextId"] = context_id
        headers = dict(self.session.headers)
        headers["Accept"] = "text/event-stream"
        r = self.session.post(f"{self.base}/", json=payload, headers=headers, stream=True, timeout=300)
        r.raise_for_status()
        final_result = {}
        for line in r.iter_lines(decode_unicode=True):
            if not line:
                continue
            if line.startswith("data: "):
                data = line[6:]
                if data == "[DONE]":
                    break
                try:
                    chunk = json.loads(data)
                    if "result" in chunk:
                        final_result = chunk
                    if on_chunk:
                        on_chunk(data)
                except json.JSONDecodeError:
                    pass
        return final_result

    def get_task(self, task_id: str) -> Dict:
        payload = {"jsonrpc": "2.0", "id": str(uuid.uuid4()), "method": "tasks/get", "params": {"id": task_id}}
        r = self.session.post(f"{self.base}/", json=payload, timeout=60)
        r.raise_for_status()
        return r.json()

    def cancel(self, task_id: str) -> Dict:
        payload = {"jsonrpc": "2.0", "id": str(uuid.uuid4()), "method": "tasks/cancel", "params": {"id": task_id}}
        r = self.session.post(f"{self.base}/", json=payload, timeout=60)
        r.raise_for_status()
        return r.json()

    def set_push_notification(self, task_id: str, webhook_url: str, secret: str = "") -> Dict:
        payload = {
            "jsonrpc": "2.0", "id": str(uuid.uuid4()),
            "method": "tasks/pushNotificationConfig/set",
            "params": {"id": task_id, "pushNotificationConfig": {"url": webhook_url, "secret": secret}}
        }
        r = self.session.post(f"{self.base}/", json=payload, timeout=30)
        r.raise_for_status()
        return r.json()


class MatrixClient:
    def __init__(self, config: Config):
        self.config = config
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {config.access_token}",
            "Content-Type": "application/json",
        })

    def _url(self, path: str) -> str:
        return f"{self.config.homeserver}{path}"

    def sync(self, since: Optional[str] = None) -> Dict:
        params = {"timeout": self.config.sync_timeout_ms}
        if since:
            params["since"] = since
        r = self.session.get(self._url("/_matrix/client/v3/sync"), params=params, timeout=(10, self.config.sync_timeout_ms / 1000 + 10))
        r.raise_for_status()
        return r.json()

    def send_message(self, room_id: str, body: str, msgtype: str = "m.text", format_: str = None, formatted_body: str = None) -> Dict:
        txn_id = str(uuid.uuid4())
        url = self._url(f"/_matrix/client/v3/rooms/{urllib.parse.quote(room_id)}/send/m.room.message/{txn_id}")
        payload = {"msgtype": msgtype, "body": body}
        if format_ and formatted_body:
            payload["format"] = format_
            payload["formatted_body"] = formatted_body
        r = self.session.put(url, json=payload, timeout=30)
        r.raise_for_status()
        return r.json()

    def send_html(self, room_id: str, body: str, html: str) -> Dict:
        return self.send_message(room_id, body, "m.text", "org.matrix.custom.html", html)

    def join_room(self, room_id: str) -> Dict:
        url = self._url(f"/_matrix/client/v3/join/{urllib.parse.quote(room_id)}")
        r = self.session.post(url, timeout=30)
        r.raise_for_status()
        return r.json()

    def get_room_state(self, room_id: str) -> Dict:
        url = self._url(f"/_matrix/client/v3/rooms/{urllib.parse.quote(room_id)}/state")
        r = self.session.get(url, timeout=30)
        r.raise_for_status()
        return r.json()

    def get_members(self, room_id: str) -> List[Dict]:
        url = self._url(f"/_matrix/client/v3/rooms/{urllib.parse.quote(room_id)}/members")
        r = self.session.get(url, timeout=30)
        r.raise_for_status()
        return r.json().get("chunk", [])

    def resolve_room_id(self, room_id_or_alias: str) -> str:
        if room_id_or_alias.startswith("!"):
            return room_id_or_alias
        if room_id_or_alias.startswith("#"):
            url = self._url(f"/_matrix/client/v3/resolve/{urllib.parse.quote(room_id_or_alias)}")
            r = self.session.get(url, timeout=30)
            r.raise_for_status()
            return r.json()["room_id"]
        raise ValueError(f"Invalid room identifier: {room_id_or_alias}")

    def download_media(self, mxc_url: str) -> bytes:
        """Download media from Matrix content repository."""
        if not mxc_url.startswith("mxc://"):
            raise ValueError(f"Invalid MXC URL: {mxc_url}")
        server_path = mxc_url[6:]
        url = self._url(f"/_matrix/media/v3/download/{server_path}")
        r = self.session.get(url, timeout=60)
        r.raise_for_status()
        return r.content

    def upload_media(self, data: bytes, filename: str = "upload", content_type: str = None) -> str:
        """Upload media to Matrix content repository, returns MXC URL."""
        if not content_type:
            content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        url = self._url("/_matrix/media/v3/upload")
        params = {"filename": filename}
        headers = {"Content-Type": content_type}
        r = self.session.post(url, params=params, data=data, headers=headers, timeout=60)
        r.raise_for_status()
        return f"mxc://{r.json()['content_uri'].split('mxc://')[-1]}"


class ApprovalState(Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"


@dataclass
class PendingApproval:
    task_id: str
    room_id: str
    user_id: str
    message: str
    created_at: float
    expires_at: float
    state: ApprovalState = ApprovalState.PENDING
    approval_data: Dict = field(default_factory=dict)

    def to_dict(self) -> Dict:
        return {
            "task_id": self.task_id,
            "room_id": self.room_id,
            "user_id": self.user_id,
            "message": self.message,
            "created_at": self.created_at,
            "expires_at": self.expires_at,
            "state": self.state.value,
            "approval_data": self.approval_data,
        }

    @classmethod
    def from_dict(cls, data: Dict) -> "PendingApproval":
        return cls(
            task_id=data["task_id"],
            room_id=data["room_id"],
            user_id=data["user_id"],
            message=data["message"],
            created_at=data["created_at"],
            expires_at=data["expires_at"],
            state=ApprovalState(data["state"]),
            approval_data=data.get("approval_data", {}),
        )


class Bridge:
    def __init__(self, config: Config):
        self.config = config
        self.matrix = MatrixClient(config)
        self.a2a = A2AClient(config.a2a_base, config.a2a_bearer)
        self.user_tokens = config.load_user_tokens()
        self.next_batch = config.load_next_batch()
        self.running = False
        self.context_by_room: Dict[str, str] = {}
        self.pending_approvals: Dict[str, PendingApproval] = {}  # task_id -> approval
        self._load_pending_approvals()

        # Register push webhook if configured
        if config.push_webhook:
            self._setup_push_webhook(config.push_webhook)

    def _load_pending_approvals(self):
        data = self.config.load_pending_approvals()
        for task_id, approval_data in data.items():
            approval = PendingApproval.from_dict(approval_data)
            if approval.state == ApprovalState.PENDING and approval.expires_at > time.time():
                self.pending_approvals[task_id] = approval
            else:
                log.info(f"Skipping expired/non-pending approval for task {task_id}")

    def _save_pending_approvals(self):
        self.config.save_pending_approvals({tid: a.to_dict() for tid, a in self.pending_approvals.items()})

    def _setup_push_webhook(self, webhook_config: Dict):
        """Set up a simple HTTP server for push notifications."""
        from http.server import HTTPServer, BaseHTTPRequestHandler
        import json

        url = webhook_config.get("url", "http://localhost:8446/push")
        secret = webhook_config.get("secret", "")

        class PushHandler(BaseHTTPRequestHandler):
            def do_POST(self):
                content_length = int(self.headers.get("Content-Length", 0))
                body = self.rfile.read(content_length).decode()
                try:
                    data = json.loads(body)
                    task_id = data.get("task_id") or data.get("id")
                    if task_id and task_id in self.server.bridge.pending_approvals:
                        self.server.bridge.handle_push_notification(task_id, data)
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(b"OK")
                except Exception as e:
                    log.error(f"Push notification error: {e}")
                    self.send_response(500)
                    self.end_headers()

            def log_message(self, format, *args):
                pass

        # Extract port from URL
        import urllib.parse
        parsed = urllib.parse.urlparse(url)
        port = parsed.port or 8446

        server = HTTPServer(("", port), PushHandler)
        server.bridge = self
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        log.info(f"Push webhook server started on port {port}")

        # Register with A2A for all new tasks (done per-task in handle_message)

    def handle_push_notification(self, task_id: str, data: Dict):
        log.info(f"Push notification for task {task_id}: {data.get('status', 'unknown')}")
        # Could update local state, but we still poll for artifacts

    def get_user_token(self, user_id: str) -> Optional[str]:
        return self.user_tokens.get(user_id)

    def set_user_token(self, user_id: str, token: str):
        self.user_tokens[user_id] = token
        self.config.save_user_tokens(self.user_tokens)

    def get_a2a_client_for_user(self, user_id: str) -> A2AClient:
        token = self.get_user_token(user_id)
        if token:
            return A2AClient(self.config.a2a_base, token)
        return self.a2a

    def is_allowed(self, user_id: str) -> bool:
        if not self.config.allowed_users:
            return True
        return user_id in self.config.allowed_users

    def ensure_joined(self, room_id: str):
        try:
            self.matrix.join_room(room_id)
            log.info(f"Joined room {room_id}")
        except requests.HTTPError as e:
            if e.response.status_code != 400:
                raise
            log.debug(f"Already in room {room_id}")

    def get_context_id(self, room_id: str) -> str:
        if room_id not in self.context_by_room:
            self.context_by_room[room_id] = f"matrix-{room_id.replace('!', '').replace(':', '-')}"
        return self.context_by_room[room_id]

    def handle_message(self, room_id: str, event: Dict):
        sender = event.get("sender")
        if sender == self.config.user_id:
            return
        if not self.is_allowed(sender):
            log.warning(f"Ignoring message from unauthorized user {sender} in {room_id}")
            return

        content = event.get("content", {})
        msgtype = content.get("msgtype")
        event_id = event.get("event_id")

        # Handle file uploads
        if msgtype in ("m.file", "m.image", "m.audio", "m.video"):
            self.handle_file_message(room_id, event, sender, content)
            return

        if msgtype not in ("m.text", "m.notice"):
            return

        body = content.get("body", "").strip()
        if not body:
            return

        # Check for approval responses
        if body.lower() in ("approve", "yes", "allow", "ok") or body.lower().startswith("approve "):
            self.handle_approval_response(room_id, sender, body, True)
            return
        if body.lower() in ("reject", "no", "deny", "cancel"):
            self.handle_approval_response(room_id, sender, body, False)
            return

        log.info(f"Message from {sender} in {room_id}: {body[:80]}")

        a2a = self.get_a2a_client_for_user(sender)
        context_id = self.get_context_id(room_id)

        # Build message parts
        parts = [{"type": "text", "text": body}]

        # Handle reply to approval
        relates_to = content.get("m.relates_to", {})
        if relates_to.get("rel_type") == "m.reference":
            # Could link to previous task
            pass

        message = {"role": "user", "parts": parts}

        # Try message/stream first (SSE), fall back to message/send
        task_id = None
        def on_chunk(data: str):
            # Stream chunks to Matrix as they arrive
            try:
                chunk = json.loads(data)
                if "result" in chunk and "status" in chunk["result"]:
                    status = chunk["result"]["status"]
                    if status == "working":
                        # Could send a "thinking" indicator
                        pass
            except json.JSONDecodeError:
                pass

        try:
            resp = a2a.send_stream(message, context_id=context_id, on_chunk=on_chunk)
        except Exception as e:
            log.debug(f"message/stream failed, falling back to message/send: {e}")
            try:
                resp = a2a.send(message, context_id=context_id)
            except Exception as e2:
                log.error(f"A2A message/send failed: {e2}")
                self.matrix.send_message(room_id, f"Error: A2A request failed: {e2}")
                return

        if "error" in resp:
            log.error(f"A2A error: {resp['error']}")
            self.matrix.send_message(room_id, f"Error: {resp['error'].get('message', 'unknown')}")
            return

        task = resp.get("result", {})
        task_id = task.get("id")
        status = task.get("status")

        if status == "completed" and task.get("artifacts"):
            self.send_artifacts(room_id, task["artifacts"])
            return

        if task_id:
            # Register push notification if webhook configured
            if self.config.push_webhook:
                webhook_url = self.config.push_webhook.get("url", "").replace(":8446", f":{self.config.push_webhook.get('port', 8446)}")
                try:
                    a2a.set_push_notification(task_id, webhook_url, self.config.push_webhook.get("secret", ""))
                except Exception as e:
                    log.warning(f"Failed to set push notification: {e}")

            self.poll_and_reply(a2a, room_id, task_id)

    def handle_file_message(self, room_id: str, event: Dict, sender: str, content: Dict):
        """Handle Matrix file/image/audio/video messages."""
        mxc_url = content.get("url")
        filename = content.get("filename", "upload")
        if not mxc_url:
            log.warning(f"File message without URL in {room_id}")
            return

        log.info(f"Downloading file from {sender} in {room_id}: {filename}")
        try:
            data = self.matrix.download_media(mxc_url)
        except Exception as e:
            log.error(f"Failed to download media: {e}")
            self.matrix.send_message(room_id, f"Error downloading file: {e}")
            return

        # Upload to gork's working directory via A2A? For now, save locally and reference.
        # A2A file parts expect a URI or bytes. We'll save to media_path and use file:// URI.
        local_path = self.config.media_path / f"{uuid.uuid4()}_{filename}"
        local_path.write_bytes(data)

        a2a = self.get_a2a_client_for_user(sender)
        context_id = self.get_context_id(room_id)

        # Send as file part with file:// URI
        message = {
            "role": "user",
            "parts": [
                {"type": "text", "text": f"Uploaded file: {filename}"},
                {"type": "file", "uri": f"file://{local_path.absolute()}", "name": filename}
            ]
        }

        try:
            resp = a2a.send(message, context_id=context_id)
        except Exception as e:
            log.error(f"A2A message/send with file failed: {e}")
            self.matrix.send_message(room_id, f"Error: {e}")
            return

        if "error" in resp:
            self.matrix.send_message(room_id, f"Error: {resp['error'].get('message', 'unknown')}")
            return

        task = resp.get("result", {})
        task_id = task.get("id")
        status = task.get("status")

        if status == "completed" and task.get("artifacts"):
            self.send_artifacts(room_id, task["artifacts"])
            return

        if task_id:
            self.poll_and_reply(a2a, room_id, task_id)

    def send_artifacts(self, room_id: str, artifacts: List[Dict]):
        """Send A2A artifacts back to Matrix room."""
        for artifact in artifacts:
            for part in artifact.get("parts", []):
                ptype = part.get("type")
                if ptype == "text":
                    text = part.get("text", "")
                    if text:
                        self.matrix.send_message(room_id, text)
                elif ptype == "file":
                    # Handle file artifact - upload to Matrix and send as file message
                    uri = part.get("uri") or part.get("url")
                    name = part.get("name", "file")
                    if uri and uri.startswith("file://"):
                        local_path = Path(uri[7:])
                        if local_path.exists():
                            try:
                                data = local_path.read_bytes()
                                mxc = self.matrix.upload_media(data, name)
                                self.matrix.send_message(room_id, name, "m.file")
                                # Note: m.file needs more fields (info, url). Simplified for now.
                                self.matrix.send_message(room_id, f"File: {mxc}")
                            except Exception as e:
                                log.error(f"Failed to upload artifact file: {e}")
                                self.matrix.send_message(room_id, f"[File artifact: {name} - upload failed]")

    def poll_and_reply(self, a2a: A2AClient, room_id: str, task_id: str, max_polls: int = 60):
        for i in range(max_polls):
            time.sleep(2)
            try:
                resp = a2a.get_task(task_id)
            except Exception as e:
                log.error(f"tasks/get failed: {e}")
                self.matrix.send_message(room_id, f"Error polling task: {e}")
                return

            if "error" in resp:
                log.error(f"tasks/get error: {resp['error']}")
                self.matrix.send_message(room_id, f"Error: {resp['error'].get('message', 'unknown')}")
                return

            task = resp.get("result", {})
            status = task.get("status")

            if status == "completed":
                if task.get("artifacts"):
                    self.send_artifacts(room_id, task["artifacts"])
                else:
                    self.matrix.send_message(room_id, "(no response)")
                return

            elif status in ("failed", "canceled", "rejected"):
                self.matrix.send_message(room_id, f"Task {status}")
                return

            elif status == "input-required":
                # Task needs approval - prompt user
                self.handle_input_required(room_id, task)
                return

        self.matrix.send_message(room_id, "Timeout waiting for task completion")

    def handle_input_required(self, room_id: str, task: Dict):
        """Handle A2A input-required status - prompt for approval."""
        task_id = task.get("id")
        # Extract what needs approval from task (could be in artifacts or status message)
        message = "Task requires approval to proceed. Reply 'approve' or 'reject'."

        # Check if there's a specific permission request
        artifacts = task.get("artifacts", [])
        for art in artifacts:
            for part in art.get("parts", []):
                if part.get("type") == "text":
                    message = part.get("text", message)

        approval = PendingApproval(
            task_id=task_id,
            room_id=room_id,
            user_id=self.config.user_id,  # bot tracks it
            message=message,
            created_at=time.time(),
            expires_at=time.time() + 300,  # 5 minutes
            approval_data=task,
        )
        self.pending_approvals[task_id] = approval
        self._save_pending_approvals()

        # Send approval prompt
        html = f"""
        <blockquote>{message}</blockquote>
        <p><strong>Reply with:</strong> <code>approve</code> or <code>reject</code></p>
        <p><small>Expires in 5 minutes</small></p>
        """
        self.matrix.send_html(room_id, message, html)

    def handle_approval_response(self, room_id: str, user_id: str, body: str, approved: bool):
        """Handle user's approve/reject response."""
        # Find pending approval for this room
        for task_id, approval in list(self.pending_approvals.items()):
            if approval.room_id == room_id and approval.state == ApprovalState.PENDING:
                if time.time() > approval.expires_at:
                    approval.state = ApprovalState.EXPIRED
                    self.matrix.send_message(room_id, "Approval expired.")
                    self._save_pending_approvals()
                    return

                approval.state = ApprovalState.APPROVED if approved else ApprovalState.REJECTED
                self._save_pending_approvals()

                # Send follow-up to A2A with approval result
                a2a = self.get_a2a_client_for_user(user_id)
                message = {
                    "role": "user",
                    "parts": [{"type": "text", "text": "approved" if approved else "rejected"}]
                }
                try:
                    # Send as continuation of the same task
                    resp = a2a.send(message, task_id=task_id)
                    if "error" not in resp:
                        result_task = resp.get("result", {})
                        if result_task.get("status") == "completed" and result_task.get("artifacts"):
                            self.send_artifacts(room_id, result_task["artifacts"])
                        else:
                            self.poll_and_reply(a2a, room_id, task_id)
                    else:
                        self.matrix.send_message(room_id, f"Error continuing task: {resp['error'].get('message')}")
                except Exception as e:
                    log.error(f"Failed to send approval response: {e}")
                    self.matrix.send_message(room_id, f"Error: {e}")
                return

        self.matrix.send_message(room_id, "No pending approval for this room.")

    def handle_invite(self, room_id: str):
        if not self.config.allowed_users:
            self.ensure_joined(room_id)
            log.info(f"Auto-joined room {room_id} from invite")
        else:
            try:
                state = self.matrix.get_room_state(room_id)
                for ev in state:
                    if ev.get("type") == "m.room.member" and ev.get("state_key") == self.config.user_id:
                        inviter = ev.get("content", {}).get("membership") == "invite" and ev.get("sender")
                        if inviter and self.is_allowed(inviter):
                            self.ensure_joined(room_id)
                            log.info(f"Joined room {room_id} (invited by allowed user {inviter})")
            except Exception as e:
                log.warning(f"Could not check invite for {room_id}: {e}")

    def handle_sync(self, data: Dict):
        self.next_batch = data.get("next_batch")
        if self.next_batch:
            self.config.save_next_batch(self.next_batch)

        # Clean expired approvals
        now = time.time()
        for task_id, approval in list(self.pending_approvals.items()):
            if approval.state == ApprovalState.PENDING and approval.expires_at < now:
                approval.state = ApprovalState.EXPIRED
                self.matrix.send_message(approval.room_id, "Approval request expired.")
        self._save_pending_approvals()

        # Handle invites
        for room_id, room_data in data.get("rooms", {}).get("invite", {}).items():
            self.handle_invite(room_id)

        # Handle joined rooms
        for room_id, room_data in data.get("rooms", {}).get("join", {}).items():
            self.ensure_joined(room_id)
            timeline = room_data.get("timeline", {}).get("events", [])
            for event in timeline:
                if event.get("type") == "m.room.message":
                    self.handle_message(room_id, event)

    def run(self):
        self.running = True
        log.info("Starting Matrix Bridge sync loop")
        while self.running:
            try:
                data = self.matrix.sync(since=self.next_batch)
                self.handle_sync(data)
            except requests.RequestException as e:
                log.error(f"Sync failed: {e}. Retrying in 5s...")
                time.sleep(5)
            except Exception as e:
                log.exception(f"Unexpected error: {e}")
                time.sleep(5)

    def stop(self):
        self.running = False


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0)

    config_path = sys.argv[1]
    if not os.path.exists(config_path):
        print(f"Config file not found: {config_path}", file=sys.stderr)
        sys.exit(1)

    config = Config(config_path)
    bridge = Bridge(config)

    try:
        bridge.run()
    except KeyboardInterrupt:
        log.info("Shutting down...")
    finally:
        bridge.stop()


if __name__ == "__main__":
    main()