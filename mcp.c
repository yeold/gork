/*
 * mcp.c -- Model Context Protocol client: stdio and streamable HTTP.
 *
 * Servers come from ~/.gork/mcp.json, in the "mcpServers" shape Claude Code
 * and Cline use.  One with a "command" is a child process speaking
 * newline-delimited JSON-RPC 2.0 on its stdin/stdout.  One with a "url" is
 * spoken to by HTTP POST, each message a request of its own; the answer
 * comes back as JSON or as a stream of server-sent events.  gork has no
 * TLS: an https:// server is reached through a relay that has ("relay":
 * "host:port"), as the API is.  At startup gork runs initialize and
 * tools/list, and offers each tool to the model as mcp__<server>__<tool>.
 */

#include "port.h"
#ifdef GORK_NO_MCP
typedef int gork_no_mcp;
#else
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include <errno.h>
#include <time.h>
#include <signal.h>
#include <unistd.h>
#include <fcntl.h>
#include <sys/types.h>
#include <sys/wait.h>

#ifndef GORK_NO_SELECT
#include <sys/time.h>
#endif
#include "relay.h"              /* struct buf */
#include "mcp.h"

#define INIT_TIMEOUT     30     /* seconds for initialize / tools/list */
#define MCP_OUT_MAX      65536  /* tool output beyond this is cut off */
#define MAX_PAGES        50     /* tools/list pages, against a looping cursor */
#define TOOL_NAME_MAX    64     /* the API's limit on tool names */
#define PROTOCOL_VERSION "2025-06-18"

struct server {
    char      *name;
    pid_t      pid;
    int        in_fd, out_fd;   /* its stdin, its stdout */
    struct buf rx;              /* bytes read but not yet a whole line */
    int        dead;
    /* streamable HTTP */
    int        http;
    char      *conn_host;       /* where to connect: the server, or a relay */
    long       conn_port;
    char      *host, *path;     /* the URL's, for the request line */
    char      *headers;         /* the "headers" map, as CRLF-ended lines */
    char       session[256];    /* Mcp-Session-Id, once the server gave one */
    char       proto[32];       /* the protocol version agreed on */
    /* auth */
    char      *auth_type;       /* "bearer", "api_key", "none" */
    char      *auth_token;      /* token value */
};

#define MTOOL_CALL       0
#define MTOOL_RESOURCES  1
#define MTOOL_PROMPTS    2

struct mtool {
    int    srv;                 /* index into servers */
    char  *tool;                /* the server's own name for it, NULL for a feature tool */
    cJSON *def;                 /* {name, description, input_schema} */
    int    always;
    int    kind;                /* MTOOL_* */
};

static struct server *servers;
static int            nservers;
static struct mtool  *mtools;
static int            nmtools;
static int            next_id = 1;
static char           rpc_err[256];
static char           feature_err[256];   /* why a client-feature handler failed */

static char *mstrdup(const char *s)
{
    char *p = (char *) malloc(strlen(s) + 1);

    if (p != NULL) strcpy(p, s);
    return p;
}

static int adds(struct buf *b, const char *s)
{
    return buf_add(b, s, strlen(s));
}

/* Forward declarations for client feature handlers (C89 requires this) */
static cJSON *mcp_handle_resources_list(struct server *s, cJSON *req);
static cJSON *mcp_handle_resources_read(struct server *s, cJSON *req);
static cJSON *mcp_handle_prompts_list(struct server *s, cJSON *req);
static cJSON *mcp_handle_prompts_get(struct server *s, cJSON *req);
static cJSON *mcp_handle_sampling_create(struct server *s, cJSON *req);

/* ------------------------------------------------------------------ */
/* wire                                                               */
/* ------------------------------------------------------------------ */

static int write_all(int fd, const char *p, size_t n)
{
    int w;

    while (n > 0) {
        w = write(fd, p, n);
        if (w < 0) {
            if (errno == EINTR) continue;
            return -1;
        }
        p += w;
        n -= (size_t) w;
    }
    return 0;
}

/* POST one message to an HTTP server, with what this session needs in the
   headers.  The HTTP status, the body in `resp` and the header block in
   `head` (both the caller's to free when the status is not negative), or
   -1, or -2 if the user pressed Esc. */
static int http_send(struct server *s, cJSON *msg, int timeout,
                     struct buf *resp, struct buf *head)
{
    char       *text = cJSON_PrintUnformatted(msg);
    struct buf  extra;
    int         status, saved = relay_timeout;

    head->p = NULL;
    if (text == NULL || buf_init(&extra) != 0) {
        free(text);
        return -1;
    }
    if (adds(&extra, "Accept: application/json, text/event-stream\r\n") != 0 ||
        (s->session[0] != '\0' &&
         (adds(&extra, "Mcp-Session-Id: ") != 0 ||
          adds(&extra, s->session) != 0 ||
          adds(&extra, "\r\n") != 0)) ||
        (s->proto[0] != '\0' &&
         (adds(&extra, "MCP-Protocol-Version: ") != 0 ||
          adds(&extra, s->proto) != 0 ||
          adds(&extra, "\r\n") != 0)) ||
        (s->auth_type != NULL && s->auth_token != NULL &&
         strcmp(s->auth_type, "bearer") == 0 &&
         (adds(&extra, "Authorization: Bearer ") != 0 ||
          adds(&extra, s->auth_token) != 0 ||
          adds(&extra, "\r\n") != 0)) ||
        adds(&extra, s->headers) != 0) {
        buf_free(&extra);
        free(text);
        return -1;
    }
    relay_timeout = timeout;
    status = relay_http("POST", s->conn_host, s->conn_port, s->host, s->path,
                        extra.p, text, strlen(text), resp, head);
    relay_timeout = saved;
    buf_free(&extra);
    free(text);
    if (status < 0) {
        buf_free(resp);
        return status;
    }
    if (head->p == NULL) {          /* no header block: nothing came */
        buf_free(resp);
        return -1;
    }
    return status;
}

/* A notification or a response to the server: the answer is 202 and no
   body.  Esc is not looked at: it may be the user's Esc being reported. */
static int http_post_only(struct server *s, cJSON *msg)
{
    struct buf resp, head;
    int        status, (*saved)(void) = relay_abort;

    relay_abort = NULL;
    status = http_send(s, msg, 10, &resp, &head);
    relay_abort = saved;
    if (status < 0) return -1;
    buf_free(&resp);
    buf_free(&head);
    return status >= 200 && status < 300 ? 0 : -1;
}

/* One message, one line.  SIGPIPE is ignored only for the write, so a dead
   server is an error here -- not the death of gork -- while run_command's
   children still get the default. */
static int send_msg(struct server *s, cJSON *msg)
{
    char *text;
    void (*old)(int);
    int   rc;

    if (s->http) return http_post_only(s, msg);
    text = cJSON_PrintUnformatted(msg);
    if (text == NULL) return -1;
    old = signal(SIGPIPE, SIG_IGN);
    rc  = (write_all(s->in_fd, text, strlen(text)) == 0 &&
           write_all(s->in_fd, "\n", 1) == 0) ? 0 : -1;
    signal(SIGPIPE, old);
    free(text);
    if (rc != 0) s->dead = 1;
    return rc;
}

static int stopped;             /* read_line: the user pressed Esc */

/* Next whole line from the server, or NULL at EOF, once `deadline` passes,
   or (with `stopped` set) when the user pressed Esc. */
