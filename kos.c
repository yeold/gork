/*
 * kos.c -- what KolibriOS's C library lacks for gork: the C library of the
 * port, as barebox/libc.c is for barebox and mac/glue.c for the classic Mac.
 *
 * The gcc/newlib SDK (kolibrios-sdk) has a real libc -- stdio, malloc,
 * strtod, cJSON works -- but these are missing, and gork needs all of them:
 * opendir/readdir (the file tools and the skills scan), realpath and
 * getcwd/chdir (path confinement), dup/dup2 (run_command's output, compiled
 * out here but referenced), chmod, sleep, and the socket calls (kosnet.h).
 * The system calls behind them are int 0x40 functions 30 and 70, and 75 for
 * the sockets; SysFuncs.txt on the LiveCD documents each, and the register
 * layouts are as the kernel's own headers (sys/ksys.h) declare them.
 *
 * No permission bits: files read as 0644, as on DOS.  No symbolic links, so
 * lstat is stat (port.h).  Paths are /sys/..., /hd0/1/..., /rd/1.
 */
#include <ctype.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>              /* O_CREAT and the rest, for open() */
#include <limits.h>             /* PATH_MAX */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>

#include <sys/ksys.h>

/* The SDK's io table, which open() fills in (newlib/libc/sys/io.h). */
typedef struct {
    char *name;
    unsigned int offset;
    int mode;
    int lock;
    int (*read)(const char *, void *, size_t, size_t, size_t *);
    int (*write)(const char *, const void *, size_t, size_t, size_t *);
} __io_handle;

#include "kosnet.h"

#define SF_NETWORK_SOCKET 75

/* ------------------------------------------------------------------ */
/* sockets: int 0x40 function 75, as the kernel documents it          */
/* ------------------------------------------------------------------ */

/* Every call is eax=75, bl=the subfunction, its arguments in ecx/edx/esi/
   edi, and eax comes back as the result with ebx as the error -- 0 or an
   error number (61 ECONNREFUSED and 60 ETIMEDOUT among them, so a wrong
   address looks like a network fault and is not).  The result is -1 on
   error; errno is set from it where gork looks at errno. */

static int sock_errno(int e)
{
    /* The kernel's numbers are its own (SysFuncs.txt); these are the ones
       relay.c and gork react to.  Anything else is a plain failure. */
    switch (e) {
    case 6:  return EAGAIN;             /* no data waiting: EOF is a 0 */
    case 11: return EINVAL;
    case 60: return ETIMEDOUT;
    case 61: return ECONNREFUSED;
    case 63: return EAGAIN;
    default: return EIO;
    }
}

int socket(int domain, int type, int protocol)
{
    int r, e;

    __asm__ __volatile__("int $0x40" : "=a"(r), "=b"(e)
        : "a"(SF_NETWORK_SOCKET), "b"(0), "c"(domain), "d"(type),
          "S"(protocol));
    if (r < 0) {
        errno = sock_errno(e);
        return -1;
    }
    return r;
}

/* `how` is taken as 0: the stack's close ends both directions. */
int shutdown(int fd, int how)
{
    (void) how;
    (void) fd;
    return 0;
}

/* Not close(): the SDK's close() closes a file handle, and a socket number
   is a different space.  relay.c has the same macro for Windows and BeOS. */
int closesocket(int fd)
{
    int r, e;

    __asm__ __volatile__("int $0x40" : "=a"(r), "=b"(e)
        : "a"(SF_NETWORK_SOCKET), "b"(1), "c"(fd));
    if (r < 0) {
        errno = sock_errno(e);
        return -1;
    }
    return 0;
}

int connect(int fd, const struct sockaddr *addr, socklen_t len)
{
    int r, e;

    __asm__ __volatile__("int $0x40" : "=a"(r), "=b"(e)
        : "a"(SF_NETWORK_SOCKET), "b"(4), "c"(fd), "d"(addr), "S"(len));
    if (r < 0) {
        errno = sock_errno(e);
        return -1;
    }
    return 0;
}

ssize_t send(int fd, const void *p, size_t n, int flags)
{
    int r, e;

    __asm__ __volatile__("int $0x40" : "=a"(r), "=b"(e)
        : "a"(SF_NETWORK_SOCKET), "b"(6), "c"(fd), "d"(p), "S"((int) n),
          "D"(flags));
    if (r < 0) {
        errno = sock_errno(e);
        return -1;
    }
    return r;
}

