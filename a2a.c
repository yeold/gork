/*
 * a2a.c -- Agent2Agent (A2A) server: gork as a remote agent other agents delegate to.
 *
 * Spec: https://a2a-protocol.org/latest/specification/
 * JSON-RPC binding: application/json, A2A-Version header.
 * Operations (section 5.3): message/send, tasks/get, tasks/cancel,
 * push-notification configs (later).
 *
 * One A2A task = one gork conversation started from the message's text parts.
 * file parts -> read_file; data parts -> dropped.
 * contextId groups tasks onto one conversation.
 * artifacts carry the final answer as a single text part.
 * input-required = tui_confirm() shape without terminal (lazier: --a2a-trust).
 *
 * Not for GORK_NO_FORK, GORK_BARE, --with-serial, firmware builds.
 */
#include <stddef.h>            /* size_t, for port.h's declarations */
#include "port.h"               /* must come first: on Windows it is port.h,
                                   not the command line, that defines
                                   GORK_NO_FORK, and the guard below has to
                                   see it before it decides anything */

#ifndef GORK_NO_FORK
#ifdef GORK_A2A

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include <unistd.h>
#include <fcntl.h>
#include <errno.h>
#include <netdb.h>
#include <signal.h>
#include <arpa/inet.h>
#include <time.h>

#include "a2a.h"
#include "relay.h"              /* struct buf */
#include "cJSON/cJSON.h"

/* ------------------------------------------------------------------ config */

#define A2A_MAX_TASKS  64
#define A2A_PORT_DEFAULT 8445
#define A2A_VERSION "1.0"

/* ------------------------------------------------------------------ global state */

extern int a2a_trust_mode;          /* --a2a --trust: approve what asks */
extern int a2a_task_mode;           /* set while a task runs; see main.c */
extern char *a2a_bearer_token;      /* from config */
extern const struct conn *a2a_global_conn; /* for tasks */

#include "a2a.h"   /* for a2a_serve(), etc. */

extern const char *VERSION_STR;       /* from main.c */

extern int append_text_message(cJSON *messages, const char *role, const char *text);
extern int run_task(const struct conn *c, cJSON *messages);

/* A task runs inside the server, with nobody to answer an approval: mark the
   run so main.c's approved() declines a tool that would ask, unless the
   server was started with --trust. */
static int run_a2a_task(const struct conn *c, cJSON *messages)
{
    int rc;

    a2a_task_mode = 1;
    rc = run_task(c, messages);
    a2a_task_mode = 0;
    return rc;
}

/* ------------------------------------------------------------------ task */

struct a2a_task {
    char           *id;              /* task id */
    char           *context_id;      /* contextId from message */
    char           *status;          /* submitted, working, input-required, completed, failed, canceled, rejected */
    cJSON          *messages;        /* gork's conversation (cJSON array) */
    char           *artifact_text;   /* final answer text */
    int             has_artifact;
    const struct conn *conn;         /* connection for running the task */
    /* push notifications */
    char           *push_url;        /* webhook URL for push notifications */
    char           *push_secret;     /* secret for HMAC verification */
    /* streaming */
    int             streaming_fd;    /* client fd for SSE connection */
    int             stream_active;   /* SSE stream in progress */
};

static struct a2a_task tasks[A2A_MAX_TASKS];
static int             task_count;

/* ------------------------------------------------------------------ utils */

static char *a2a_strdup(const char *s)
{
    char *d;

    if (s == NULL) return NULL;
    d = malloc(strlen(s) + 1);
    if (d) strcpy(d, s);
    return d;
}

static struct a2a_task *a2a_task_find(const char *id)
{
    int i;
    for (i = 0; i < task_count; i++)
        if (tasks[i].id && strcmp(tasks[i].id, id) == 0)
            return &tasks[i];
    return NULL;
}

static struct a2a_task *a2a_task_find_by_context(const char *context_id)
{
    int i;
    for (i = 0; i < task_count; i++)
        if (tasks[i].context_id && strcmp(tasks[i].context_id, context_id) == 0)
            return &tasks[i];
    return NULL;
}

static char *a2a_uuid(void)
{
    /* cheap uuid: random + counter */
    static int ctr = 0;
    char *s = malloc(64);
    if (!s) return NULL;
    sprintf(s, "task-%08x-%04x", (unsigned)time(NULL), ++ctr);
    return s;
}

/* ------------------------------------------------------------------ Agent Card */

static const char *a2a_agent_card =
    "{"
    "  \"name\": \"gork\","
    "  \"description\": \"C89 AI coding agent for retro and modern systems\","
    "  \"version\": \"1.7.0\","
    "  \"skills\": ["
    "    { \"id\": \"coding\", \"name\": \"Code editing\", \"description\": \"Read, write, edit files and run commands\" }"
    "  ],"
    "  \"capabilities\": {"
    "    \"streaming\": true,"
    "    \"pushNotifications\": true,"
    "    \"stateTransitionHistory\": false"
    "  },"
    "  \"securitySchemes\": {"
    "    \"bearer\": { \"type\": \"http\", \"scheme\": \"bearer\" }"
    "  },"
    "  \"supportedInterfaces\": [\"jsonrpc\"]"
    "}";