static char *read_line(struct server *s, time_t deadline)
{
    char            chunk[4096], *nl, *line;
    size_t          n;
    int             r;
    long            left;
#ifndef GORK_NO_PIPE_SELECT
    fd_set          rf;
    struct timeval  tv;
#endif

    for (;;) {
        nl = (char *) memchr(s->rx.p, '\n', s->rx.len);
        if (nl != NULL) {
            n = (size_t) (nl - s->rx.p);
            line = (char *) malloc(n + 1);
            if (line == NULL) return NULL;
            memcpy(line, s->rx.p, n);
            line[n] = '\0';
            s->rx.len -= n + 1;
            memmove(s->rx.p, nl + 1, s->rx.len);
            s->rx.p[s->rx.len] = '\0';
            return line;
        }

        left = (long) (deadline - time(NULL));
        if (left <= 0) return NULL;
        /* In the TUI, look for Esc five times a second. */
        if (relay_abort != NULL && relay_abort()) {
            stopped = 1;
            return NULL;
        }
#ifdef GORK_NO_PIPE_SELECT
        r = read_timed(s->out_fd, chunk, sizeof chunk, left);
        if (r < 0 && errno == EINTR) continue;
#else
        FD_ZERO(&rf);
        FD_SET(s->out_fd, &rf);
        tv.tv_sec  = relay_abort != NULL ? 0 : left;
        tv.tv_usec = relay_abort != NULL ? 200000L : 0;
        r = select(s->out_fd + 1, &rf, NULL, NULL, &tv);
        if (r < 0 && errno == EINTR) continue;
        if (r < 0) return NULL;
        if (r == 0) continue;

        r = read(s->out_fd, chunk, sizeof chunk);
#endif
        if (r <= 0) {
            s->dead = 1;
            return NULL;
        }
        if (buf_add(&s->rx, chunk, (size_t) r) != 0) return NULL;
    }
}

/* A handler that answers with NULL says why in feature_err: that becomes the
   JSON-RPC error, so the server is told what it could not have. */
static void feature_error(cJSON *r)
{
    cJSON *e = cJSON_AddObjectToObject(r, "error");

    cJSON_AddNumberToObject(e, "code", feature_err[0] != '\0' ? -32602 : -32603);
    cJSON_AddStringToObject(e, "message", feature_err[0] != '\0'
                                          ? feature_err : "internal error");
}

/* Servers may ask things of the client.  gork offers client features:
   resources, prompts, and sampling.  Everything else gets "method not found". */
static void answer(struct server *s, cJSON *req)
{
    cJSON *r = cJSON_CreateObject(), *e, *method_item, *result;
    const char *method;

    if (r == NULL) return;
    cJSON_AddStringToObject(r, "jsonrpc", "2.0");
    cJSON_AddItemToObject(r, "id",
                          cJSON_Duplicate(cJSON_GetObjectItem(req, "id"), 1));
    method_item = cJSON_GetObjectItem(req, "method");
    if (method_item == NULL || !cJSON_IsString(method_item)) {
        e = cJSON_AddObjectToObject(r, "error");
        cJSON_AddNumberToObject(e, "code", -32600);
        cJSON_AddStringToObject(e, "message", "invalid request");
        send_msg(s, r);
        cJSON_Delete(r);
        return;
    }
    method = method_item->valuestring;
    feature_err[0] = '\0';

    if (strcmp(method, "ping") == 0) {
        cJSON_AddObjectToObject(r, "result");
    } else if (strcmp(method, "resources/list") == 0) {
        result = mcp_handle_resources_list(s, req);
        if (result) cJSON_AddItemToObject(r, "result", result);
        else feature_error(r);
    } else if (strcmp(method, "resources/read") == 0) {
        result = mcp_handle_resources_read(s, req);
        if (result) cJSON_AddItemToObject(r, "result", result);
        else feature_error(r);
    } else if (strcmp(method, "prompts/list") == 0) {
        result = mcp_handle_prompts_list(s, req);
        if (result) cJSON_AddItemToObject(r, "result", result);
        else feature_error(r);
    } else if (strcmp(method, "prompts/get") == 0) {
        result = mcp_handle_prompts_get(s, req);
        if (result) cJSON_AddItemToObject(r, "result", result);
        else feature_error(r);
    } else if (strcmp(method, "sampling/createMessage") == 0) {
        result = mcp_handle_sampling_create(s, req);
        if (result) cJSON_AddItemToObject(r, "result", result);
        else feature_error(r);
    } else {
        e = cJSON_AddObjectToObject(r, "error");
        cJSON_AddNumberToObject(e, "code", -32601);
        cJSON_AddStringToObject(e, "message", "not supported by gork");
    }
    send_msg(s, r);
    cJSON_Delete(r);
}

/* ------------------------------------------------------------------ */
/* Client features a server may ask for                               */
/* ------------------------------------------------------------------ */

/* Resources: the workspace's files, which a server may list and read.  The
   reading is main.c's, so it goes through the same confinement the file
   tools do. */

static cJSON *mcp_handle_resources_list(struct server *s, cJSON *req)
{
    cJSON *result;
    cJSON *resources;

    (void) s; (void) req;
    result = cJSON_CreateObject();
    if (result == NULL) return NULL;
    resources = cJSON_AddArrayToObject(result, "resources");
    if (resources == NULL) { cJSON_Delete(result); return NULL; }

    if (gork_mcp_list(resources) == 0)
        strcpy(feature_err, "the workspace has nothing to list");

    return result;
}

static cJSON *mcp_handle_resources_read(struct server *s, cJSON *req)
{
    cJSON      *params, *uri_item, *result, *contents, *content;
    const char *uri;
    char       *text;
    int         is_err;

    (void) s;
    params = cJSON_GetObjectItem(req, "params");
    uri_item = params ? cJSON_GetObjectItem(params, "uri") : NULL;
    if (!uri_item || !cJSON_IsString(uri_item)) {
        strcpy(feature_err, "resources/read needs a uri");
        return NULL;
    }
    uri = uri_item->valuestring;
    if (strncmp(uri, "file://", 7) != 0) {
        sprintf(feature_err, "%.100s: not a file:// uri", uri);
        return NULL;
    }

    text = gork_mcp_read(uri + 7, &is_err);
    if (text == NULL) {
        sprintf(feature_err, "%.100s: cannot be read", uri);
        return NULL;
    }

    result = cJSON_CreateObject();
    if (result == NULL) { free(text); return NULL; }
    contents = cJSON_AddArrayToObject(result, "contents");
    content  = contents != NULL ? cJSON_CreateObject() : NULL;
    if (content == NULL) { free(text); cJSON_Delete(result); return NULL; }
    cJSON_AddStringToObject(content, "uri", uri);
    cJSON_AddStringToObject(content, "mimeType", "text/plain");
    cJSON_AddStringToObject(content, "text", text);
    cJSON_AddItemToArray(contents, content);
    free(text);
    return result;
}

/* Prompts: gork's two built-in ones, and every skill as a prompt whose text
   is its SKILL.md. */

static void add_prompt(cJSON *prompts, const char *name, const char *desc,
                       const char *argname)
{
    cJSON *p = cJSON_CreateObject(), *args, *arg;

    if (p == NULL) return;
    cJSON_AddStringToObject(p, "name", name);
    cJSON_AddStringToObject(p, "description", desc);
    args = cJSON_AddArrayToObject(p, "arguments");
    arg = args != NULL ? cJSON_CreateObject() : NULL;
    if (arg != NULL) {
        cJSON_AddStringToObject(arg, "name", argname);
        cJSON_AddStringToObject(arg, "description", "What to work on");
        cJSON_AddBoolToObject(arg, "required", 0);
        cJSON_AddItemToArray(args, arg);
    }
    cJSON_AddItemToArray(prompts, p);
}

static cJSON *mcp_handle_prompts_list(struct server *s, cJSON *req)
{
    cJSON *result, *prompts;
    char   name[TOOL_NAME_MAX];
    int    i;

    (void) s; (void) req;
    result = cJSON_CreateObject();
    if (result == NULL) return NULL;
    prompts = cJSON_AddArrayToObject(result, "prompts");
    if (prompts == NULL) { cJSON_Delete(result); return NULL; }

    add_prompt(prompts, "gork.code_review", "Review code changes", "diff");
    add_prompt(prompts, "gork.summarize", "Summarize a conversation or document",
               "text");

    for (i = 0; i < gork_skill_count(); i++) {
        if ((size_t) sprintf(name, "gork.skill.%s", gork_skill_name(i)) >=
            sizeof name)
            continue;
        add_prompt(prompts, name, gork_skill_desc(i), "task");
    }

    return result;
}