ssize_t recv(int fd, void *p, size_t n, int flags)
{
    int r, e;

    __asm__ __volatile__("int $0x40" : "=a"(r), "=b"(e)
        : "a"(SF_NETWORK_SOCKET), "b"(7), "c"(fd), "d"(p), "S"((int) n),
          "D"(flags));
    if (r < 0) {
        errno = sock_errno(e);
        return -1;
    }
    return r;
}

/* A dotted quad is itself; a name needs a lookup.  The stack hands out the
   DNS server's address (function 76 protocol 1 subfunction 4) but has no
   lookup call, so a name is sent to that server as one query over UDP.
   ponytail: one server, no CNAME chasing, 60 s default TTL ignored -- enough
   for an API hostname that does not move.  Upgrade if a relay lives behind
   a CNAME chain. */
unsigned int inet_addr(const char *s)
{
    unsigned long part[4];
    char *end;
    int i;

    for (i = 0; i < 4; i++) {
        if (!isdigit((unsigned char) *s)) return INADDR_NONE;
        part[i] = strtoul(s, &end, 10);
        if (part[i] > 255) return INADDR_NONE;
        s = end;
        if (i < 3 && *s++ != '.') return INADDR_NONE;
    }
    if (*s != '\0') return INADDR_NONE;
    /* The address is kept in network byte order, as the kernel's sockaddr
       wants it, so the first octet is the lowest byte on this little-endian
       machine: 10.0.2.2 is 0x0202000a, not 0x0a000202. */
    return (unsigned int) (part[3] << 24 | part[2] << 16 | part[1] << 8 |
                           part[0]);
}

/* The DNS server's address, or 0 if the stack has none.  Device 0 is the
   loopback, whose DNS address is always 0, so ask each device until one
   answers: DHCP's lease and its DNS server land on the real card. */
static unsigned int dns_server(void)
{
    unsigned dev;

    for (dev = 0; dev < 4; dev++) {
        unsigned int r;

        __asm__ __volatile__("int $0x40" : "=a"(r)
            : "a"(76), "b"((1u << 16) | (dev << 8) | 4));
        if (r != 0 && r != (unsigned int) -1) return r;
    }
    return 0;
}

struct dns_hdr {
    unsigned short id, flags, qd, an, ns, ar;
};

/* Encode "a.b.c" as DNS wire format into out; its length, or 0. */
static int dns_name(const char *host, unsigned char *out, int size)
{
    int n = 0;

    while (*host != '\0') {
        const char *dot = strchr(host, '.');
        int len = dot != NULL ? (int) (dot - host) : (int) strlen(host);

        if (len == 0 || len > 63 || n + 1 + len >= size) return 0;
        out[n++] = (unsigned char) len;
        memcpy(out + n, host, (size_t) len);
        n += len;
        host += len;
        if (*host == '.') host++;
    }
    out[n++] = 0;
    return n;
}

/* The A record's address from a reply, or 0.  Only the answer's first A
   record is read, and every name in it is skipped rather than parsed: the
   question, then each answer's name -- a compression pointer is two bytes,
   a literal one is a length byte and that many characters. */
static unsigned int dns_parse(const unsigned char *p, int len, int id)
{
    struct dns_hdr h;
    unsigned int flags;
    int i, off;

    if (len < (int) sizeof h) return 0;
    memcpy(&h, p, sizeof h);
    if (h.id != (unsigned short) id || h.an == 0) return 0;
    /* The response bit set (0x8000) and RCODE 0 (the low nibble): not the
       exact 0x8180, as a server that ignores RD echoes 0x8100.  NXDOMAIN
       (RCODE 3) and a server error must not look like a failed parse only. */
    flags = ntohs(h.flags);
    if ((flags & 0x8000) == 0 || (flags & 0x000f) != 0) return 0;
    off = (int) sizeof h;
    for (i = 0; i < (int) ntohs(h.qd); i++) {       /* the question */
        while (off < len && p[off] != 0) {
            if ((p[off] & 0xc0) == 0xc0) { off += 1; break; }
            off += p[off] + 1;
        }
        off += 5;                                   /* zero, type, class */
    }
    for (i = 0; i < (int) ntohs(h.an); i++) {
        if (off >= len) return 0;
        if ((p[off] & 0xc0) == 0xc0) off += 2;       /* pointer */
        else {
            while (off < len && p[off] != 0) off += p[off] + 1;
            off++;
        }
        if (off + 10 > len) return 0;
        if (p[off] == 0 && p[off + 1] == 1) {        /* A, IN */
            unsigned int a;

            /* The four bytes are in network order on the wire, and the
               stack's sockaddr wants them in the same order on this
               little-endian machine: a plain memcpy would hand back
               243.147.66.172 for 172.66.147.243. */
            a = ((unsigned int) p[off + 10]      ) |
                ((unsigned int) p[off + 11] <<  8) |
                ((unsigned int) p[off + 12] << 16) |
                ((unsigned int) p[off + 13] << 24);
            return a;
        }
        off += 10 + (int) (p[off + 8] << 8 | p[off + 9]);
    }
    return 0;
}

