// GORK.HC -- a small gork protocol client for ZealOS / Shrine (HolyC).
//
// Speaks the Messages API (plain HTTP, POST /v1/messages) to gork-relay,
// using the system's own TCP stack (::/Home/Net).  It prints the reply and
// runs read_file, write_file and list_dir on this system's own files.  No
// run_command and no MCP, as on DOS.
//
// Use from the ZealOS terminal:
//     #include "::/Home/GORK.HC"
//     Gork("list the files here");
//     Gork("read README.TXT", "192.168.1.19", 8008);
//
// The first argument is the task; the optional host and port point at
// gork-relay (or testing/fakeapi.c): http://host:port/v1/messages.

U8 *gork_dir;
U8  gork_let;

gork_dir = StrNew(Fs->cur_dir);
gork_let = Drive2Letter();
#include "::/Home/Net/Load.ZC"
if (gork_let)
    Drive(gork_let);
if (gork_dir)
    Cd(gork_dir);

U8  *gork_host       = "10.0.2.2";
I64  gork_port       = 8099;
U8  *gork_path       = "/v1/messages"; /* OpenRouter's is /api/v1/messages */
U8  *gork_http_host  = NULL;           /* Host: header; NULL = gork_host */
U8  *gork_model      = "claude-sonnet-4-5";
U8  *gork_key        = "sk-zealos";
I64  gork_max_tokens = 1024;

#define GJ_NULL 0
#define GJ_BOOL 1
#define GJ_NUM  2
#define GJ_STR  3
#define GJ_ARR  4
#define GJ_OBJ  5

class CJson
{
    I64   type;
    U8   *str;
    I64   num;
    CJson *child, *next;
    U8   *key;
};

/* ---- a small JSON reader ---------------------------------------- */

U0 JSkip(U8 **pp)
{
    while (**pp == ' ' || **pp == '\t' || **pp == '\r' || **pp == '\n')
        (*pp)++;
}

I64 JHex(U8 c)
{
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return 0;
}

U8 *JStr(U8 **pp)
{
    U8 *buf;
    I64 n = 0, cp = 0, k;
    U8  c, e;

    JSkip(pp);
    if (**pp != '\"') return NULL;
    (*pp)++;
    buf = MAlloc(StrLen(*pp) + 1);
    while ((c = **pp) && c != '\"') {
        (*pp)++;
        if (c != '\\') {
            buf[n++] = c;
        } else {
        e = **pp;
        (*pp)++;
        switch (e) {
            case 'n': buf[n++] = '\n'; break;
            case 't': buf[n++] = '\t'; break;
            case 'r': buf[n++] = '\r'; break;
            case 'b': buf[n++] = '\b'; break;
            case 'f': buf[n++] = '\f'; break;
            case 'u':
                cp = 0;
                for (k = 0; k < 4; k++) {
                    cp = cp * 16 + JHex(**pp);
                    (*pp)++;
                }
                if (cp < 0x80)
                    buf[n++] = cp;
                else if (cp < 0x800) {
                    buf[n++] = 0xC0 | (cp >> 6);
                    buf[n++] = 0x80 | (cp & 0x3F);
                } else {
                    buf[n++] = 0xE0 | (cp >> 12);
                    buf[n++] = 0x80 | ((cp >> 6) & 0x3F);
                    buf[n++] = 0x80 | (cp & 0x3F);
                }
                break;
            default:
                buf[n++] = e;
                break;
        }
        }
    }
    if (**pp == '\"') (*pp)++;
    buf[n] = 0;
    return buf;
}

CJson *JNew(I64 type)
{
    CJson *j = CAlloc(sizeof(CJson));

    j->type = type;
    return j;
}