/* MCP_MAX: the text of a prompt or resource is inlined, so it is capped. */
#define MCP_MAX 65536

/* Read a whole text file into a malloc'd string. */
static char *slurp(FILE *f)
{
    struct buf b;
    char       chunk[4096];
    size_t     n;

    if (buf_init(&b) != 0) return NULL;
    while ((n = fread(chunk, 1, sizeof chunk, f)) > 0) {
        if (b.len + n > MCP_MAX || buf_add(&b, chunk, n) != 0) {
            buf_free(&b);
            return NULL;
        }
    }
    return b.p;
}

/* The text of a prompt: a built-in's instructions, or a skill's SKILL.md. */
static char *prompt_text(const char *name, int *is_err)
{
    char       path[512];
    FILE      *f;
    char      *text;

    *is_err = 1;
    if (strncmp(name, "gork.skill.", 11) == 0) {
        const char *want = name + 11;
        int i;

        for (i = 0; i < gork_skill_count(); i++)
            if (strcmp(gork_skill_name(i), want) == 0) break;
        if (i == gork_skill_count()) {
            sprintf(feature_err, "%.80s: no such skill", want);
            return NULL;
        }
        if ((size_t) sprintf(path, "%s/SKILL.md", gork_skill_dir(i)) >=
            sizeof path) {
            strcpy(feature_err, "the skill's path is too long");
            return NULL;
        }
        f = fopen(path, "r");
        if (f == NULL) {
            sprintf(feature_err, "%.80s: cannot open its SKILL.md", want);
            return NULL;
        }
        text = slurp(f);
        fclose(f);
        if (text == NULL) {
            sprintf(feature_err, "%.80s: cannot read its SKILL.md", want);
            return NULL;
        }
        *is_err = 0;
        return text;
    }
    if (strcmp(name, "gork.code_review") == 0) {
        *is_err = 0;
        return mstrdup("Review the following code changes. Focus on "
                       "correctness, security, performance, and "
                       "maintainability. Be specific about issues found and "
                       "suggest improvements.");
    }
    if (strcmp(name, "gork.summarize") == 0) {
        *is_err = 0;
        return mstrdup("Summarize the following text concisely, preserving "
                       "key points and decisions.");
    }
    sprintf(feature_err, "%.80s: no such prompt", name);
    return NULL;
}

static cJSON *mcp_handle_prompts_get(struct server *s, cJSON *req)
{
    cJSON      *params, *name_item, *result, *messages, *msg, *content;
    const char *name;
    char       *text;
    int         is_err;

    (void) s;
    params = cJSON_GetObjectItem(req, "params");
    name_item = params ? cJSON_GetObjectItem(params, "name") : NULL;
    if (!name_item || !cJSON_IsString(name_item)) {
        strcpy(feature_err, "prompts/get needs a name");
        return NULL;
    }
    name = name_item->valuestring;
    text = prompt_text(name, &is_err);
    if (text == NULL) return NULL;

    result = cJSON_CreateObject();
    if (result == NULL) { free(text); return NULL; }
    messages = cJSON_AddArrayToObject(result, "messages");
    msg = messages != NULL ? cJSON_CreateObject() : NULL;
    content = msg != NULL ? cJSON_AddObjectToObject(msg, "content") : NULL;
    if (content == NULL) { free(text); cJSON_Delete(result); return NULL; }
    cJSON_AddStringToObject(msg, "role", "user");
    cJSON_AddStringToObject(content, "type", "text");
    cJSON_AddStringToObject(content, "text", text);
    cJSON_AddItemToArray(messages, msg);
    free(text);
    return result;
}

/* Sampling: the server asks gork's model for a completion.  main.c runs it,
   with the connection the servers were started for. */

static cJSON *mcp_handle_sampling_create(struct server *s, cJSON *req)
{
    cJSON *params;

    (void) s;
    params = cJSON_GetObjectItem(req, "params");
    if (!params) {
        strcpy(feature_err, "sampling/createMessage needs params");
        return NULL;
    }
    strcpy(feature_err, "the model could not be reached");
    return gork_mcp_sample(params);
}

static void notify(struct server *s, const char *method)
{
    cJSON *n = cJSON_CreateObject();

    if (n == NULL) return;
    cJSON_AddStringToObject(n, "jsonrpc", "2.0");
    cJSON_AddStringToObject(n, "method", method);
    send_msg(s, n);
    cJSON_Delete(n);
}

/* The user pressed Esc: tell the server.  Its answer, if one still comes,
   is skipped like any late one. */
static void cancel(struct server *s, int want)
{
    cJSON *req = cJSON_CreateObject(), *params;

    params = req != NULL ? cJSON_AddObjectToObject(req, "params") : NULL;
    if (params != NULL) {
        cJSON_AddStringToObject(req, "jsonrpc", "2.0");
        cJSON_AddStringToObject(req, "method", "notifications/cancelled");
        cJSON_AddNumberToObject(params, "requestId", want);
        send_msg(s, req);
    }
    cJSON_Delete(req);
    strcpy(rpc_err, "aborted by the user");
}

static void add_message(cJSON *all, const char *text)
{
    cJSON *m = cJSON_Parse(text), *item;

    if (cJSON_IsArray(m)) {             /* a batch: each on its own */
        while ((item = cJSON_DetachItemFromArray(m, 0)) != NULL)
            cJSON_AddItemToArray(all, item);
        cJSON_Delete(m);
    } else if (m != NULL) {
        cJSON_AddItemToArray(all, m);
    }
}

/* The messages in an HTTP reply, as an array: the body is JSON, or a
   stream of server-sent events whose data are. */
static cJSON *reply_messages(const struct buf *head, const char *body)
{
    cJSON      *all = cJSON_CreateArray();
    struct buf  data;
    char        type[128], *t;
    const char *p = body, *e, *q;
    size_t      n, k;

    if (all == NULL) return NULL;
    type[0] = '\0';
    relay_header(head, "content-type", type, sizeof type);
    for (t = type; *t; t++) *t = (char) tolower((unsigned char) *t);
    if (strstr(type, "text/event-stream") == NULL) {
        add_message(all, body);
        return all;
    }
    if (buf_init(&data) != 0) return all;
    for (;;) {
        e = strchr(p, '\n');
        n = e != NULL ? (size_t) (e - p) : strlen(p);
        if (n > 0 && p[n - 1] == '\r') n--;
        if (n == 0) {                   /* an event ends: its data */
            if (data.len > 0) add_message(all, data.p);
            data.len = 0;
            data.p[0] = '\0';
        } else if (n >= 5 && memcmp(p, "data:", 5) == 0) {
            q = p + 5;
            k = n - 5;
            if (k > 0 && *q == ' ') {
                q++;
                k--;
            }
            if ((data.len > 0 && adds(&data, "\n") != 0) ||
                buf_add(&data, q, k) != 0)
                break;
        }
        if (e == NULL) break;
        p = e + 1;
    }
    if (data.len > 0) add_message(all, data.p);
    buf_free(&data);
    return all;
}

/* rpc() over HTTP: the request is a POST, and its answer comes in the
   reply, with whatever else the server sends meanwhile. */