/* One A query to the stack's DNS server over UDP.  The address, or 0. */
static unsigned int dns_lookup(const char *host)
{
    unsigned char q[512], buf[512];
    struct dns_hdr *h = (struct dns_hdr *) q;
    struct sockaddr_in to;
    unsigned int server = dns_server();
    int n, len, tries;

    if (server == 0 || server == INADDR_NONE) return 0;
    memset(q, 0, sizeof q);
    n = (int) sizeof *h;
    if ((len = dns_name(host, q + n, (int) sizeof q - n - 4)) == 0) return 0;
    n += len;
    q[n++] = 0; q[n++] = 1;                 /* QTYPE A */
    q[n++] = 0; q[n++] = 1;                 /* QCLASS IN */
    h->id = 0x474f;                         /* 'GO' */
    h->flags = htons(0x0100);               /* standard query, recursion */
    h->qd = htons(1);

    memset(&to, 0, sizeof to);
    to.sin_family = AF_INET;
    to.sin_port = htons(53);
    to.sin_addr.s_addr = server;

    for (tries = 0; tries < 2; tries++) {
        int s = socket(AF_INET, 2 /* SOCK_DGRAM */, 17 /* UDP */);
        int got;

        if (s < 0) return 0;
        /* send() takes no address: it goes where the socket is connected.
           Without this the query went nowhere and recv() waited forever. */
        if (connect(s, (struct sockaddr *) &to, sizeof to) != 0) {
            close(s);
            continue;
        }
        if (send(s, q, (size_t) n, 0) < 0) {
            close(s);
            continue;
        }
        /* Poll for the reply: the socket is non-blocking (recv's MSG_DONTWAIT,
           as relay.c does) because there is no select here.  50 ms x 20 = 1 s. */
        got = -1;
        {
            int k;

            for (k = 0; k < 20; k++) {
                got = (int) recv(s, buf, sizeof buf, MSG_DONTWAIT);
                if (got > 0) break;
                {   /* int 0x40 function 5: ebx in 1/100 s */
                    int t;
                    __asm__ __volatile__("int $0x40" : "=a"(t)
                        : "a"(5), "b"(5));
                }
            }
        }
        if (got <= 0) {
            close(s);
            continue;
        }
        close(s);
        {
            unsigned int a = dns_parse(buf, got, 0x474f);

            if (a != 0) return a;
        }
    }
    return 0;
}

struct hostent *gethostbyname(const char *name)
{
    static struct hostent h;
    static unsigned int    addr;
    static char           *list[2];
    static char            hname[256];
    unsigned int a = inet_addr(name);

    if (a == INADDR_NONE) {
        if ((a = dns_lookup(name)) == 0) return NULL;
    }
    addr = a;
    strncpy(hname, name, sizeof hname - 1);
    hname[sizeof hname - 1] = '\0';
    list[0] = (char *) &addr;
    list[1] = NULL;
    h.h_name = hname;
    h.h_addrtype = AF_INET;
    h.h_length = 4;
    h.h_addr_list = list;
    return &h;
}

/* ------------------------------------------------------------------ */
/* files by name: the SDK's stat, but with a directory's type          */
/* ------------------------------------------------------------------ */

/* stat() is the SDK's.  lstat() is stat (port.h): no symbolic links. */

/* ------------------------------------------------------------------ */
/* folders                                                            */
/* ------------------------------------------------------------------ */

/* Function 70 subfunction 1 reads a folder a block at a time, in UTF-8 and
   with long names: a 32-byte header and then 560-byte entries, each a
   560-byte name after attributes, times and size.  DIR is the SDK's. */

#define KOS_DIRENT 560
#define KOS_DIRBUF 8192
#define KOS_ENC_UTF8 3