CJson *JParse(U8 **pp)
{
    U8    c;
    I64   neg, val;
    U8   *key;
    CJson *node, *head, *tail, *v;

    JSkip(pp);
    c = **pp;
    if (c == '{') {
        (*pp)++;
        node = JNew(GJ_OBJ);
        head = tail = NULL;
        while (1) {
            JSkip(pp);
            if (**pp == '}') {
                (*pp)++;
                break;
            }
            key = JStr(pp);
            if (!key) break;
            JSkip(pp);
            if (**pp == ':') (*pp)++;
            v = JParse(pp);
            if (!v) {
                Free(key);
                break;
            }
            v->key = key;
            if (head) tail->next = v; else head = v;
            tail = v;
            JSkip(pp);
            if (**pp == ',') {
                (*pp)++;
            } else {
                if (**pp == '}') (*pp)++;
                break;
            }
        }
        node->child = head;
        return node;
    }
    if (c == '[') {
        (*pp)++;
        node = JNew(GJ_ARR);
        head = tail = NULL;
        while (1) {
            JSkip(pp);
            if (**pp == ']') {
                (*pp)++;
                break;
            }
            v = JParse(pp);
            if (!v) break;
            if (head) tail->next = v; else head = v;
            tail = v;
            JSkip(pp);
            if (**pp == ',') {
                (*pp)++;
            } else {
                if (**pp == ']') (*pp)++;
                break;
            }
        }
        node->child = head;
        return node;
    }
    if (c == '\"') {
        node = JNew(GJ_STR);
        node->str = JStr(pp);
        return node;
    }
    if (c == 't') {
        *pp += 4;
        node = JNew(GJ_BOOL);
        node->num = 1;
        return node;
    }
    if (c == 'f') {
        *pp += 5;
        node = JNew(GJ_BOOL);
        node->num = 0;
        return node;
    }
    if (c == 'n') {
        *pp += 4;
        return JNew(GJ_NULL);
    }
    neg = 0;
    if (c == '-') {
        neg = 1;
        (*pp)++;
    }
    val = 0;
    while (**pp >= '0' && **pp <= '9') {
        val = val * 10 + (**pp - '0');
        (*pp)++;
    }
    while (**pp == '.' || **pp == 'e' || **pp == 'E' ||
           **pp == '+' || **pp == '-' || (**pp >= '0' && **pp <= '9'))
        (*pp)++;
    node = JNew(GJ_NUM);
    if (neg)
        node->num = -val;
    else
        node->num = val;
    return node;
}

CJson *JGet(CJson *obj, U8 *key)
{
    CJson *c;

    if (!obj) return NULL;
    for (c = obj->child; c; c = c->next)
        if (c->key && !StrCompare(c->key, key)) return c;
    return NULL;
}

/* ---- building JSON strings -------------------------------------- */

U8 *JEsc(U8 *s)
{
    U8 *out, *p;

    if (!s) s = "";
    out = MAlloc(StrLen(s) * 2 + 8);
    p = out;
    while (*s) {
        switch (*s) {
            case '\"':  *p++ = '\\'; *p++ = '\"';  break;
            case '\\': *p++ = '\\'; *p++ = '\\'; break;
            case '\n': *p++ = '\\'; *p++ = 'n';  break;
            case '\r': *p++ = '\\'; *p++ = 'r';  break;
            case '\t': *p++ = '\\'; *p++ = 't';  break;
            default:
                if (*s < 32) *p++ = ' '; else *p++ = *s;
                break;
        }
        s++;
    }
    *p = 0;
    return out;
}

/* Raw text of the "content" array in a response, for the assistant
   message of the next round.  Returns a new string like [ ... ]. */
U8 *JContentRaw(U8 *json)
{
    U8 *p, *start, *out;
    I64 in_str = 0, esc = 0, depth = 0, n;

    p = json;
    while (*p) {
        if (!in_str && p[0] == '\"' && p[1] == 'c' &&
            !StrNCompare(p, "\"content\"", 9)) break;
        if (*p == '\"' && !esc) in_str = !in_str;
        esc = (*p == '\\' && in_str && !esc);
        p++;
    }
    if (!*p) return NULL;
    p += 9;
    while (*p && *p != '[') p++;
    if (!*p) return NULL;
    start = p;
    depth = 0;
    in_str = 0;
    esc = 0;
    while (*p) {
        if (in_str) {
            if (*p == '\"' && !esc) in_str = 0;
            esc = (*p == '\\' && !esc);
        } else {
            if (*p == '\"') in_str = 1;
            else if (*p == '[' || *p == '{') depth++;
            else if (*p == ']' || *p == '}') {
                depth--;
                if (!depth) {
                    p++;
                    break;
                }
            }
        }
        p++;
    }
    n = p - start;
    out = MAlloc(n + 1);
    MemCopy(out, start, n);
    out[n] = 0;
    return out;
}

/* ---- HTTP to the relay ------------------------------------------ */