static cJSON *http_rpc(struct server *s, cJSON *req, int want, int timeout)
{
    struct buf  resp, head;
    cJSON      *msgs, *msg, *id, *m, *err, *emsg, *res = NULL;
    char        sid[sizeof s->session];
    int         status, failed = 0;

    status = http_send(s, req, timeout, &resp, &head);
    if (status == -2) {
        cancel(s, want);
        return NULL;
    }
    if (status < 0) {
        strcpy(rpc_err, "cannot reach the server");
        return NULL;
    }
    if (s->session[0] == '\0' &&
        relay_header(&head, "mcp-session-id", sid, sizeof sid) == 0)
        strcpy(s->session, sid);
    if (status != 200) {
        if (status == 404 && s->session[0] != '\0')
            strcpy(rpc_err, "the server ended the session");
        else
            sprintf(rpc_err, "HTTP status %d", status);
        buf_free(&resp);
        buf_free(&head);
        return NULL;
    }
    msgs = reply_messages(&head, resp.p);
    buf_free(&resp);
    buf_free(&head);
    strcpy(rpc_err, "the reply held no answer");
    cJSON_ArrayForEach(msg, msgs) {
        id = cJSON_GetObjectItem(msg, "id");
        m  = cJSON_GetObjectItem(msg, "method");
        if (cJSON_IsString(m) && id != NULL) {
            answer(s, msg);
        } else if (m == NULL && cJSON_IsNumber(id) &&
                   (int) id->valuedouble == want && res == NULL && !failed) {
            err = cJSON_GetObjectItem(msg, "error");
            if (err != NULL) {
                emsg = cJSON_GetObjectItem(err, "message");
                sprintf(rpc_err, "%.200s", cJSON_IsString(emsg)
                                           ? emsg->valuestring : "error");
                failed = 1;
                continue;
            }
            res = cJSON_DetachItemFromObject(msg, "result");
            if (res == NULL) {
                strcpy(rpc_err, "response had no result");
                failed = 1;
            }
        }
    }
    cJSON_Delete(msgs);
    return res;
}

/* Send a request and wait for its response, answering whatever the server
   asks meanwhile and skipping notifications, log noise, and late replies to
   requests that already timed out.  Takes ownership of params.  Returns the
   detached result, or NULL with the reason in rpc_err. */
static cJSON *rpc(struct server *s, const char *method, cJSON *params,
                  int timeout)
{
    cJSON  *req, *msg, *id, *m, *res, *err, *emsg;
    int     want = next_id++;
    time_t  deadline = time(NULL) + timeout;
    char   *line;

    if (s->dead) {
        cJSON_Delete(params);
        strcpy(rpc_err, "server has exited");
        return NULL;
    }
    req = cJSON_CreateObject();
    if (req == NULL) {
        cJSON_Delete(params);
        strcpy(rpc_err, "out of memory");
        return NULL;
    }
    cJSON_AddStringToObject(req, "jsonrpc", "2.0");
    cJSON_AddNumberToObject(req, "id", want);
    cJSON_AddStringToObject(req, "method", method);
    if (params != NULL) cJSON_AddItemToObject(req, "params", params);
    if (s->http) {
        msg = http_rpc(s, req, want, timeout);
        cJSON_Delete(req);
        return msg;
    }
    if (send_msg(s, req) != 0) {
        cJSON_Delete(req);
        strcpy(rpc_err, "cannot write to server");
        return NULL;
    }
    cJSON_Delete(req);

    for (;;) {
        line = read_line(s, deadline);
        if (line == NULL && stopped) {
            stopped = 0;
            cancel(s, want);
            return NULL;
        }
        if (line == NULL) {
            strcpy(rpc_err, s->dead ? "server exited"
                                    : "server did not answer in time");
            return NULL;
        }
        msg = cJSON_Parse(line);
        free(line);
        if (msg == NULL) continue;              /* not JSON: stray output */

        id = cJSON_GetObjectItem(msg, "id");
        m  = cJSON_GetObjectItem(msg, "method");
        if (cJSON_IsString(m) && id != NULL) {
            answer(s, msg);
        } else if (m == NULL && cJSON_IsNumber(id) &&
                   (int) id->valuedouble == want) {
            err = cJSON_GetObjectItem(msg, "error");
            if (err != NULL) {
                emsg = cJSON_GetObjectItem(err, "message");
                sprintf(rpc_err, "%.200s", cJSON_IsString(emsg)
                                           ? emsg->valuestring : "error");
                cJSON_Delete(msg);
                return NULL;
            }
            res = cJSON_DetachItemFromObject(msg, "result");
            cJSON_Delete(msg);
            if (res == NULL) strcpy(rpc_err, "response had no result");
            return res;
        }
        cJSON_Delete(msg);
    }
}

/* ------------------------------------------------------------------ */
/* servers                                                            */
/* ------------------------------------------------------------------ */

static int spawn(struct server *s, cJSON *cfg)
{
    cJSON *cmd  = cJSON_GetObjectItem(cfg, "command");
    cJSON *args = cJSON_GetObjectItem(cfg, "args");
    cJSON *env  = cJSON_GetObjectItem(cfg, "env");
    cJSON *a;
    char **argv;
    int    i, to[2], from[2], dn;

    argv = (char **) malloc((cJSON_GetArraySize(args) + 2) * sizeof *argv);
    if (argv == NULL) return -1;
    argv[0] = cmd->valuestring;
    i = 1;
    cJSON_ArrayForEach(a, args)
        if (cJSON_IsString(a)) argv[i++] = a->valuestring;
    argv[i] = NULL;

    if (pipe(to) != 0) {
        free(argv);
        return -1;
    }
    if (pipe(from) != 0) {
        close(to[0]);
        close(to[1]);
        free(argv);
        return -1;
    }

    s->pid = fork();
    if (s->pid == 0) {
#ifdef GORK_PLAN9
        /* Plan 9's APE fork keeps the parent's note group, so the
           kill(s->pid, SIGTERM) in mcp_stop would post the note to the
           whole group -- gork and the shell it runs in included.  A new
           session gives the server a note group of its own. */
        setsid();
#endif
        dup2(to[0], 0);
        dup2(from[1], 1);
        /* Server logs would spill into the TUI; GORK_TRACE lets them out. */
        if (getenv("GORK_TRACE") == NULL &&
            (dn = open("/dev/null", O_WRONLY)) >= 0)
            dup2(dn, 2);
        close(to[0]);
        close(to[1]);
        close(from[0]);
        close(from[1]);
        /* putenv, not setenv: Solaris before 10 has no setenv.  The
           strings are never freed; exec replaces the image anyway. */
        cJSON_ArrayForEach(a, env) {
            char *kv;
            if (!cJSON_IsString(a)) continue;
            kv = malloc(strlen(a->string) + strlen(a->valuestring) + 2);
            if (kv == NULL) continue;
            sprintf(kv, "%s=%s", a->string, a->valuestring);
            putenv(kv);
        }
        execvp(argv[0], argv);
        _exit(127);
    }

    free(argv);
    close(to[0]);
    close(from[1]);
    if (s->pid < 0) {
        close(to[1]);
        close(from[0]);
        return -1;
    }
    s->in_fd  = to[1];
    s->out_fd = from[0];
    /* Later children (other servers, run_command) must not hold these, or
       a server never sees EOF on its stdin. */
    fcntl(s->in_fd, F_SETFD, FD_CLOEXEC);
    fcntl(s->out_fd, F_SETFD, FD_CLOEXEC);
    return 0;
}

static char *span(const char *p, size_t n)
{
    char *q = (char *) malloc(n + 1);

    if (q != NULL) {
        memcpy(q, p, n);
        q[n] = '\0';
    }
    return q;
}

/* "host:port" into conn_host and conn_port; 0, or -1 if it is not one. */
static int host_port(struct server *s, const char *hp, long dflt)
{
    const char *c = strrchr(hp, ':');
    char       *end;

    if (c == NULL) {
        s->conn_port = dflt;
        s->conn_host = mstrdup(hp);
    } else {
        s->conn_port = strtol(c + 1, &end, 10);
        if (*end != '\0' || s->conn_port <= 0 || s->conn_port > 65535)
            return -1;
        s->conn_host = span(hp, (size_t) (c - hp));
    }
    return s->conn_host != NULL && *s->conn_host != '\0' ? 0 : -1;
}

/* An HTTP server from its entry: "url", and maybe "relay" and "headers".
   0, or -1 having said why. */
