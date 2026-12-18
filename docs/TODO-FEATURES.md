# TODO: features to add

Planned features and build options. ACP is implemented (2026-11-18) and
checked by `testing/fakeacp.py`; A2A is implemented (2026-11-26) and
checked by `testing/fakea2a.py`; MCP improvements done for 1.7.

All items previously listed here (`--with-max-file-size`, `--enable-unicode` with
autodetection and ASCII fallback, `--enable-tui`, `--enable-mcp`, session
save/resume via `/save` and `/load`, and showing the target path and file name on
file operations) have been implemented.

## Matrix Bridge: gork as a Matrix bot

**Status 2026-11-27: implemented.** `matrix-bridge/matrix_bridge.py` bridges Matrix rooms to gork's A2A HTTP endpoint (`--a2a PORT`). Each Matrix user maps to an A2A task with bearer token auth (global or per-user). The bot handles:

- Matrix → A2A: `message/send` → `tasks/get` polling → Matrix reply
- Per-user bearer tokens stored in `bridge_store/user_tokens.json`
- Room history sync on join (processes recent timeline)
- Invite handling for private chats (auto-joins if inviter in allowlist)
- Persistent sync token and user tokens across restarts

Use `gork --a2a 8445` as backend daemon; bot is a separate Python process (`matrix-bridge/`). ACP is less suitable (stdio, single session).

Config: `matrix-bridge/config.json` (see `config.json.example`). Run: `python3 matrix_bridge.py config.json`.

## Agent Client Protocol (ACP): gork as an agent an editor can drive

