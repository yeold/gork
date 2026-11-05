/*
 * kosnet.h -- TCP for the KolibriOS port: relay.c's six calls, declared
 * where the SDK has no header for them.
 *
 * KolibriOS's gcc/newlib SDK ships no socket header at all and its libc.a
 * has no socket symbols; the ktcc route has BSD sockets but builds PE
 * images, which the system will not load.  What both wrap is one system
 * call -- int 0x40, function 75 (Docs/SysFuncs.txt; kos.c has the asm), so
 * these are declared here and called directly.  IPv4 and TCP only.
 */
#ifndef GORK_KOSNET_H
#define GORK_KOSNET_H

#include <sys/types.h>

#define AF_INET      2
#define SOCK_STREAM  1
#define IPPROTO_TCP  6

/* recv() with nothing to read returns -1 and error 63 (EWOULDBLOCK) with
   this flag, and 0 once the peer has closed: measured in the guest
   2026-11-06.  SO_NONBLOCK through setsockopt is refused (error 11), so
   this flag is how a socket is polled. */
#define MSG_DONTWAIT 0x40

typedef unsigned int socklen_t;

struct in_addr {
    unsigned int s_addr;            /* network byte order */
};

struct sockaddr_in {
    unsigned short sin_family;
    unsigned short sin_port;        /* network byte order */
    struct in_addr sin_addr;
    char           sin_zero[8];
};

/* The kernel takes the family as a word and the port and address in
   network byte order in the 14 bytes after it; this is that, padded so
   that relay.c's sizeof(struct sockaddr_in) can be passed as the length. */
struct sockaddr {
    unsigned short sa_family;
    char           sa_data[14];
};

int     socket(int domain, int type, int protocol);
int     connect(int fd, const struct sockaddr *addr, socklen_t len);
ssize_t send(int fd, const void *p, size_t n, int flags);
ssize_t recv(int fd, void *p, size_t n, int flags);
int     shutdown(int fd, int how);
int     closesocket(int fd);        /* the socket's; the SDK's closes files */

/* as <netinet/in.h>'s: x86 is little-endian */
#define htons(x) ((unsigned short) ((((x) & 0xff) << 8) | (((x) >> 8) & 0xff)))
#define ntohs(x) htons(x)
unsigned int inet_addr(const char *s);

struct hostent {
    char  *h_name;
    char **h_aliases;
    int    h_addrtype;
    int    h_length;
    char **h_addr_list;
};
#define h_addr h_addr_list[0]
struct hostent *gethostbyname(const char *name);

#define INADDR_NONE 0xffffffffUL

/* Give up the CPU for `ms` milliseconds (function 5 takes hundredths). */
void kos_delay_ms(int ms);

#endif /* GORK_KOSNET_H */