/* ------------------------------------------------------------------ forward declarations */

static void a2a_send_json(int fd, cJSON *obj);
static void a2a_send_error(int fd, cJSON *id, int code, const char *msg);
static void a2a_send_result(int fd, cJSON *id, cJSON *result);
static void a2a_send_404(int fd);
static void a2a_send_401(int fd);
static void a2a_send_agent_card(int fd);
static int a2a_read_request_line(int fd, struct buf *buf, char **method, char **path);
static int a2a_read_headers(int fd, struct buf *buf, char **auth_header);
static int a2a_check_auth(const char *auth_header);
static cJSON *a2a_extract_text(cJSON *parts);

/* SSE streaming */
static void a2a_send_sse_chunk(int fd, cJSON *obj);
static void a2a_send_sse_done(int fd);

/* Push notifications */
static void a2a_deliver_push(struct a2a_task *task, const char *status);

/* Task lifecycle */
static void a2a_task_set_status(struct a2a_task *task, const char *status);

/* ------------------------------------------------------------------ HTTP helpers */

static int a2a_read_request_line(int fd, struct buf *buf, char **method, char **path)
{
    char chunk[4096];
    ssize_t n;

    while ((n = read(fd, chunk, sizeof chunk)) > 0) {
        char *eol, *p, *method_start, *path_start;

        if (buf_add(buf, chunk, n) != 0) return -1;
        eol = strstr(buf->p, "\r\n");
        if (eol) {
            *eol = '\0';
            p = buf->p;
            method_start = p;
            p = strchr(p, ' ');
            if (!p) return 0;
            *p++ = '\0';
            path_start = p;
            p = strchr(p, ' ');
            if (!p) return 0;
            *p = '\0';
            *method = a2a_strdup(method_start);
            *path = a2a_strdup(path_start);
            memmove(buf->p, eol + 2, buf->len - (eol - buf->p) - 2 + 1);
            buf->len -= (eol - buf->p) + 2;
            return 1;
        }
    }
    return 0;
}

static int a2a_read_headers(int fd, struct buf *buf, char **auth_header)
{
    char chunk[4096];
    ssize_t n;
    int content_len = -1;

    /* First, process whatever is already in the buffer (headers from first read) */
    while (1) {
        char *eol = strstr(buf->p, "\r\n");
        if (eol && eol == buf->p) { /* empty line = end of headers */
            memmove(buf->p, eol + 2, buf->len - (eol - buf->p) - 2 + 1);
            buf->len -= (eol - buf->p) + 2;
            /* What is left in the buffer is the body, and it may be short:
               a small request often arrives as headers in one packet and the
               body in the next.  Reading only what came with the headers
               leaves the JSON truncated, cJSON_Parse() returns NULL, and the
               request is dropped without an answer -- the client sees the
               connection close instead of a reply. */
            while (content_len > 0 && (int) buf->len < content_len) {
                ssize_t got = read(fd, chunk, sizeof chunk);
                if (got <= 0) break;
                if (buf_add(buf, chunk, (size_t) got) != 0) return -1;
            }
            return 1;
        }
        if (eol) {
            char *line = buf->p;
            *eol = '\0';
            if (strncasecmp(line, "Authorization:", 14) == 0) {
                char *p = line + 14;
                while (*p == ' ' || *p == '\t')
                    p++;
                *auth_header = a2a_strdup(p);
            } else if (strncasecmp(line, "Content-Length:", 15) == 0) {
                content_len = atoi(line + 15);
            }
            memmove(buf->p, eol + 2, buf->len - (eol - buf->p) - 2 + 1);
            buf->len -= (eol - buf->p) + 2;
        } else {
            break; /* no complete header line in buffer */
        }
    }

    /* Buffer exhausted, read more from socket */
    while ((n = read(fd, chunk, sizeof chunk)) > 0) {
        if (buf_add(buf, chunk, n) != 0) return -1;
        while (1) {
            char *eol = strstr(buf->p, "\r\n");
            if (eol && eol == buf->p) { /* empty line = end of headers */
                memmove(buf->p, eol + 2, buf->len - (eol - buf->p) - 2 + 1);
                buf->len -= (eol - buf->p) + 2;
                /* Same as above: finish the body, or the JSON is short. */
                while (content_len > 0 && (int) buf->len < content_len) {
                    ssize_t got = read(fd, chunk, sizeof chunk);
                    if (got <= 0) break;
                    if (buf_add(buf, chunk, (size_t) got) != 0) return -1;
                }
                return 1;
            }
            if (eol) {
                char *line = buf->p;
                *eol = '\0';
                if (strncasecmp(line, "Authorization:", 14) == 0) {
                    char *p = line + 14;
                    while (*p == ' ' || *p == '\t')
                        p++;
                    *auth_header = a2a_strdup(p);
                } else if (strncasecmp(line, "Content-Length:", 15) == 0) {
                    content_len = atoi(line + 15);
                }
                memmove(buf->p, eol + 2, buf->len - (eol - buf->p) - 2 + 1);
                buf->len -= (eol - buf->p) + 2;
            } else {
                break;
            }
        }
    }
    return 0;
}