struct kos_dir {
    DIR           d;            /* first: the SDK's type, as readdir sees it */
    char         *path;
    unsigned long pos;          /* the entry number to ask for next */
    int           n, i;         /* entries in the buffer, and which is next */
    unsigned long total;
    char          buf[KOS_DIRBUF];
};

DIR *opendir(const char *path)
{
    struct kos_dir *d;

    d = (struct kos_dir *) malloc(sizeof *d);
    if (d == NULL) return NULL;
    memset(d, 0, sizeof *d);
    d->path = (char *) malloc(strlen(path) + 1);
    if (d->path == NULL) {
        free(d);
        return NULL;
    }
    strcpy(d->path, path);
    return (DIR *) d;
}

struct dirent *readdir(DIR *dp)
{
    struct kos_dir *d = (struct kos_dir *) dp;
    ksys_file_status_t st;

    if (d == NULL) return NULL;
    if (d->i >= d->n) {
        if (d->n > 0 && d->pos >= d->total) return NULL;
        st = _ksys_file_read_dir(d->path, (uint32_t) d->pos, KOS_ENC_UTF8, 1,
                                 d->buf);
        if (st.status != 0 || st.rw_bytes == 0) return NULL;
        d->total = *(unsigned long *) (d->buf + 8);
        d->n = (int) *(unsigned long *) (d->buf + 4);
        d->pos += (unsigned long) d->n;
        d->i = 0;
        if (d->n <= 0) return NULL;
    }
    {
        const char *e = d->buf + 32 + (size_t) d->i * KOS_DIRENT;
        const char *name = e + 40;              /* after attrs, times, size */
        unsigned long attr;

        memcpy(&attr, e, 4);
        d->i++;
        strncpy(d->d.last_entry.d_name, name,
                sizeof d->d.last_entry.d_name - 1);
        d->d.last_entry.d_name[sizeof d->d.last_entry.d_name - 1] = '\0';
        d->d.last_entry.d_type = (attr & 0x10) ? 4 /* DT_DIR */ : 8 /* DT_REG */;
    }
    return &d->d.last_entry;
}

int closedir(DIR *dp)
{
    struct kos_dir *d = (struct kos_dir *) dp;

    if (d == NULL) return -1;
    free(d->path);
    free(d);
    return 0;
}

/* ------------------------------------------------------------------ */
/* paths                                                              */
/* ------------------------------------------------------------------ */

char *getcwd(char *buf, size_t size)
{
    int n = _ksys_getcwd(buf, (int) size);

    if (n <= 0) {
        errno = EIO;
        return NULL;
    }
    return buf;
}

int chdir(const char *path)
{
    /* Function 30 subfunction 1 wants a writable string. */
    char tmp[PATH_MAX];

    if (strlen(path) >= sizeof tmp) {
        errno = ENAMETOOLONG;
        return -1;
    }
    strcpy(tmp, path);
    _ksys_setcwd(tmp);
    return 0;
}

/* make `path` absolute against the current directory and take "." and
   ".." out, into out[PATH_MAX]; 0, or -1 with errno.  The system has no
   symbolic links, so there is nothing else to resolve. */
static int kos_full_path(const char *path, char *out)
{
    char  tmp[PATH_MAX];
    char *seg[PATH_MAX / 2];
    size_t n = 0, k;
    char *p, *s;

    if (path[0] == '/') {
        if (strlen(path) >= sizeof tmp) goto toolong;
        strcpy(tmp, path);
    } else {
        if (getcwd(tmp, sizeof tmp) == NULL) return -1;
        if (strlen(tmp) + 1 + strlen(path) >= sizeof tmp) goto toolong;
        if (tmp[strlen(tmp) - 1] != '/') strcat(tmp, "/");
        strcat(tmp, path);
    }
    for (p = tmp; (s = strtok(p, "/")) != NULL; p = NULL) {
        if (strcmp(s, ".") == 0) continue;
        if (strcmp(s, "..") == 0) {
            if (n > 0) n--;
            continue;
        }
        seg[n++] = s;
    }
    *out = '\0';
    for (k = 0; k < n; k++) {
        strcat(out, "/");
        strcat(out, seg[k]);
    }
    if (n == 0) strcat(out, "/");
    return 0;
toolong:
    errno = ENAMETOOLONG;
    return -1;
}

/* As realpath(): the path made absolute, and nothing if it is not there.
   gork's confine() relies on that ENOENT to tell a file about to be
   written from one that is not. */