**Status 2026-11-18: done.** `acp.c`, `acp.h` and the seams in `main.c` carry
it behind `--acp`: `initialize`, `authenticate`, `session/new`,
`session/prompt`, `session/cancel` and `exit` dispatch; text streams as
`agent_message_chunk`; tool calls become cards with the tool's `kind`; the
approval is a `session/request_permission` round trip, whose `allow_always`
sets the same `always_ok[]` the TUI's `a` does; and a cancel is read *while*
the reply is in flight. Checked by `testing/fakeacp.py` (eight checks, in
Jenkins' `options` stage), and written up in the README and
`docs/MAINTAINING.md`. Two faults found there and fixed: stdin was only read
between turns, so a `session/cancel` could not be seen mid-reply, and
`relay_abort` was armed only in the TUI's loop, so nothing polled for it
anyway. The rest of this section is the plan it was built from.

ACP is Zed's protocol for editors and agents: JSON-RPC 2.0 over the agent's
stdin/stdout, one message per line, nothing else on stdout (stderr is for logs).
gork would be the **agent** side, so an editor (Zed, or any ACP client) gets a chat
pane, streamed text, tool-call cards and approval prompts without a terminal.

Spec: <https://agentclientprotocol.com/protocol/v1/> — protocolVersion `1`. What a
v1 agent must answer:

- `initialize` → `protocolVersion`, `agentCapabilities` (`loadSession`,
  `promptCapabilities`, `mcpCapabilities`), `agentInfo` (`name`, `title`,
  `version`) and `authMethods` (empty: gork's key is the relay's or its config's).
- `session/new` (`cwd`, `mcpServers`) → `sessionId`. One ACP session is one gork
  conversation (`cJSON *messages`), and `cwd` is what the file tools are confined
  to, so it replaces `work_root` rather than adding to it.
- `session/prompt` (`sessionId`, `prompt` content blocks) → runs `run_task` on the
  text of the prompt, then answers `{ "stopReason": ... }`: `end_turn`,
  `max_tokens`, `max_turn_requests` (`max_turns` ran out), `refusal`, `cancelled`.
- Notifications `session/update` with `sessionUpdate`: `agent_message_chunk`
  (gork already streams text through `stream_text()` in `main.c` — that is the
  hook), `agent_thought_chunk` for thinking blocks, `tool_call` and
  `tool_call_update` (`pending`/`in_progress`/`completed`/`failed`, with `kind`
  from the tool: `read`, `edit`, `execute`, `other`) from `run_tools()`, and
  `usage_update` from `ctx_tokens`.
- Approval: `session/request_permission` with `allow_once`/`allow_always`/
  `reject_once` options instead of `tui_confirm()`. ACP's `allow_always` maps to
  the existing `always_ok[]` and the `trusted` file; a `cancelled` outcome (or
  `session/cancel`) sets `aborted`, which `relay_abort` already polls.
- `session/cancel` must be read **while** a prompt runs, so the stdin reader has
  to run alongside the model loop: `tui_poll_abort()` is that seam already.

Effort: one new file (`acp.c`, plus a `--acp` flag and its branch in `main()`),
framed like `mcp.c`, whose newline-delimited JSON-RPC reader (`struct buf rx` and
the line loop) is the pattern to copy rather than invent. The tool loop, tools,
config, confinement and streaming need no change; the front end is what is new.
Not for `GORK_NO_FORK`, `GORK_BARE`, `--with-serial` or the firmware builds: gork
is the subprocess here. Needs a `testing/fakeacp.py` client, as `fakemcp.py` is
for MCP, driving initialize → session/new → prompt → a tool call with a permission
request → cancel; `docs/MAINTAINING.md` and the README get their rows with it.

## Agent2Agent (A2A): gork as a remote agent other agents delegate to

**Status 2026-11-26: done for 1.7.** `a2a.c`, `a2a.h` implement `message/send`,
`message/stream`, `tasks/get`, `tasks/cancel`,
`tasks/pushNotificationConfig/set` and `.../get` with an HTTP listener and
JSON-RPC dispatch. `--a2a PORT` flag in `main()`/`Makefile.am`, Agent Card
version injection, bearer token auth from config (`a2a_token`),
`testing/fakea2a.py` for CI (ten checks, including the event stream, the
webhook, and a write declined without `--trust`), confinement to the working
directory and `allow` as in batch mode, and `--a2a --trust` to approve the
tool calls that would otherwise ask.

`message/stream` answers as Server-Sent Events: `working`, then `completed`
with the artifact, then `[DONE]`. The run itself is synchronous — the relay
has no hook to hand back tokens — so what streams is the status either side
of it, not the answer as it is written; a stream also holds the listener for
the length of the run, since the HTTP server handles one connection at a
time. Push notifications POST the task's status to the URL registered with
`pushNotificationConfig/set`; `http://` only (TLS would mean a dependency
gork does not carry), and the optional `secret` goes as
`Authorization: Bearer ...`.

A2A is the Linux Foundation protocol for one agent calling another over HTTP.
gork is the **server**: publish an Agent Card, accept `message/send`, run
`run_task`, hand back the answer, and let the caller poll `tasks/get` or cancel
with `tasks/cancel`.

Spec: <https://a2a-protocol.org/latest/specification/> — v1.0.0, JSON-RPC binding
(`application/json`, `A2A-Version` header). Operation names per binding are its
section 5.3; in 0.3 the JSON-RPC ones were `message/send`, `message/stream`,
`tasks/get`, `tasks/list`, `tasks/cancel` and the push-notification configs, which
is what a client built today will send, so read 5.3 before writing the dispatch.
The Agent Card is served at
`/.well-known/agent-card.json` (`name`, `description`, `version`, `skills`,
`capabilities`, `securitySchemes`, and the JSON-RPC `supportedInterfaces`).
`Message` has a `role` and `parts[]` of `text`, `file` (uri or bytes) or `data`;
a `Task` has `id`, `contextId`, `status` (`submitted`, `working`,
`input-required`, `completed`, `failed`, `canceled`, `rejected`) and `artifacts`.

Mapping: one A2A task is one gork conversation started from the message's `text`
parts — `file` parts arrive as a path the model is told to `read_file`, and
`data` parts are dropped (say so in the card's `capabilities`) — `contextId`
groups tasks onto one gork conversation, and `artifacts` carry the final answer as
a single text part. `input-required` is the shape a `tui_confirm()` approval would
take without a terminal, so it is either `input-required` with a follow-up message,
or (lazier, and better for a headless server) a `--a2a --trust` mode that approves
the writes and MCP calls that would otherwise ask.

Effort: the expensive one, because **gork has no listener anywhere today**:
`relay.c` only connects out. It needs `socket`/`bind`/`listen`/`accept`, an
HTTP/1.0 request read (the response side already exists in `relay.c`), a task
table keyed by `id`, and the JSON-RPC dispatch — a new `a2a.c` of its own, behind
a `--a2a PORT` flag, and it is the first gork code path that accepts a connection,
so its own confinement rule (the model may be steered by a remote agent: refuse
without a `cwd` or an `allow` list) and its own auth (compare a bearer token from
the config) matter more here than anywhere else. `PK` builds only: no DOS, no
firmware, no serial. A card and a `message/send` round trip against
`testing/fakea2a.py` (a client, per the spec's worked examples) are the check;
`message/stream` (SSE) and push notifications are a second step and can wait.

## Model Context Protocol (MCP): client features

**Status 2026-12-18: implemented in both directions.** MCP is implemented
(`mcp.c`, `mcp.h`), stdio and streamable HTTP servers work. gork asks each
server for its tools, and for the resources and prompts the server's
`initialize` capabilities announce; it also answers the requests a server
makes of it:

- **Server features the client asks for**: when a server advertises
  `resources` in its `initialize` result, gork offers
  `mcp__<server>__resources`: no `uri` calls `resources/list` (all pages) and
  prints each resource, and `uri` calls `resources/read` and returns its text
  (a binary `blob` is noted, not included). When it advertises `prompts`,
  `mcp__<server>__prompts` lists them with `prompts/list` and their arguments,
  or calls `prompts/get` with a `name` and `arguments` and returns the
  messages. Calls take the usual MCP approval and output cap; a server
  without the capability gets neither tool.
- **Resources (server-to-client extension)**: `resources/list` returns one
  entry per file of gork's working directory (`file://<absolute path>`,
  hidden entries left out), and `resources/read` returns the file's real
  text. The read goes through `confine()`, the same confinement the file
  tools use, so a server cannot reach outside the workspace or through a
  symlink. The file work is main.c's (`gork_mcp_list`, `gork_mcp_read`),
  because mcp.c does not own the root.
- **Prompts (server-to-client extension)**: `prompts/list` returns
  `gork.code_review`, `gork.summarize` and one prompt per loaded skill, named
  `gork.skill.<name>`; `prompts/get` answers the built-ins' instructions or
  reads the skill's `SKILL.md`.
- **Sampling**: `sampling/createMessage` posts the server's messages through
  gork's own model (`gork_mcp_sample` in main.c, on the connection MCP servers
  were started for) and returns `{role, content, model, stopReason}`. It is a
  real API call: a server can spend the user's tokens with it, and there is no
  prompt to allow one call at a time.

Caveat: MCP defines resources and prompts as *server* features -- the client
calls `resources/list` on the server -- and has no server-to-client
`resources/list`/`prompts/list`. The server-to-client handlers gork answers
are therefore its own extension, not spec conformance, and a server that
wants gork's files works only because it asks backwards. `sampling` is the
one client feature the spec defines. Consuming a server's own resources and
prompts is now done through the two tools above.

Tests: `testing/fakemcp.py` has a `FAKEMCP_FEATURES` mode (server asks gork
for all three and logs the answers, run by
`testing/looptest.py::check_mcp_client_features`; `FAKEMCP_WORK` names the
workspace for the read and the requests go in the `initialize` reply, since
gork only answers server requests while waiting for a reply of its own), and
`FAKEMCP_CAPS` controls which capabilities it advertises.
`testing/looptest.py::check_mcp_server_features` drives gork's resource read,
resource list, prompt get with arguments and prompt list against it; `check_mcp`
checks that a server advertising no capabilities gets neither tool.