static int a2a_check_auth(const char *auth_header)
{
    if (!a2a_bearer_token) return 1; /* no auth configured */
    if (!auth_header) return 0;
    if (strncasecmp(auth_header, "Bearer ", 7) != 0) return 0;
    return strcmp(auth_header + 7, a2a_bearer_token) == 0;
}

static void a2a_send_agent_card(int fd)
{
    cJSON *card = cJSON_Parse(a2a_agent_card);
    if (!card) return;
    /* inject version */
    cJSON_ReplaceItemInObject(card, "version", cJSON_CreateString(VERSION_STR));
    a2a_send_json(fd, card);
}

static void a2a_send_json(int fd, cJSON *obj)
{
    char  *s;
    size_t n;
    char   hdr[128];
    int    hl;

    if (!obj) return;
    s = cJSON_PrintUnformatted(obj);
    if (!s) { cJSON_Delete(obj); return; }
    n = strlen(s);
    /* %lu, not %zu: ISO C90 has no z modifier.  sprintf, not snprintf: it is
       C89's, and the header is sized for the longest line it can build. */
    hl = sprintf(hdr,
        "HTTP/1.1 200 OK\r\n"
        "Content-Type: application/json\r\n"
        "Content-Length: %lu\r\n"
        "A2A-Version: %s\r\n"
        "Connection: close\r\n"
        "\r\n", (unsigned long) n, A2A_VERSION);
    (void) write(fd, hdr, hl);
    (void) write(fd, s, n);
    free(s);
    cJSON_Delete(obj);
}

static void a2a_send_error(int fd, cJSON *id, int code, const char *msg)
{
    cJSON *e = cJSON_CreateObject(), *obj = cJSON_CreateObject();
    if (!e || !obj) { cJSON_Delete(e); cJSON_Delete(obj); return; }
    cJSON_AddNumberToObject(e, "code", code);
    cJSON_AddStringToObject(e, "message", msg);
    cJSON_AddItemToObject(obj, "jsonrpc", cJSON_CreateString("2.0"));
    if (id) cJSON_AddItemToObject(obj, "id", cJSON_Duplicate(id, 1));
    cJSON_AddItemToObject(obj, "error", e);
    a2a_send_json(fd, obj);
}

static void a2a_send_result(int fd, cJSON *id, cJSON *result)
{
    cJSON *obj = cJSON_CreateObject();
    if (!obj) return;
    cJSON_AddStringToObject(obj, "jsonrpc", "2.0");
    if (id) cJSON_AddItemToObject(obj, "id", cJSON_Duplicate(id, 1));
    cJSON_AddItemToObject(obj, "result", result);
    a2a_send_json(fd, obj);
}

static void a2a_send_404(int fd)
{
    const char *resp = "HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\nConnection: close\r\n\r\n";
    (void) write(fd, resp, strlen(resp));
}

static void a2a_send_401(int fd)
{
    const char *resp = "HTTP/1.1 401 Unauthorized\r\nWWW-Authenticate: Bearer\r\nContent-Length: 0\r\nConnection: close\r\n\r\n";
    (void) write(fd, resp, strlen(resp));
}

/* ------------------------------------------------------------------ SSE streaming */

static void a2a_send_sse_chunk(int fd, cJSON *obj)
{
    char *s;

    if (obj == NULL) return;
    s = cJSON_PrintUnformatted(obj);
    cJSON_Delete(obj);
    if (s == NULL) return;
    /* Write the three pieces as they are: the event used to be formatted
       into a 64-byte buffer, so every chunk longer than a status stub was
       cut off mid-JSON and the client got an unparsable event. */
    (void) write(fd, "data: ", 6);
    (void) write(fd, s, strlen(s));
    (void) write(fd, "\r\n\r\n", 4);
    free(s);
}

static void a2a_send_sse_done(int fd)
{
    const char *done = "data: [DONE]\r\n\r\n";
    (void) write(fd, done, strlen(done));
}

/* ------------------------------------------------------------------ Push notifications */

/* Resolve a host name or a dotted quad.  0 on success, -1 if neither. */
static int a2a_resolve(const char *host, struct in_addr *out)
{
    struct hostent *he;

    memset(out, 0, sizeof *out);
    he = gethostbyname(host);
    if (he != NULL && he->h_addrtype == AF_INET && he->h_addr_list[0] != NULL) {
        memcpy(out, he->h_addr_list[0], sizeof *out);
        return 0;
    }
    out->s_addr = inet_addr(host);
    return out->s_addr == INADDR_NONE ? -1 : 0;
}