char *realpath(const char *path, char *out)
{
    char        full[PATH_MAX];
    struct stat st;

    if (kos_full_path(path, full) != 0) return NULL;
    if (stat(full, &st) != 0) return NULL;
    if (out == NULL && (out = (char *) malloc(strlen(full) + 1)) == NULL)
        return NULL;
    return strcpy(out, full);
}

/* ------------------------------------------------------------------ */
/* the rest of what the SDK leaves out                                */
/* ------------------------------------------------------------------ */

/* ------------------------------------------------------------------ */
/* open: the SDK's says EACCES for every failure                      */
/* ------------------------------------------------------------------ */

/* The SDK's open() (newlib/libc/sys/open.c) sets EACCES whenever the
   kernel refuses, so a file that is simply not there looks like one gork
   may not read.  gork tells the two apart -- a missing GORK.md is normal,
   an unreadable one is an error -- so this is the SDK's open() with the
   kernel's own code kept: 5 is "file not found", 10 "access denied"
   (sys/ksys.h).  The io table and the read/write hooks are the SDK's. */
extern __io_handle __io_tab[64];
int  __io_alloc(void);
void __io_free(int handle);
int  read_file(const char *path, void *buff, size_t offset, size_t count,
               size_t *reads);
int  write_file(const char *path, const void *buff, size_t offset,
                size_t count, size_t *writes);

int open(const char *path, int flags, ...)
{
    ksys_file_info_t info;
    __io_handle     *ioh;
    int              hid, iomode = 0, rwmode, offset = 0, err;

    hid = __io_alloc();
    if (hid < 0) {
        errno = EMFILE;
        return -1;
    }
    err = _ksys_file_info(path, &info);
    if (err != 0) {
        if (flags & O_CREAT) err = _ksys_file_create(path).status;
        if (err != 0) {
            errno = err == 5 ? ENOENT : EACCES;
            __io_free(hid);
            return -1;
        }
    }
    if (flags & O_TRUNC) _ksys_file_set_size(path, 0);

    ioh = &__io_tab[hid];
    rwmode = flags & (O_RDONLY | O_WRONLY | O_RDWR);
    if (rwmode == O_RDWR)        iomode |= 0x0001 | 0x0002;   /* _READ|_WRITE */
    else if (rwmode == O_RDONLY) iomode |= 0x0001;
    else if (rwmode == O_WRONLY) iomode |= 0x0002;
    if (flags & O_APPEND) {
        iomode |= 0x0080;                                     /* _APPEND */
        offset = (int) info.size;
    }
    iomode |= 0x0040;                                         /* _BINARY */
    ioh->name = strdup(path);
    ioh->offset = offset;
    ioh->mode = iomode;
    ioh->read = read_file;
    ioh->write = write_file;
    return hid;
}

/* ------------------------------------------------------------------ */
/* the environment                                                    */
/* ------------------------------------------------------------------ */

/* The SDK's getenv() is a stub that returns NULL and it has no putenv or
   setenv at all (checked in libc.a: `getenv` is `xor eax,eax; ret`), so
   gork's own environment lives here.  gork sets HOME from argv[0] and reads
   GORK_CONFIG, GORK_ALLOW_RUN, GORK_TRACE and the AGENT_* variables, so
   this is not optional.  A fixed table: gork sets one variable and reads a
   handful, and nothing here is ever unset. */
#define KOS_ENV_MAX 32

static char *kos_env[KOS_ENV_MAX];
static int   kos_env_n;

char *getenv(const char *name)
{
    size_t n = strlen(name);
    int    i;

    for (i = 0; i < kos_env_n; i++)
        if (strncmp(kos_env[i], name, n) == 0 && kos_env[i][n] == '=')
            return kos_env[i] + n + 1;
    return NULL;
}

/* "NAME=value", kept as given: gork's callers pass a static buffer that
   outlives the call, as putenv() requires. */
int putenv(char *s)
{
    size_t n;
    int    i;

    if (s == NULL || (n = strcspn(s, "=")) == 0 || s[n] != '=') {
        errno = EINVAL;
        return -1;
    }
    for (i = 0; i < kos_env_n; i++)
        if (strncmp(kos_env[i], s, n + 1) == 0) {
            kos_env[i] = s;
            return 0;
        }
    if (kos_env_n >= KOS_ENV_MAX) {
        errno = ENOMEM;
        return -1;
    }
    kos_env[kos_env_n++] = s;
    return 0;
}