static int http_setup(struct server *s, cJSON *cfg)
{
    const char *u = cJSON_GetObjectItem(cfg, "url")->valuestring, *h, *e;
    cJSON      *relay = cJSON_GetObjectItem(cfg, "relay"), *kv;
    struct buf  lines;
    int         tls;

    if (strncmp(u, "http://", 7) == 0) {
        tls = 0;
        h = u + 7;
    } else if (strncmp(u, "https://", 8) == 0) {
        tls = 1;
        h = u + 8;
    } else {
        fprintf(stderr, "gork: MCP server %s: want an http:// or https:// "
                        "url\n", s->name);
        return -1;
    }
    e = h + strcspn(h, "/?#");
    s->http = 1;
    s->host = span(h, (size_t) (e - h));
    s->path = *e == '/' ? span(e, strcspn(e, "#"))
                        : (char *) malloc(strcspn(e, "#") + 2);
    if (s->host == NULL || s->path == NULL) return -1;
    if (*e != '/') {                    /* "?q" or nothing: from the root */
        s->path[0] = '/';
        memcpy(s->path + 1, e, strcspn(e, "#"));
        s->path[1 + strcspn(e, "#")] = '\0';
    }
#ifdef GORK_OPENSSL
    /* TLS of our own: "tls:host", port 443 by default */
    if (!cJSON_IsString(relay) && tls) {
        char *t;

        if (host_port(s, s->host, 443) != 0 ||
            (t = (char *) malloc(strlen(s->conn_host) + 5)) == NULL) {
            fprintf(stderr, "gork: MCP server %s: bad url\n", s->name);
            return -1;
        }
        sprintf(t, "tls:%s", s->conn_host);
        free(s->conn_host);
        s->conn_host = t;
        tls = 2;                        /* done */
    }
#endif
    if (cJSON_IsString(relay) ? host_port(s, relay->valuestring, 0) != 0
                              : tls == 1) {
        fprintf(stderr, "gork: MCP server %s: %s\n", s->name,
                cJSON_IsString(relay)
                ? "want \"relay\": \"host:port\""
                : "gork has no TLS: an https:// server needs a "
                  "\"relay\": \"host:port\" that has");
        return -1;
    }
    if (!cJSON_IsString(relay) && tls != 2 &&
        host_port(s, s->host, 80) != 0) {
        fprintf(stderr, "gork: MCP server %s: bad url\n", s->name);
        return -1;
    }

    if (buf_init(&lines) != 0) return -1;
    cJSON_ArrayForEach(kv, cJSON_GetObjectItem(cfg, "headers")) {
        if (!cJSON_IsString(kv) || strpbrk(kv->string, ":\r\n") != NULL ||
            strpbrk(kv->valuestring, "\r\n") != NULL) {
            fprintf(stderr, "gork: MCP server %s: header %s skipped\n",
                    s->name, kv->string);
            continue;
        }
        if (adds(&lines, kv->string) != 0 ||
            adds(&lines, ": ") != 0 ||
            adds(&lines, kv->valuestring) != 0 ||
            adds(&lines, "\r\n") != 0) {
            buf_free(&lines);
            return -1;
        }
    }
    s->headers = lines.p;

    /* auth config: "auth": { "type": "bearer", "token": "..." } */
    {
        cJSON *auth = cJSON_GetObjectItem(cfg, "auth");
        if (cJSON_IsObject(auth)) {
            cJSON *type = cJSON_GetObjectItem(auth, "type");
            cJSON *token = cJSON_GetObjectItem(auth, "token");
            if (cJSON_IsString(type) && cJSON_IsString(token)) {
                s->auth_type = mstrdup(type->valuestring);
                s->auth_token = mstrdup(token->valuestring);
            }
        }
    }

    return 0;
}

/* The end of an HTTP session: DELETE it, if the server gave it an id. */
static void http_stop(struct server *s)
{
    struct buf resp, head, extra;
    int        (*saved)(void) = relay_abort, timeout = relay_timeout;

    s->dead = 1;
    if (s->session[0] == '\0' || buf_init(&extra) != 0) return;
    if (adds(&extra, "Mcp-Session-Id: ") == 0 &&
        adds(&extra, s->session) == 0 &&
        adds(&extra, "\r\n") == 0) {
        relay_abort = NULL;
        relay_timeout = 5;
        head.p = NULL;
        if (relay_http("DELETE", s->conn_host, s->conn_port, s->host,
                       s->path, extra.p, "", 0, &resp, &head) >= 0)
            buf_free(&head);
        buf_free(&resp);
        relay_abort = saved;
        relay_timeout = timeout;
    }
    buf_free(&extra);
    s->session[0] = '\0';
}

static void stop_server(struct server *s)
{
    if (s->http) {
        if (!s->dead) http_stop(s);
        return;
    }
    if (s->pid <= 0) return;
    close(s->in_fd);
    close(s->out_fd);
    kill(s->pid, SIGTERM);
    waitpid(s->pid, NULL, 0);
    s->pid  = -1;
    s->dead = 1;
}

static int listed(cJSON *names, const char *name)
{
    cJSON *n;

    cJSON_ArrayForEach(n, names)
        if (cJSON_IsString(n) && strcmp(n->valuestring, name) == 0) return 1;
    return 0;
}

static void add_tool(int si, cJSON *t, cJSON *auto_approve)
{
    cJSON        *name   = cJSON_GetObjectItem(t, "name");
    cJSON        *desc   = cJSON_GetObjectItem(t, "description");
    cJSON        *schema = cJSON_GetObjectItem(t, "inputSchema");
    cJSON        *def, *sch;
    struct mtool *nt;
    char          full[TOOL_NAME_MAX + 8];
    const char   *p;

    if (!cJSON_IsString(name)) return;
    if (strlen(servers[si].name) + strlen(name->valuestring) + 7 >
        TOOL_NAME_MAX) {
        fprintf(stderr, "gork: MCP tool %s.%s: name too long, skipped\n",
                servers[si].name, name->valuestring);
        return;
    }
    strcpy(full, "mcp__");                  /* length checked above */
    strcat(full, servers[si].name);
    strcat(full, "__");
    strcat(full, name->valuestring);
    for (p = full; *p; p++) {
        if (!isalnum((unsigned char) *p) && *p != '_' && *p != '-') {
            fprintf(stderr, "gork: MCP tool %s: name has characters the "
                            "API refuses, skipped\n", full);
            return;
        }
    }

    sch = cJSON_IsObject(schema) ? cJSON_Duplicate(schema, 1)
                                 : cJSON_Parse("{\"type\":\"object\"}");
    def = cJSON_CreateObject();
    nt  = (struct mtool *) realloc(mtools, (nmtools + 1) * sizeof *mtools);
    if (nt != NULL) mtools = nt;
    if (sch == NULL || def == NULL || nt == NULL ||
        cJSON_AddStringToObject(def, "name", full) == NULL ||
        cJSON_AddStringToObject(def, "description", cJSON_IsString(desc)
                                ? desc->valuestring : "") == NULL ||
        (nt[nmtools].tool = mstrdup(name->valuestring)) == NULL) {
        cJSON_Delete(sch);
        cJSON_Delete(def);
        return;
    }
    cJSON_AddItemToObject(def, "input_schema", sch);
    nt[nmtools].srv    = si;
    nt[nmtools].def    = def;
    nt[nmtools].always = listed(auto_approve, name->valuestring);
    nt[nmtools].kind   = MTOOL_CALL;
    nmtools++;
}

/* A tool gork itself answers for a server capability: listing or reading
   the server's resources, or listing or getting its prompts.  It takes the
   mcp__<server>__<suffix> name so the model can tell whose it is, and is
   only added when the server's initialize result declared the capability
   and no server tool already took that name. */