static void a2a_deliver_push(struct a2a_task *task, const char *status)
{
    char        host[128];
    char        path[256];
    char        auth_line[300];
    const char *u;
    const char *slash;
    const char *colon;
    size_t      n;
    size_t      cap;
    size_t      req_len;
    int         port = 80;
    int         sock;
    int         hl;
    char       *json_str;
    char       *req;
    cJSON      *payload;
    struct sockaddr_in addr;

    if (task->push_url == NULL) return;
    /* http:// only.  TLS would mean a dependency gork does not carry, so a
       https:// webhook is ignored rather than silently downgraded. */
    if (strncmp(task->push_url, "http://", 7) != 0) return;

    /* Split the URL into copies.  The old code wrote NULs into push_url
       itself, so the second notification for a task used whatever was left
       of a URL the first one had already chopped up. */
    u = task->push_url + 7;
    slash = strchr(u, '/');
    colon = strchr(u, ':');
    if (colon != NULL && (slash == NULL || colon < slash)) {
        n = (size_t) (colon - u);
        port = atoi(colon + 1);
    } else {
        n = slash != NULL ? (size_t) (slash - u) : strlen(u);
    }
    if (n == 0 || n >= sizeof host) return;
    memcpy(host, u, n);
    host[n] = '\0';

    if (slash != NULL) {
        if (strlen(slash) >= sizeof path) return;
        strcpy(path, slash);
    } else {
        strcpy(path, "/");
    }
    if (port <= 0 || port > 65535) return;

    auth_line[0] = '\0';
    if (task->push_secret != NULL && task->push_secret[0] != '\0') {
        hl = snprintf(auth_line, sizeof auth_line, "Authorization: Bearer %s\r\n",
                      task->push_secret);
        if (hl < 0 || (size_t) hl >= sizeof auth_line) auth_line[0] = '\0';
    }

    payload = cJSON_CreateObject();
    if (payload == NULL) return;
    cJSON_AddStringToObject(payload, "taskId", task->id);
    cJSON_AddStringToObject(payload, "status", status);
    cJSON_AddStringToObject(payload, "contextId", task->context_id);

    if (task->has_artifact) {
        cJSON *artifacts = cJSON_CreateArray();
        cJSON *art = cJSON_CreateObject();
        cJSON *parts = cJSON_CreateArray();
        cJSON *part = cJSON_CreateObject();

        cJSON_AddStringToObject(part, "type", "text");
        cJSON_AddStringToObject(part, "text", task->artifact_text);
        cJSON_AddItemToArray(parts, part);
        cJSON_AddItemToObject(art, "parts", parts);
        cJSON_AddItemToArray(artifacts, art);
        cJSON_AddItemToObject(payload, "artifacts", artifacts);
    }

    json_str = cJSON_PrintUnformatted(payload);
    cJSON_Delete(payload);
    if (json_str == NULL) return;

    memset(&addr, 0, sizeof addr);
    addr.sin_family = AF_INET;
    addr.sin_port = htons((unsigned short) port);
    if (a2a_resolve(host, &addr.sin_addr) != 0) {
        free(json_str);
        return;
    }

    cap = strlen(host) + strlen(path) + strlen(auth_line) + strlen(json_str) + 256;
    req = malloc(cap);
    if (req == NULL) {
        free(json_str);
        return;
    }

    hl = snprintf(req, cap,
                  "POST %s HTTP/1.1\r\n"
                  "Host: %s:%d\r\n"
                  "Content-Type: application/json\r\n"
                  "Content-Length: %lu\r\n"
                  "%s"
                  "Connection: close\r\n"
                  "\r\n"
                  "%s",
                  path, host, port, (unsigned long) strlen(json_str), auth_line,
                  json_str);
    free(json_str);
    if (hl < 0 || (size_t) hl >= cap) {
        free(req);
        return;
    }
    req_len = (size_t) hl;

    sock = socket(AF_INET, SOCK_STREAM, 0);
    if (sock >= 0) {
        if (connect(sock, (struct sockaddr *) &addr, sizeof addr) == 0) {
            char buf[1024];

            (void) write(sock, req, req_len);
            /* Drain the answer so the webhook is not left with a half-closed
               connection; the content does not matter to us. */
            while (read(sock, buf, sizeof buf) > 0)
                ;
        }
        close(sock);
    }

    free(req);
}

/* ------------------------------------------------------------------ Task lifecycle */

static void a2a_task_set_status(struct a2a_task *task, const char *status)
{
    cJSON *update;
    cJSON *result;

    free(task->status);
    task->status = a2a_strdup(status);
    a2a_deliver_push(task, status);

    /* If streaming, send status update */
    if (task->stream_active && task->streaming_fd >= 0) {
        update = cJSON_CreateObject();
        cJSON_AddStringToObject(update, "jsonrpc", "2.0");
        result = cJSON_CreateObject();
        cJSON_AddStringToObject(result, "id", task->id);
        cJSON_AddStringToObject(result, "contextId", task->context_id);
        cJSON_AddStringToObject(result, "status", status);
        cJSON_AddItemToObject(update, "result", result);
        a2a_send_sse_chunk(task->streaming_fd, update);
    }
}