U8 *GorkPost(U8 *body, U8 **base)
{
    CTCPSocket         *tcp;
    CSocketAddressIPV4 *addr;
    U8                 *head, *resp, *p, *hh;
    I64                 n, total = 0, cap = 262144;
    U32                 ip;

    *base = NULL;
    hh = gork_http_host;
    if (!hh) hh = gork_host;
    if (!IPV4AddressParse(gork_host, &ip)) {
        "gork: bad host \"%s\"\n", gork_host;
        return NULL;
    }
    tcp = TCPSocket(AF_INET);
    if (!tcp) {
        "gork: no socket\n";
        return NULL;
    }
    addr = CAlloc(sizeof(CSocketAddressIPV4));
    addr->family = AF_INET;
    addr->port = EndianU16(gork_port);
    addr->address.address = ip;
    tcp->timeout = 5000;
    if (TCPSocketConnect(tcp, addr) != 0) {
        "gork: cannot connect to %s:%d\n", gork_host, gork_port;
        TCPSocketClose(tcp);
        Free(addr);
        return NULL;
    }
    Free(addr);
    head = MStrPrint("POST %s HTTP/1.0\r\n"
                     "Host: %s\r\n"
                     "User-Agent: gork-holyc\r\n"
                     "X-Title: gork-holyc\r\n"
                     "Content-Type: application/json\r\n"
                     "anthropic-version: 2023-06-01\r\n"
                     "x-api-key: %s\r\n"
                     "Content-Length: %d\r\n"
                     "Connection: close\r\n\r\n",
                     gork_path, hh, gork_key, StrLen(body));
    if (TCPSocketSendString(tcp, head) < 0 ||
        TCPSocketSendString(tcp, body) < 0) {
        "gork: send failed\n";
        Free(head);
        TCPSocketClose(tcp);
        return NULL;
    }
    Free(head);
    resp = CAlloc(cap);
    tcp->timeout = 10000;
    while (total < cap - 1) {
        n = TCPSocketReceive(tcp, resp + total, cap - 1 - total);
        if (n <= 0) break;
        total += n;
    }
    resp[total] = 0;
    TCPSocketClose(tcp);
    *base = resp;
    if (!total) {
        "gork: empty reply\n";
        return NULL;
    }
    p = resp;
    while (*p && !(p[0] == '\r' && p[1] == '\n' && p[2] == '\r' && p[3] == '\n'))
        p++;
    if (*p) p += 4; else p = resp;
    return p;
}

/* ---- the local tools -------------------------------------------- */

U8 *GorkListDir(U8 *path)
{
    CDirEntry *de, *next;
    U8  *mask, *out;
    I64  n;

    if (!path || !*path || !StrCompare(path, "."))
        mask = StrNew("*");
    else {
        n = StrLen(path);
        if (path[n - 1] == '/' || path[n - 1] == ':')
            mask = MStrPrint("%s*", path);
        else
            mask = MStrPrint("%s/*", path);
    }
    out = CAlloc(32768);
    de = FilesFind(mask);
    if (!de) {
        if (!path) path = ".";
        CatPrint(out, "error: cannot list %s\n", path);
    } else {
        for (; de; de = next) {
            next = de->next;
            if (de->attr & RS_ATTR_DIR)
                CatPrint(out, "%s  %d/\n", de->name, de->size);
            else
                CatPrint(out, "%s  %d\n", de->name, de->size);
            DirEntryDel(de);
        }
    }
    Free(mask);
    return out;
}

U8 *GorkTool(U8 *name, CJson *input)
{
    CJson *j, *c;
    U8    *path, *content, *buf;
    I64    size, rc;

    if (!StrCompare(name, "read_file")) {
        j = JGet(input, "path");
        if (!j || j->type != GJ_STR)
            return StrNew("error: missing \"path\"");
        size = 0;
        buf = FileRead(j->str, &size);
        if (!buf)
            return MStrPrint("error: cannot read %s", j->str);
        return buf;
    }
    if (!StrCompare(name, "write_file")) {
        j = JGet(input, "path");
        c = JGet(input, "content");
        if (!j || j->type != GJ_STR)
            return StrNew("error: missing \"path\"");
        if (!c || c->type != GJ_STR)
            return StrNew("error: missing \"content\"");
        rc = FileWrite(j->str, c->str, StrLen(c->str));
        if (rc < 0)
            return MStrPrint("error: cannot write %s", j->str);
        return StrNew("ok");
    }
    if (!StrCompare(name, "list_dir")) {
        j = JGet(input, "path");
        if (j && j->type == GJ_STR)
            path = j->str;
        else
            path = ".";
        return GorkListDir(path);
    }
    return MStrPrint("error: unknown tool \"%s\"", name);
}