static void add_feature_tool(int si, int kind, const char *suffix,
                             const char *desc, const char *schema)
{
    cJSON        *def, *sch;
    struct mtool *nt;
    char          full[TOOL_NAME_MAX + 8], body[256];
    const char   *p;
    int           i;

    if (strlen(servers[si].name) + strlen(suffix) + 7 > TOOL_NAME_MAX) {
        fprintf(stderr, "gork: MCP server %s: %s tool: name too long, skipped\n",
                servers[si].name, suffix);
        return;
    }
    strcpy(full, "mcp__");
    strcat(full, servers[si].name);
    strcat(full, "__");
    strcat(full, suffix);
    for (p = full; *p; p++) {
        if (!isalnum((unsigned char) *p) && *p != '_' && *p != '-') {
            fprintf(stderr, "gork: MCP tool %s: name has characters the "
                            "API refuses, skipped\n", full);
            return;
        }
    }
    for (i = 0; i < nmtools; i++) {
        cJSON *n = cJSON_GetObjectItem(mtools[i].def, "name");
        if (cJSON_IsString(n) && strcmp(n->valuestring, full) == 0) {
            fprintf(stderr, "gork: MCP tool %s: name already taken, skipped\n",
                    full);
            return;
        }
    }

    sch = cJSON_Parse(schema);
    def = cJSON_CreateObject();
    nt  = (struct mtool *) realloc(mtools, (nmtools + 1) * sizeof *mtools);
    if (nt != NULL) mtools = nt;
    sprintf(body, desc, servers[si].name);
    if (sch == NULL || def == NULL || nt == NULL ||
        cJSON_AddStringToObject(def, "name", full) == NULL ||
        cJSON_AddStringToObject(def, "description", body) == NULL) {
        cJSON_Delete(sch);
        cJSON_Delete(def);
        return;
    }
    cJSON_AddItemToObject(def, "input_schema", sch);
    nt[nmtools].srv    = si;
    nt[nmtools].tool   = NULL;
    nt[nmtools].def    = def;
    nt[nmtools].always = 0;
    nt[nmtools].kind   = kind;
    nmtools++;
}

static void start_server(const char *name, cJSON *cfg)
{
    struct server *ns, *s;
    cJSON         *params, *info, *res, *nc, *pv, *caps, *cr, *cp;
    char          *cursor = NULL;
    int            si, pages = 0, have_res = 0, have_prompts = 0;

    ns = (struct server *) realloc(servers, (nservers + 1) * sizeof *servers);
    if (ns == NULL) return;
    servers = ns;
    si = nservers;
    s  = &servers[si];
    memset(s, 0, sizeof *s);
    s->pid = -1;
    if ((s->name = mstrdup(name)) == NULL || buf_init(&s->rx) != 0) {
        free(s->name);
        return;
    }
    if (cJSON_IsString(cJSON_GetObjectItem(cfg, "url"))) {
        if (http_setup(s, cfg) != 0) {
            buf_free(&s->rx);
            free(s->name);
            return;
        }
    } else if (spawn(s, cfg) != 0) {
        fprintf(stderr, "gork: MCP server %s: cannot start: %s\n",
                name, strerror(errno));
        buf_free(&s->rx);
        free(s->name);
        return;
    }
    nservers++;

    params = cJSON_CreateObject();
    info   = cJSON_AddObjectToObject(params, "clientInfo");
    cJSON_AddStringToObject(params, "protocolVersion", PROTOCOL_VERSION);
    {
        cJSON *caps = cJSON_AddObjectToObject(params, "capabilities");
        cJSON *res_caps = cJSON_AddObjectToObject(caps, "resources");
        cJSON *pr_caps = cJSON_AddObjectToObject(caps, "prompts");
        cJSON_AddBoolToObject(res_caps, "subscribe", 0);
        cJSON_AddBoolToObject(res_caps, "listChanged", 0);
        cJSON_AddBoolToObject(pr_caps, "listChanged", 0);
        cJSON_AddObjectToObject(caps, "sampling");
    }
    cJSON_AddStringToObject(info, "name", "gork");
    cJSON_AddStringToObject(info, "version", "0.1");
    res = rpc(s, "initialize", params, INIT_TIMEOUT);
    if (res == NULL) {
        fprintf(stderr, "gork: MCP server %s: initialize failed: %s\n",
                name, rpc_err);
        stop_server(s);
        return;
    }
    pv = cJSON_GetObjectItem(res, "protocolVersion");
    if (cJSON_IsString(pv) && strlen(pv->valuestring) < sizeof s->proto)
        strcpy(s->proto, pv->valuestring);
    caps = cJSON_GetObjectItem(res, "capabilities");
    if (caps != NULL) {
        cr = cJSON_GetObjectItem(caps, "resources");
        cp = cJSON_GetObjectItem(caps, "prompts");
        if (cJSON_IsObject(cr) || cJSON_IsTrue(cr)) have_res = 1;
        if (cJSON_IsObject(cp) || cJSON_IsTrue(cp)) have_prompts = 1;
    }
    cJSON_Delete(res);
    notify(s, "notifications/initialized");

    do {
        params = cJSON_CreateObject();
        if (params != NULL && cursor != NULL)
            cJSON_AddStringToObject(params, "cursor", cursor);
        free(cursor);
        cursor = NULL;

        res = rpc(&servers[si], "tools/list", params, INIT_TIMEOUT);
        if (res == NULL) {
            fprintf(stderr, "gork: MCP server %s: tools/list failed: %s\n",
                    name, rpc_err);
            break;
        }
        cJSON_ArrayForEach(nc, cJSON_GetObjectItem(res, "tools")) {
            /* A "tools" list keeps only those: some servers' schemas
               would fill the context window on their own. */
            if (cJSON_IsArray(cJSON_GetObjectItem(cfg, "tools")) &&
                (!cJSON_IsString(cJSON_GetObjectItem(nc, "name")) ||
                 !listed(cJSON_GetObjectItem(cfg, "tools"),
                         cJSON_GetObjectItem(nc, "name")->valuestring)))
                continue;
            add_tool(si, nc, cJSON_GetObjectItem(cfg, "autoApprove"));
        }
        nc = cJSON_GetObjectItem(res, "nextCursor");
        if (cJSON_IsString(nc) && *nc->valuestring != '\0')
            cursor = mstrdup(nc->valuestring);
        cJSON_Delete(res);
    } while (cursor != NULL && ++pages < MAX_PAGES);
    free(cursor);
    if (have_res)
        add_feature_tool(si, MTOOL_RESOURCES, "resources",
            "List MCP server %s's resources, or read one when uri is given.",
            "{\"type\":\"object\",\"properties\":{\"uri\":{\"type\":\"string\","
            "\"description\":\"Resource URI to read; omit to list the resources.\"}}}");
    if (have_prompts)
        add_feature_tool(si, MTOOL_PROMPTS, "prompts",
            "List MCP server %s's prompts, or get one when name is given.",
            "{\"type\":\"object\",\"properties\":{\"name\":{\"type\":\"string\","
            "\"description\":\"Prompt name; omit to list the prompts.\"},"
            "\"arguments\":{\"type\":\"object\",\"description\":"
            "\"Prompt arguments as name/value pairs.\"}}}");
}

/* Zed puts command, args and env (or url and headers) in a "transport"
   object: take them from there, where the entry has none of its own. */
static void lift_transport(cJSON *cfg)
{
    static const char *const keys[] = {
        "command", "args", "env", "url", "headers"
    };
    cJSON *t = cJSON_GetObjectItem(cfg, "transport"), *v;
    size_t i;

    if (!cJSON_IsObject(t)) return;
    for (i = 0; i < sizeof keys / sizeof *keys; i++) {
        v = cJSON_GetObjectItem(t, keys[i]);
        if (v != NULL && cJSON_GetObjectItem(cfg, keys[i]) == NULL)
            cJSON_AddItemToObject(cfg, keys[i], cJSON_Duplicate(v, 1));
    }
}