static cJSON *a2a_extract_text(cJSON *parts)
{
    struct buf buf;
    cJSON     *p;
    cJSON     *msg;

    if (!cJSON_IsArray(parts)) return NULL;
    if (buf_init(&buf) != 0) return NULL;
    cJSON_ArrayForEach(p, parts) {
        cJSON *type = cJSON_GetObjectItem(p, "type");
        cJSON *text;

        if (!cJSON_IsString(type) || strcmp(type->valuestring, "text") != 0) continue;
        text = cJSON_GetObjectItem(p, "text");
        if (!cJSON_IsString(text)) continue;
        if (buf.len > 0) buf_add(&buf, "\n", 1);
        buf_add(&buf, text->valuestring, strlen(text->valuestring));
    }
    msg = buf.len > 0 ? cJSON_CreateString(buf.p) : NULL;
    buf_free(&buf);
    return msg;
}

static void a2a_handle_message_send(int fd, cJSON *id, cJSON *params)
{
    int              rc;
    int              n;
    cJSON           *msg, *tid, *cid, *parts, *text, *last, *res;
    struct a2a_task *task;

    msg = cJSON_GetObjectItem(params, "message");
    if (!msg) { a2a_send_error(fd, id, -32602, "message/send needs message"); return; }

    tid = cJSON_GetObjectItem(msg, "taskId");
    cid = cJSON_GetObjectItem(msg, "contextId");
    parts = cJSON_GetObjectItem(msg, "parts");

    text = a2a_extract_text(parts);
    if (!text) { a2a_send_error(fd, id, -32602, "no text part in message"); return; }

    if (tid && cJSON_IsString(tid)) {
        task = a2a_task_find(tid->valuestring);
    } else {
        task = a2a_task_find_by_context(cid && cJSON_IsString(cid) ? cid->valuestring : "");
    }
    if (!task) {
        if (task_count >= A2A_MAX_TASKS) {
            a2a_send_error(fd, id, -32603, "task limit reached");
            cJSON_Delete(text);
            return;
        }
        task = &tasks[task_count++];
        task->id = a2a_uuid();
        task->context_id = cid && cJSON_IsString(cid) ? a2a_strdup(cid->valuestring) : a2a_strdup("default");
        task->status = a2a_strdup("submitted");
        task->messages = cJSON_CreateArray();
        task->has_artifact = 0;
        task->artifact_text = NULL;
        task->conn = a2a_global_conn;  /* use global connection with confinement */
        task->push_url = NULL;
        task->push_secret = NULL;
        task->streaming_fd = -1;
        task->stream_active = 0;
    }
    /* Through the setter, not straight into task->status: the setter frees
       the old string, tells the webhook, and feeds an open SSE stream. */
    a2a_task_set_status(task, "working");

    if (append_text_message(task->messages, "user", text->valuestring) != 0) {
        cJSON_Delete(text);
        a2a_send_error(fd, id, -32603, "out of memory");
        return;
    }
    cJSON_Delete(text);

    /* run the task synchronously */
    rc = run_a2a_task(task->conn, task->messages);
    if (rc != 1) {
        a2a_task_set_status(task, "failed");
        a2a_send_error(fd, id, -32603, "task failed");
        return;
    }

    /* last assistant message is the artifact */
    n = cJSON_GetArraySize(task->messages);
    last = n > 0 ? cJSON_GetArrayItem(task->messages, n - 1) : NULL;
    if (last && cJSON_GetObjectItem(last, "role") &&
        strcmp(cJSON_GetObjectItem(last, "role")->valuestring, "assistant") == 0) {
        cJSON *content = cJSON_GetObjectItem(last, "content");
        if (cJSON_IsArray(content)) {
            cJSON *c;
            cJSON_ArrayForEach(c, content) {
                cJSON *type = cJSON_GetObjectItem(c, "type");
                if (cJSON_IsString(type) && strcmp(type->valuestring, "text") == 0) {
                    cJSON *txt = cJSON_GetObjectItem(c, "text");
                    if (cJSON_IsString(txt)) {
                        /* a second message reuses the task: drop the
                           answer the last one left behind */
                        free(task->artifact_text);
                        task->artifact_text = a2a_strdup(txt->valuestring);
                        task->has_artifact = 1;
                        break;
                    }
                }
            }
        }
    }
    a2a_task_set_status(task, "completed");

    /* return Task object */
    res = cJSON_CreateObject();
    cJSON_AddStringToObject(res, "id", task->id);
    cJSON_AddStringToObject(res, "contextId", task->context_id);
    cJSON_AddStringToObject(res, "status", task->status);
    if (task->has_artifact) {
        cJSON *artifacts = cJSON_CreateArray();
        cJSON *art = cJSON_CreateObject();
        cJSON *p = cJSON_CreateArray();
        cJSON *ct = cJSON_CreateObject();
        cJSON_AddStringToObject(ct, "type", "text");
        cJSON_AddStringToObject(ct, "text", task->artifact_text);
        cJSON_AddItemToArray(p, ct);
        cJSON_AddItemToObject(art, "parts", p);
        cJSON_AddItemToArray(artifacts, art);
        cJSON_AddItemToObject(res, "artifacts", artifacts);
    }
    a2a_send_result(fd, id, res);
}

