# Matrix Bridge for gork

A Matrix bot that bridges Matrix rooms to gork's A2A HTTP endpoint (`--a2a PORT`).

## Architecture

```
Matrix User → Matrix Room → Bridge → A2A (gork --a2a) → gork → Bridge → Matrix Room → Matrix User
```

- Each Matrix user maps to an A2A task with their own bearer token
- `contextId` groups messages from the same room onto one gork conversation
- Bridge polls `tasks/get` until completion, then relays the answer back

## Requirements

- Python 3.8+
- `requests` library: `pip install requests`
- `requests-toolbelt` for multipart file uploads: `pip install requests-toolbelt` (optional)
- gork built with `--enable-a2a` running on `--a2a PORT`
- Matrix account for the bot

## Setup

1. **Create a Matrix account** for the bot (or use an existing one)

2. **Get an access token**:
   - In Element: Settings → Security & Privacy → Access Tokens
   - Or use the login API

3. **Copy and edit config**:
   ```bash
   cp config.json.example config.json
   # edit config.json
   ```

4. **Start gork with A2A**:
   ```bash
   gork --a2a 8445
   ```

5. **Run the bridge**:
   ```bash
   pip install -r requirements.txt
   python3 matrix_bridge.py config.json
   ```

## Config Options

| Key | Required | Description |
|-----|----------|-------------|
| `homeserver` | yes | Matrix homeserver URL (e.g. `https://matrix.org`) |
| `user_id` | yes | Bot's Matrix user ID (e.g. `@gork-bot:matrix.org`) |
| `access_token` | yes | Bot's access token |
| `a2a_base` | yes | gork A2A endpoint (e.g. `http://127.0.0.1:8445`) |
| `a2a_bearer` | no | Global bearer token for A2A auth (from gork config) |
| `allowed_users` | no | List of Matrix user IDs allowed to use the bot. Empty = all. |
| `sync_timeout_ms` | no | Long-poll timeout for `/sync` (default 30000) |
| `device_id` | no | Device ID for the bridge (default `GORKBRIDGE`) |
| `store_path` | no | Directory for persistent state (default `bridge_store`) |
| `push_webhook` | no | Push notification config: `{url, secret, port}` |

## Per-User Bearer Tokens

Each Matrix user can have their own A2A bearer token stored in `bridge_store/user_tokens.json`:
```json
{
    "@user1:example.com": "user1-specific-token",
    "@user2:example.com": "user2-specific-token"
}
```

If a user has no token, the global `a2a_bearer` is used.

## Usage

1. Invite the bot to a room: `/invite @gork-bot:example.com`
2. Send a message in the room
3. The bot relays it to gork via A2A, polls for the result, and replies

## Features

- **Room history sync on join**: When the bot joins a room, it processes recent messages
- **Invite handling**: Auto-joins rooms if inviter is in `allowed_users` (or if no allowlist)
- **Per-user tokens**: Each user can have their own A2A auth
- **Context grouping**: Messages in the same room share an A2A `contextId`
- **Persistent state**: Sync token and user tokens survive restarts
- **SSE streaming (`message/stream`)**: Tries `message/stream` first for real-time chunks, falls back to `message/send` + polling
- **Push notifications**: Optional webhook for A2A push notifications (`tasks/pushNotificationConfig/set`)
- **File uploads**: Matrix file/image/audio/video messages → A2A `file` parts (via `file://` URI)
- **Approval prompts**: `input-required` status → Matrix reply with "approve"/"reject" buttons
- **File artifacts**: A2A file artifacts → uploaded to Matrix media repo and sent as file messages

## Approval Flow

When gork needs approval (tool call, write, command):
1. Bridge receives `input-required` status
2. Sends formatted message with approval prompt
3. User replies `approve` / `yes` / `allow` or `reject` / `no` / `deny`
4. Bridge sends response to A2A, continues task

## File Upload Flow

1. User sends file/image in Matrix room
2. Bridge downloads from Matrix media repo
3. Saves to `bridge_store/media/`
4. Sends to A2A as `file` part with `file://` URI
5. gork can read the file via its file tools

## Limitations

- `message/stream` (SSE) depends on gork A2A implementation supporting it
- Push notifications require webhook server accessible from gork host
- File artifacts from gork → Matrix: simplified (sends MXC URL as text)
- Approval timeout: 5 minutes (configurable in code)

## Running as a Service

Example systemd unit:
```ini
[Unit]
Description=gork Matrix Bridge
After=network.target

[Service]
Type=simple
User=gork
WorkingDirectory=/opt/gork/matrix-bridge
ExecStart=/usr/bin/python3 matrix_bridge.py config.json
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

## Requirements.txt

```
requests>=2.28.0
requests-toolbelt>=1.0.0
```