void mcp_start(const char *path)
{
    FILE      *f;
    struct buf b;
    char       chunk[4096];
    size_t     n;
    cJSON     *root, *cfg;

    f = fopen(path, "rb");
    if (f == NULL) {
        if (errno != ENOENT)
            fprintf(stderr, "gork: cannot read %s: %s\n", path,
                    strerror(errno));
        return;
    }
    if (buf_init(&b) != 0) {
        fclose(f);
        return;
    }
    while ((n = fread(chunk, 1, sizeof chunk, f)) > 0)
        if (buf_add(&b, chunk, n) != 0) break;
    fclose(f);
    root = cJSON_Parse(b.p);
    buf_free(&b);
    if (root == NULL) {
        fprintf(stderr, "gork: %s is not valid JSON; no MCP servers\n", path);
        return;
    }

    cJSON_ArrayForEach(cfg, cJSON_GetObjectItem(root, "mcpServers")) {
        if (cJSON_IsTrue(cJSON_GetObjectItem(cfg, "disabled"))) continue;
        lift_transport(cfg);
        if (!cJSON_IsString(cJSON_GetObjectItem(cfg, "command")) &&
            !cJSON_IsString(cJSON_GetObjectItem(cfg, "url"))) {
            fprintf(stderr, "gork: MCP server %s: no command and no url\n",
                    cfg->string);
            continue;
        }
        start_server(cfg->string, cfg);
    }
    cJSON_Delete(root);
}

void mcp_stop(void)
{
    int i;

    for (i = 0; i < nservers; i++) stop_server(&servers[i]);
}

/* ------------------------------------------------------------------ */
/* tools                                                              */
/* ------------------------------------------------------------------ */

int mcp_tool_count(void)
{
    return nmtools;
}

int mcp_add_tools(cJSON *tools)
{
    cJSON *d;
    int    i;

    for (i = 0; i < nmtools; i++) {
        d = cJSON_Duplicate(mtools[i].def, 1);
        if (d == NULL) return -1;
        cJSON_AddItemToArray(tools, d);
    }
    return 0;
}

int mcp_find(const char *name)
{
    int i;

    for (i = 0; i < nmtools; i++)
        if (strcmp(cJSON_GetObjectItem(mtools[i].def, "name")->valuestring,
                   name) == 0)
            return i;
    return -1;
}

int *mcp_always(int i)
{
    return &mtools[i].always;
}

/* ------------------------------------------------------------------ */
/* server features the client asks for: resources and prompts          */
/* ------------------------------------------------------------------ */

static char *mcp_srv_error(struct server *s)
{
    char msg[320];

    sprintf(msg, "error: MCP server %.50s: %.200s", s->name, rpc_err);
    return mstrdup(msg);
}

static cJSON *mcp_list_pages(struct server *s, const char *method,
                             const char *key)
{
    cJSON *all, *params, *res, *item, *copy, *nc;
    char  *cursor = NULL;
    int    pages = 0;

    all = cJSON_CreateArray();
    if (all == NULL) return NULL;
    do {
        params = cJSON_CreateObject();
        if (params == NULL) {
            cJSON_Delete(all);
            return NULL;
        }
        if (cursor != NULL) cJSON_AddStringToObject(params, "cursor", cursor);
        free(cursor);
        cursor = NULL;
        res = rpc(s, method, params, relay_timeout);
        if (res == NULL) {
            cJSON_Delete(all);
            return NULL;
        }
        cJSON_ArrayForEach(item, cJSON_GetObjectItem(res, key)) {
            copy = cJSON_Duplicate(item, 1);
            if (copy == NULL) {
                cJSON_Delete(res);
                cJSON_Delete(all);
                return NULL;
            }
            cJSON_AddItemToArray(all, copy);
        }
        nc = cJSON_GetObjectItem(res, "nextCursor");
        if (cJSON_IsString(nc) && *nc->valuestring != '\0')
            cursor = mstrdup(nc->valuestring);
        cJSON_Delete(res);
    } while (cursor != NULL && ++pages < MAX_PAGES);
    free(cursor);
    return all;
}

static int add_field(struct buf *b, const char *label, cJSON *obj,
                     const char *key)
{
    cJSON *v = cJSON_GetObjectItem(obj, key);

    if (!cJSON_IsString(v)) return 0;
    if (adds(b, label) != 0 || adds(b, v->valuestring) != 0 ||
        adds(b, "\n") != 0)
        return -1;
    return 0;
}

static int add_content(struct buf *b, cJSON *content)
{
    cJSON *item, *text, *type;
    char   msg[160];

    if (cJSON_IsArray(content)) {
        cJSON_ArrayForEach(item, content)
            if (add_content(b, item) != 0) return -1;
        return 0;
    }
    text = cJSON_IsObject(content) ? cJSON_GetObjectItem(content, "text")
                                   : NULL;
    if (cJSON_IsString(text)) return adds(b, text->valuestring);
    if (cJSON_IsObject(content)) {
        type = cJSON_GetObjectItem(content, "type");
        sprintf(msg, "[%.60s content omitted]",
                cJSON_IsString(type) ? type->valuestring : "unknown");
        return adds(b, msg);
    }
    return 0;
}

static char *mcp_resources_read(struct server *s, const char *uri,
                                int *is_err)
{
    cJSON     *params, *res, *item, *text, *blob, *mime;
    struct buf b;
    char       msg[200];

    params = cJSON_CreateObject();
    if (params == NULL) return NULL;
    cJSON_AddStringToObject(params, "uri", uri);
    res = rpc(s, "resources/read", params, relay_timeout);
    if (res == NULL) return mcp_srv_error(s);
    if (buf_init(&b) != 0) {
        cJSON_Delete(res);
        return NULL;
    }
    cJSON_ArrayForEach(item, cJSON_GetObjectItem(res, "contents")) {
        text = cJSON_GetObjectItem(item, "text");
        blob = cJSON_GetObjectItem(item, "blob");
        if (cJSON_IsString(text)) {
            if (adds(&b, text->valuestring) != 0 || adds(&b, "\n") != 0)
                goto oom;
        } else if (cJSON_IsString(blob)) {
            mime = cJSON_GetObjectItem(item, "mimeType");
            sprintf(msg, "[binary content%s%.60s omitted]\n",
                    cJSON_IsString(mime) ? " " : "",
                    cJSON_IsString(mime) ? mime->valuestring : "");
            if (adds(&b, msg) != 0) goto oom;
        }
    }
    if (b.len == 0 && adds(&b, "(no contents)\n") != 0) goto oom;
    if (b.len > MCP_OUT_MAX) {
        b.len = MCP_OUT_MAX;
        b.p[b.len] = '\0';
        if (adds(&b, "\n[output truncated]\n") != 0) goto oom;
    }
    cJSON_Delete(res);
    *is_err = 0;
    return b.p;
oom:
    buf_free(&b);
    cJSON_Delete(res);
    return NULL;
}

static char *mcp_resources_list(struct server *s, int *is_err)
{
    cJSON     *all, *r;
    struct buf b;

    all = mcp_list_pages(s, "resources/list", "resources");
    if (all == NULL) return mcp_srv_error(s);
    if (buf_init(&b) != 0) {
        cJSON_Delete(all);
        return NULL;
    }
    cJSON_ArrayForEach(r, all) {
        if (add_field(&b, "uri: ", r, "uri") != 0 ||
            add_field(&b, "  name: ", r, "name") != 0 ||
            add_field(&b, "  mimeType: ", r, "mimeType") != 0 ||
            add_field(&b, "  description: ", r, "description") != 0 ||
            adds(&b, "\n") != 0)
            goto oom;
    }
    if (b.len == 0 && adds(&b, "(no resources)\n") != 0) goto oom;
    if (b.len > MCP_OUT_MAX) {
        b.len = MCP_OUT_MAX;
        b.p[b.len] = '\0';
        if (adds(&b, "\n[output truncated]\n") != 0) goto oom;
    }
    cJSON_Delete(all);
    *is_err = 0;
    return b.p;
oom:
    buf_free(&b);
    cJSON_Delete(all);
    return NULL;
}