/* ------------------------------------------------------------------ message/stream (SSE) */

static void a2a_handle_message_stream(int fd, cJSON *id, cJSON *params)
{
    cJSON           *msg, *tid, *cid, *parts, *text;
    cJSON           *final, *result, *last, *content, *c;
    struct a2a_task *task;
    const char      *sse_hdr;
    int              rc, n;

    msg = cJSON_GetObjectItem(params, "message");
    if (msg == NULL) { a2a_send_error(fd, id, -32602, "message/stream needs message"); return; }

    tid = cJSON_GetObjectItem(msg, "taskId");
    cid = cJSON_GetObjectItem(msg, "contextId");
    parts = cJSON_GetObjectItem(msg, "parts");

    text = a2a_extract_text(parts);
    if (text == NULL) { a2a_send_error(fd, id, -32602, "no text part in message"); return; }

    if (tid != NULL && cJSON_IsString(tid)) {
        task = a2a_task_find(tid->valuestring);
    } else {
        task = a2a_task_find_by_context(cid && cJSON_IsString(cid) ? cid->valuestring : "");
    }
    if (task == NULL) {
        if (task_count >= A2A_MAX_TASKS) {
            a2a_send_error(fd, id, -32603, "task limit reached");
            cJSON_Delete(text);
            return;
        }
        task = &tasks[task_count++];
        task->id = a2a_uuid();
        task->context_id = cid && cJSON_IsString(cid) ? a2a_strdup(cid->valuestring) : a2a_strdup("default");
        task->status = a2a_strdup("submitted");
        task->messages = cJSON_CreateArray();
        task->has_artifact = 0;
        task->artifact_text = NULL;
        task->conn = a2a_global_conn;
        task->push_url = NULL;
        task->push_secret = NULL;
        task->streaming_fd = -1;
        task->stream_active = 0;
    }
    task->streaming_fd = fd;
    task->stream_active = 1;

    /* From here the reply is a stream, and this function closes the socket
       itself: a2a_serve() leaves it open for message/stream, so nothing else
       would, and every stream would leak a descriptor. */
    sse_hdr = "HTTP/1.1 200 OK\r\n"
              "Content-Type: text/event-stream\r\n"
              "Cache-Control: no-cache\r\n"
              "Connection: keep-alive\r\n"
              "A2A-Version: 1.0\r\n"
              "\r\n";
    (void) write(fd, sse_hdr, strlen(sse_hdr));

    a2a_task_set_status(task, "working");      /* first event */

    if (append_text_message(task->messages, "user", text->valuestring) != 0) {
        cJSON_Delete(text);
        a2a_send_sse_done(fd);
        task->stream_active = 0;
        task->streaming_fd = -1;
        close(fd);
        return;
    }
    cJSON_Delete(text);

    /* The run itself is synchronous -- the relay has no hook to hand back
       tokens -- so what streams is the status on either side of it and the
       result: "working", then "completed" with the artifact, then [DONE]. */
    rc = run_a2a_task(task->conn, task->messages);
    if (rc != 1) {
        a2a_task_set_status(task, "failed");
    } else {
        n = cJSON_GetArraySize(task->messages);
        last = n > 0 ? cJSON_GetArrayItem(task->messages, n - 1) : NULL;
        if (last != NULL && cJSON_GetObjectItem(last, "role") != NULL &&
            strcmp(cJSON_GetObjectItem(last, "role")->valuestring, "assistant") == 0) {
            content = cJSON_GetObjectItem(last, "content");
            if (cJSON_IsArray(content)) {
                cJSON_ArrayForEach(c, content) {
                    cJSON *type = cJSON_GetObjectItem(c, "type");
                    if (cJSON_IsString(type) && strcmp(type->valuestring, "text") == 0) {
                        cJSON *txt = cJSON_GetObjectItem(c, "text");
                        if (cJSON_IsString(txt)) {
                            free(task->artifact_text);
                            task->artifact_text = a2a_strdup(txt->valuestring);
                            task->has_artifact = 1;
                            break;
                        }
                    }
                }
            }
        }
        a2a_task_set_status(task, "completed");
    }

    /* final result, with the artifact this time */
    final = cJSON_CreateObject();
    cJSON_AddStringToObject(final, "jsonrpc", "2.0");
    result = cJSON_CreateObject();
    cJSON_AddStringToObject(result, "id", task->id);
    cJSON_AddStringToObject(result, "contextId", task->context_id);
    cJSON_AddStringToObject(result, "status", task->status);
    if (task->has_artifact) {
        cJSON *artifacts = cJSON_CreateArray();
        cJSON *art = cJSON_CreateObject();
        cJSON *p = cJSON_CreateArray();
        cJSON *ct = cJSON_CreateObject();
        cJSON_AddStringToObject(ct, "type", "text");
        cJSON_AddStringToObject(ct, "text", task->artifact_text);
        cJSON_AddItemToArray(p, ct);
        cJSON_AddItemToObject(art, "parts", p);
        cJSON_AddItemToArray(artifacts, art);
        cJSON_AddItemToObject(result, "artifacts", artifacts);
    }
    cJSON_AddItemToObject(final, "result", result);
    a2a_send_sse_chunk(fd, final);

    a2a_send_sse_done(fd);
    task->stream_active = 0;
    task->streaming_fd = -1;
    close(fd);
}