int setenv(const char *name, const char *value, int overwrite)
{
    static char buf[1024];
    size_t      n = strlen(name), v = strlen(value);

    if (n == 0 || strchr(name, '=') != NULL) {
        errno = EINVAL;
        return -1;
    }
    if (!overwrite && getenv(name) != NULL) return 0;
    if (n + v + 2 > sizeof buf) {
        errno = ENOMEM;
        return -1;
    }
    memcpy(buf, name, n);
    buf[n] = '=';
    memcpy(buf + n + 1, value, v + 1);
    return putenv(buf);
}

/* No permission bits: the mode is not a thing here, so it is ignored. */
int mkdir(const char *path, mode_t mode)
{
    int err;

    (void) mode;
    err = _ksys_mkdir(path);
    if (err != 0) {
        errno = err == 5 ? ENOENT : EIO;
        return -1;
    }
    return 0;
}

/* No permission bits and no fchmod: the mode of an existing file is not a
   thing on this system, so this says nothing was wrong. */
int chmod(const char *path, mode_t mode)
{
    (void) path;
    (void) mode;
    return 0;
}

/* Function 5 delays the thread; relay.c's run_command and gork's retry
   waits call this in whole seconds. */
unsigned int sleep(unsigned int secs)
{
    _ksys_delay(secs * 100);

    return 0;
}

void kos_delay_ms(int ms)
{
    _ksys_delay((uint32_t) (ms < 10 ? 1 : ms / 10));
}

/* No processes, so nothing to fork: but file descriptors are real here (the
   SDK's io table), and tui.c dup()s 1 and 2 to point them at its capture
   file, so these copy an entry the way POSIX does. */
int dup(int fd)
{
    int n;

    /* 1 and 2 are the console: a write hook and no name, so a name is not
       what makes an entry valid. */
    if (fd < 0 || fd >= 64 ||
        (__io_tab[fd].name == NULL && __io_tab[fd].write == NULL &&
         __io_tab[fd].read == NULL)) {
        errno = EBADF;
        return -1;
    }
    if ((n = __io_alloc()) < 0) {
        errno = EMFILE;
        return -1;
    }
    __io_tab[n].name = __io_tab[fd].name != NULL
                       ? strdup(__io_tab[fd].name) : NULL;
    __io_tab[n].offset = __io_tab[fd].offset;
    __io_tab[n].mode = __io_tab[fd].mode;
    __io_tab[n].read = __io_tab[fd].read;
    __io_tab[n].write = __io_tab[fd].write;
    return n;
}

/* Write at end of file whatever the entry's offset says.  The SDK's own
   write hook writes at ioh->offset and each entry has its own, so two
   handles on one file -- tui.c's 1 and 2, both pointing at its capture
   file -- would overwrite each other. */
static int kos_append(const char *path, const void *buff, size_t offset,
                      size_t count, size_t *writes)
{
    ksys_file_info_t info;
    size_t           done = 0;

    (void) offset;
    if (_ksys_file_info(path, &info) != 0) return 5;     /* not found */
    if (_ksys_file_write(path, info.size, (uint32_t) count, buff).status
        != 0)
        return 10;                                      /* access denied */
    done = count;
    if (writes != NULL) *writes = done;
    return 0;
}

/* Point `to` at what `fd` has.  A file handle's copy appends, so writes
   through 1 and 2 both land after what is already there; a console handle
   (1 and 2 before the capture file replaces them) is copied as it is. */
int dup2(int fd, int to)
{
    if (fd < 0 || fd >= 64 || to < 0 || to >= 64) {
        errno = EBADF;
        return -1;
    }
    if (fd == to) return to;
    __io_tab[to].name = __io_tab[fd].name != NULL
                        ? strdup(__io_tab[fd].name) : NULL;
    __io_tab[to].mode = __io_tab[fd].mode;
    __io_tab[to].read = __io_tab[fd].read;
    __io_tab[to].write = __io_tab[fd].name != NULL ? kos_append
                                                   : __io_tab[fd].write;
    __io_tab[to].offset = __io_tab[fd].offset;
    return to;
}

/* The SDK's writes go straight to the kernel's file system calls: there is
   no buffer to commit.  tui.c's DOS path calls this to make a second handle
   see what the first appended. */
int fsync(int fd)
{
    (void) fd;
    return 0;
}