/* ---- the agent loop --------------------------------------------- */

U0 Gork(U8 *task, U8 *host = NULL, I64 port = 0)
{
    U8    *body, *resp, *base, *hist, *esc, *raw, *result;
    U8    *tname[16], *tid[16];
    CJson *input[16];
    CJson *root, *content, *blk, *j;
    I64    round, i, n, ntool, nt, blen;
    U8    *p;

    if (host) gork_host = host;
    if (port) gork_port = port;
    if (!ipv4_globals.local_ip)
        NetConfigure;
    if (!ipv4_globals.local_ip) {
        "gork: no network (NetConfigure failed)\n";
        return;
    }
    esc = JEsc(task);
    hist = CAlloc(65536);
    CatPrint(hist, "{\"role\":\"user\",\"content\":\"%s\"}", esc);
    Free(esc);

    for (round = 0; round < 8; round++) {
        body = CAlloc(131072);
        CatPrint(body,
            "{\"model\":\"%s\",\"max_tokens\":%d,\"messages\":[%s],"
            "\"tools\":["
            "{\"name\":\"list_dir\",\"description\":\"List a directory.\","
            "\"input_schema\":{\"type\":\"object\",\"properties\":"
            "{\"path\":{\"type\":\"string\"}},\"required\":[\"path\"]}},"
            "{\"name\":\"read_file\",\"description\":\"Read a file.\","
            "\"input_schema\":{\"type\":\"object\",\"properties\":"
            "{\"path\":{\"type\":\"string\"}},\"required\":[\"path\"]}},"
            "{\"name\":\"write_file\",\"description\":\"Write a file.\","
            "\"input_schema\":{\"type\":\"object\",\"properties\":"
            "{\"path\":{\"type\":\"string\"},"
            "\"content\":{\"type\":\"string\"}},"
            "\"required\":[\"path\",\"content\"]}}"
            "]}",
            gork_model, gork_max_tokens, hist);
        resp = GorkPost(body, &base);
        Free(body);
        if (!resp) {
            Free(base);
            Free(hist);
            return;
        }
        p = resp;
        root = JParse(&p);
        if (!root || root->type != GJ_OBJ) {
            "gork: bad JSON from server:\n%s\n", resp;
            Free(base);
            Free(hist);
            return;
        }
        content = JGet(root, "content");
        ntool = 0;
        if (content && content->type == GJ_ARR) {
            for (blk = content->child; blk; blk = blk->next) {
                j = JGet(blk, "type");
                if (j && j->type == GJ_STR && !StrCompare(j->str, "text")) {
                    j = JGet(blk, "text");
                    if (j && j->type == GJ_STR) {
                        "%s\n", j->str;
                    }
                } else if (j && j->type == GJ_STR && !StrCompare(j->str, "tool_use") && ntool < 16) {
                    j = JGet(blk, "id");
                    if (j && j->type == GJ_STR)
                        tid[ntool] = StrNew(j->str);
                    else
                        tid[ntool] = StrNew("");
                    j = JGet(blk, "name");
                    if (j && j->type == GJ_STR)
                        tname[ntool] = StrNew(j->str);
                    else
                        tname[ntool] = StrNew("");
                    input[ntool] = JGet(blk, "input");
                    ntool++;
                }
            }
        }
        if (!ntool) {
            Free(base);
            Free(hist);
            return;
        }
        /* assistant turn, then the tool results as the next user turn */
        raw = JContentRaw(resp);
        if (raw) {
            CatPrint(hist, ",{\"role\":\"assistant\",\"content\":%s}", raw);
            Free(raw);
        }
        CatPrint(hist, ",{\"role\":\"user\",\"content\":[");
        for (i = 0; i < ntool; i++) {
            if (i) CatPrint(hist, ",");
            "gork: [tool] %s\n", tname[i];
            result = GorkTool(tname[i], input[i]);
            esc = JEsc(result);
            CatPrint(hist,
                     "{\"type\":\"tool_result\",\"tool_use_id\":\"%s\","
                     "\"content\":\"%s\"}",
                     tid[i], esc);
            Free(esc);
            Free(result);
            Free(tname[i]);
            Free(tid[i]);
        }
        CatPrint(hist, "]}");
        Free(base);
        base = NULL;
    }
    "gork: too many rounds\n";
    Free(hist);
}