/* ------------------------------------------------------------------ tasks/pushNotificationConfig/set */

static void a2a_handle_push_config_set(int fd, cJSON *id, cJSON *params)
{
    cJSON           *tid, *config, *url, *secret, *res;
    struct a2a_task *task;

    tid = cJSON_GetObjectItem(params, "id");
    config = cJSON_GetObjectItem(params, "pushNotificationConfig");
    if (!tid || !cJSON_IsString(tid)) { a2a_send_error(fd, id, -32602, "set needs task id"); return; }
    if (!config) { a2a_send_error(fd, id, -32602, "set needs pushNotificationConfig"); return; }

    url = cJSON_GetObjectItem(config, "url");
    secret = cJSON_GetObjectItem(config, "secret");
    if (!url || !cJSON_IsString(url)) { a2a_send_error(fd, id, -32602, "pushNotificationConfig needs url"); return; }

    task = a2a_task_find(tid->valuestring);
    if (!task) { a2a_send_error(fd, id, -32601, "task not found"); return; }

    free(task->push_url);
    task->push_url = a2a_strdup(url->valuestring);
    free(task->push_secret);
    task->push_secret = secret && cJSON_IsString(secret) ? a2a_strdup(secret->valuestring) : NULL;

    res = cJSON_CreateObject();
    cJSON_AddStringToObject(res, "id", task->id);
    a2a_send_result(fd, id, res);
}

/* ------------------------------------------------------------------ tasks/pushNotificationConfig/get */

static void a2a_handle_push_config_get(int fd, cJSON *id, cJSON *params)
{
    cJSON           *tid, *res;
    struct a2a_task *task;

    tid = cJSON_GetObjectItem(params, "id");
    if (!tid || !cJSON_IsString(tid)) { a2a_send_error(fd, id, -32602, "get needs task id"); return; }

    task = a2a_task_find(tid->valuestring);
    if (!task) { a2a_send_error(fd, id, -32601, "task not found"); return; }

    res = cJSON_CreateObject();
    cJSON_AddStringToObject(res, "id", task->id);
    if (task->push_url) {
        cJSON *config = cJSON_CreateObject();
        cJSON_AddStringToObject(config, "url", task->push_url);
        if (task->push_secret) {
            cJSON_AddStringToObject(config, "secret", task->push_secret);
        }
        cJSON_AddItemToObject(res, "pushNotificationConfig", config);
    }
    a2a_send_result(fd, id, res);
}

/* ------------------------------------------------------------------ tasks/get */

static void a2a_handle_tasks_get(int fd, cJSON *id, cJSON *params)
{
    cJSON           *tid, *res;
    struct a2a_task *task;

    tid = cJSON_GetObjectItem(params, "id");
    if (!tid || !cJSON_IsString(tid)) { a2a_send_error(fd, id, -32602, "tasks/get needs id"); return; }
    task = a2a_task_find(tid->valuestring);
    if (!task) { a2a_send_error(fd, id, -32601, "task not found"); return; }
    res = cJSON_CreateObject();
    cJSON_AddStringToObject(res, "id", task->id);
    cJSON_AddStringToObject(res, "contextId", task->context_id);
    cJSON_AddStringToObject(res, "status", task->status);
    if (task->has_artifact) {
        cJSON *artifacts = cJSON_CreateArray();
        cJSON *art = cJSON_CreateObject();
        cJSON *p = cJSON_CreateArray();
        cJSON *ct = cJSON_CreateObject();
        cJSON_AddStringToObject(ct, "type", "text");
        cJSON_AddStringToObject(ct, "text", task->artifact_text);
        cJSON_AddItemToArray(p, ct);
        cJSON_AddItemToObject(art, "parts", p);
        cJSON_AddItemToArray(artifacts, art);
        cJSON_AddItemToObject(res, "artifacts", artifacts);
    }
    a2a_send_result(fd, id, res);
}

/* ------------------------------------------------------------------ tasks/cancel */