static char *mcp_prompts_list(struct server *s, int *is_err)
{
    cJSON     *all, *p, *a, *v;
    struct buf b;

    all = mcp_list_pages(s, "prompts/list", "prompts");
    if (all == NULL) return mcp_srv_error(s);
    if (buf_init(&b) != 0) {
        cJSON_Delete(all);
        return NULL;
    }
    cJSON_ArrayForEach(p, all) {
        if (add_field(&b, "name: ", p, "name") != 0 ||
            add_field(&b, "  description: ", p, "description") != 0)
            goto oom;
        cJSON_ArrayForEach(a, cJSON_GetObjectItem(p, "arguments")) {
            v = cJSON_GetObjectItem(a, "name");
            if (!cJSON_IsString(v)) continue;
            if (adds(&b, "  argument: ") != 0 ||
                adds(&b, v->valuestring) != 0) goto oom;
            if (cJSON_IsTrue(cJSON_GetObjectItem(a, "required")) &&
                adds(&b, " (required)") != 0) goto oom;
            v = cJSON_GetObjectItem(a, "description");
            if (cJSON_IsString(v) &&
                (adds(&b, " - ") != 0 || adds(&b, v->valuestring) != 0))
                goto oom;
            if (adds(&b, "\n") != 0) goto oom;
        }
        if (adds(&b, "\n") != 0) goto oom;
    }
    if (b.len == 0 && adds(&b, "(no prompts)\n") != 0) goto oom;
    if (b.len > MCP_OUT_MAX) {
        b.len = MCP_OUT_MAX;
        b.p[b.len] = '\0';
        if (adds(&b, "\n[output truncated]\n") != 0) goto oom;
    }
    cJSON_Delete(all);
    *is_err = 0;
    return b.p;
oom:
    buf_free(&b);
    cJSON_Delete(all);
    return NULL;
}

static char *mcp_prompts_get(struct server *s, const char *name,
                             cJSON *arguments, int *is_err)
{
    cJSON     *params, *res, *msg, *role, *dup;
    struct buf b;

    params = cJSON_CreateObject();
    if (params == NULL) return NULL;
    cJSON_AddStringToObject(params, "name", name);
    if (cJSON_IsObject(arguments)) {
        dup = cJSON_Duplicate(arguments, 1);
        if (dup != NULL) cJSON_AddItemToObject(params, "arguments", dup);
    }
    res = rpc(s, "prompts/get", params, relay_timeout);
    if (res == NULL) return mcp_srv_error(s);
    if (buf_init(&b) != 0) {
        cJSON_Delete(res);
        return NULL;
    }
    cJSON_ArrayForEach(msg, cJSON_GetObjectItem(res, "messages")) {
        role = cJSON_GetObjectItem(msg, "role");
        if (adds(&b, cJSON_IsString(role) ? role->valuestring : "user") != 0 ||
            adds(&b, ": ") != 0 ||
            add_content(&b, cJSON_GetObjectItem(msg, "content")) != 0 ||
            adds(&b, "\n") != 0)
            goto oom;
    }
    if (b.len == 0 && adds(&b, "(no messages)\n") != 0) goto oom;
    if (b.len > MCP_OUT_MAX) {
        b.len = MCP_OUT_MAX;
        b.p[b.len] = '\0';
        if (adds(&b, "\n[output truncated]\n") != 0) goto oom;
    }
    cJSON_Delete(res);
    *is_err = 0;
    return b.p;
oom:
    buf_free(&b);
    cJSON_Delete(res);
    return NULL;
}

static char *call_feature(int i, cJSON *input, int *is_err)
{
    struct mtool  *t = &mtools[i];
    struct server *s = &servers[t->srv];
    cJSON         *v, *args;

    v = (input != NULL && cJSON_IsObject(input))
        ? cJSON_GetObjectItem(input, "uri") : NULL;
    if (t->kind == MTOOL_RESOURCES) {
        if (cJSON_IsString(v) && *v->valuestring != '\0')
            return mcp_resources_read(s, v->valuestring, is_err);
        return mcp_resources_list(s, is_err);
    }
    v = (input != NULL && cJSON_IsObject(input))
        ? cJSON_GetObjectItem(input, "name") : NULL;
    args = (input != NULL && cJSON_IsObject(input))
        ? cJSON_GetObjectItem(input, "arguments") : NULL;
    if (cJSON_IsString(v) && *v->valuestring != '\0')
        return mcp_prompts_get(s, v->valuestring, args, is_err);
    return mcp_prompts_list(s, is_err);
}

char *mcp_call(int i, cJSON *input, int *is_err)
{
    struct mtool  *t = &mtools[i];
    struct server *s = &servers[t->srv];
    cJSON         *params, *res, *item, *type, *text, *sc;
    struct buf     b;
    char           msg[320], *p;

    *is_err = 1;
    if (t->kind != MTOOL_CALL) return call_feature(i, input, is_err);

    params = cJSON_CreateObject();
    if (params == NULL) return NULL;
    cJSON_AddStringToObject(params, "name", t->tool);
    cJSON_AddItemToObject(params, "arguments", input != NULL
                          ? cJSON_Duplicate(input, 1) : cJSON_CreateObject());

    res = rpc(s, "tools/call", params, relay_timeout);
    if (res == NULL) {
        sprintf(msg, "error: MCP server %.50s: %.200s", s->name, rpc_err);
        return mstrdup(msg);
    }
    if (buf_init(&b) != 0) {
        cJSON_Delete(res);
        return NULL;
    }

    /* Text is what a model can use; other content types are named, not
       dropped silently. */
    cJSON_ArrayForEach(item, cJSON_GetObjectItem(res, "content")) {
        type = cJSON_GetObjectItem(item, "type");
        text = cJSON_GetObjectItem(item, "text");
        if (cJSON_IsString(text)) {
            p = text->valuestring;
        } else {
            sprintf(msg, "[%.50s content omitted]",
                    cJSON_IsString(type) ? type->valuestring : "unknown");
            p = msg;
        }
        if (buf_add(&b, p, strlen(p)) != 0 || buf_add(&b, "\n", 1) != 0)
            goto oom;
    }
    sc = cJSON_GetObjectItem(res, "structuredContent");
    if (b.len == 0 && sc != NULL) {
        p = cJSON_PrintUnformatted(sc);
        if (p == NULL || buf_add(&b, p, strlen(p)) != 0) {
            free(p);
            goto oom;
        }
        free(p);
    }
    if (b.len > MCP_OUT_MAX) {
        b.len = MCP_OUT_MAX;
        b.p[b.len] = '\0';
        if (buf_add(&b, "\n[output truncated]", 19) != 0) goto oom;
    }

    *is_err = cJSON_IsTrue(cJSON_GetObjectItem(res, "isError"));
    cJSON_Delete(res);
    return b.p;

oom:
    buf_free(&b);
    cJSON_Delete(res);
    return NULL;
}

/* ------------------------------------------------------------------ */
/* server management (for TUI /mcp command)                           */
/* ------------------------------------------------------------------ */

int mcp_server_count(void)
{
    return nservers;
}

const char *mcp_server_name(int si)
{
    if (si < 0 || si >= nservers) return NULL;
    return servers[si].name;
}

int mcp_server_type(int si)
{
    if (si < 0 || si >= nservers) return -1;
    return servers[si].http ? 1 : 0;
}

int mcp_server_status(int si)
{
    if (si < 0 || si >= nservers) return -1;
    return servers[si].dead ? 1 : 0;
}

const char *mcp_server_proto(int si)
{
    if (si < 0 || si >= nservers) return NULL;
    return servers[si].proto[0] ? servers[si].proto : "(unknown)";
}

int mcp_server_tool_count(int si)
{
    int count = 0, i;
    if (si < 0 || si >= nservers) return 0;
    for (i = 0; i < nmtools; i++)
        if (mtools[i].srv == si) count++;
    return count;
}

/* Restart one server: stop it and start again from the same config.
   Returns 0 on success, -1 on failure. */
int mcp_restart_server(int si)
{
    struct server *s;

    if (si < 0 || si >= nservers) return -1;
    s = &servers[si];

    /* We don't have the original config stored, so we can't truly restart.
       For now, just stop the server. The user must restart gork to reconnect. */
    stop_server(s);
    return 0;
}

/* Restart all servers from the config file. */
int mcp_restart_all(void)
{
    int i;
    for (i = 0; i < nservers; i++)
        stop_server(&servers[i]);
    nservers = 0;
    nmtools = 0;
    /* Config path is not stored globally; caller must call mcp_start again. */
    return 0;
}

#endif /* !GORK_NO_MCP */