static void a2a_handle_tasks_cancel(int fd, cJSON *id, cJSON *params)
{
    cJSON           *tid, *res;
    struct a2a_task *task;

    tid = cJSON_GetObjectItem(params, "id");
    if (!tid || !cJSON_IsString(tid)) { a2a_send_error(fd, id, -32602, "tasks/cancel needs id"); return; }
    task = a2a_task_find(tid->valuestring);
    if (!task) { a2a_send_error(fd, id, -32601, "task not found"); return; }
    a2a_task_set_status(task, "canceled");
    res = cJSON_CreateObject();
    cJSON_AddStringToObject(res, "id", task->id);
    cJSON_AddStringToObject(res, "status", "canceled");
    a2a_send_result(fd, id, res);
}

/* ------------------------------------------------------------------ dispatch */

static void a2a_dispatch(int fd, cJSON *req)
{
    cJSON      *id, *method, *params;
    const char *m;

    id = cJSON_GetObjectItem(req, "id");
    method = cJSON_GetObjectItem(req, "method");
    params = cJSON_GetObjectItem(req, "params");
    if (!cJSON_IsString(method)) { a2a_send_error(fd, id, -32600, "invalid method"); return; }
    m = method->valuestring;
    if (strcmp(m, "message/send") == 0) a2a_handle_message_send(fd, id, params);
    else if (strcmp(m, "message/stream") == 0) a2a_handle_message_stream(fd, id, params);
    else if (strcmp(m, "tasks/get") == 0) a2a_handle_tasks_get(fd, id, params);
    else if (strcmp(m, "tasks/cancel") == 0) a2a_handle_tasks_cancel(fd, id, params);
    else if (strcmp(m, "tasks/pushNotificationConfig/set") == 0) a2a_handle_push_config_set(fd, id, params);
    else if (strcmp(m, "tasks/pushNotificationConfig/get") == 0) a2a_handle_push_config_get(fd, id, params);
    else { a2a_send_error(fd, id, -32601, "method not found"); }
}

/* ------------------------------------------------------------------ HTTP server */

int a2a_serve(int port)
{
    int                sock;
    int                opt = 1;
    struct sockaddr_in addr;

    sock = socket(AF_INET, SOCK_STREAM, 0);
    if (sock < 0) return -1;
    setsockopt(sock, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof opt);
    memset(&addr, 0, sizeof addr);
    addr.sin_family = AF_INET;
    addr.sin_port = htons((unsigned short) port);
    addr.sin_addr.s_addr = INADDR_ANY;
    if (bind(sock, (struct sockaddr *) &addr, sizeof addr) < 0) { close(sock); return -1; }
    if (listen(sock, 16) < 0) { close(sock); return -1; }
    /* A client that hangs up in the middle of an event stream must not take
       the server with it: writing to that socket raises SIGPIPE, whose
       default action is to end the process. */
    (void) signal(SIGPIPE, SIG_IGN);
    for (;;) {
        int        fd;
        int        keep_alive = 0;
        struct buf buf;
        char      *method = NULL;
        char      *path = NULL;
        char      *auth_header = NULL;
        cJSON     *req;
        cJSON     *method_obj;

        fd = accept(sock, NULL, NULL);
        if (fd < 0) continue;
        if (buf_init(&buf) != 0) { close(fd); continue; }
        if (a2a_read_request_line(fd, &buf, &method, &path) != 1) { buf_free(&buf); close(fd); continue; }
        if (a2a_read_headers(fd, &buf, &auth_header) != 1) { buf_free(&buf); free(auth_header); free(path); free(method); close(fd); continue; }
        /* Check auth for all endpoints except agent card */
        if (strcmp(path, "/.well-known/agent-card.json") != 0) {
            if (!a2a_check_auth(auth_header)) {
                free(auth_header);
                a2a_send_401(fd);
                buf_free(&buf);
                free(path);
                free(method);
                close(fd);
                continue;
            }
        }
        free(auth_header);
        if (strcmp(path, "/.well-known/agent-card.json") == 0 &&
            (strcmp(method, "GET") == 0 || strcmp(method, "POST") == 0)) {
            a2a_send_agent_card(fd);
        } else if (strcmp(method, "POST") == 0 && strcmp(path, "/") == 0) {
            req = cJSON_Parse(buf.p);
            if (req == NULL) {
                /* A body that does not parse still deserves an answer: a
                   client cannot tell a hang-up from a crash, and the old
                   code hung up. */
                a2a_send_error(fd, NULL, -32700, "parse error");
            } else {
                method_obj = cJSON_GetObjectItem(req, "method");
                if (cJSON_IsString(method_obj) && strcmp(method_obj->valuestring, "message/stream") == 0) {
                    keep_alive = 1;  /* the SSE handler closes this one */
                }
                a2a_dispatch(fd, req);
                cJSON_Delete(req);
            }
        } else {
            a2a_send_404(fd);
        }
        buf_free(&buf);
        free(path);
        free(method);
        if (!keep_alive) close(fd);
    }
    close(sock);
    return 0;
}

#else /* GORK_A2A */

int a2a_serve(int port) { (void) port; return -1; }

#endif /* GORK_A2A */

#else /* GORK_NO_FORK */

int a2a_serve(int port) { (void) port; return -1; }

#endif /* !GORK_NO_FORK */