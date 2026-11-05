/* Self-check for kos.c in the guest: every call gork's startup makes, with
   the result written to a file on the hard disk (the host reads it back).
   Built with kos.c, so a failure here is kos.c's, not gork's. */
#include <dirent.h>
#include <errno.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>

#include "kosnet.h"

static FILE *lg;

static void say(const char *what, const char *val, int n)
{
    char m[400];

    sprintf(m, "%-22s %s (%d)\n", what, val != NULL ? val : "(none)", n);
    fputs(m, lg);
    fflush(lg);
}

int main(void)
{
    char buf[PATH_MAX], path[PATH_MAX];
    struct stat st;
    struct hostent *he;
    DIR *d;
    struct dirent *e;
    FILE *f;
    int n, count;
    unsigned char sa[16];
    char req[128], rsp[600];
    int s;

    lg = fopen("/hd0/1/koscheck.log", "wb");
    if (lg == NULL) return 1;
    fputs("--- kos.c self-check ---\n", lg);

    /* getcwd */
    if (getcwd(buf, sizeof buf) != NULL) say("getcwd", buf, 0);
    else say("getcwd", "FAILED", errno);

    /* chdir, then getcwd again */
    if (chdir("/hd0/1") == 0) say("chdir /hd0/1", "ok", 0);
    else say("chdir /hd0/1", "FAILED", errno);
    if (getcwd(buf, sizeof buf) != NULL) say("getcwd after chdir", buf, 0);
    else say("getcwd after chdir", "FAILED", errno);

    /* stat on a file that is there, and on one that is not */
    if (stat("/hd0/1/KOSTEST.TXT", &st) == 0)
        say("stat KOSTEST.TXT", "found", (int) st.st_size);
    else say("stat KOSTEST.TXT", "FAILED", errno);
    if (stat("/hd0/1/NOSUCH.TXT", &st) == 0) say("stat NOSUCH", "found!", 0);
    else say("stat NOSUCH", "absent, as it should be", errno);

    /* realpath: an existing one, and one that is not there */
    if (realpath("/hd0/1/KOSTEST.TXT", path) != NULL) say("realpath existing", path, 0);
    else say("realpath existing", "FAILED", errno);
    if (realpath("/hd0/1/NOSUCH.TXT", path) != NULL)
        say("realpath missing", "returned a path!", 0);
    else say("realpath missing", "NULL, as confine wants", errno);
    if (realpath(".", path) != NULL) say("realpath .", path, 0);
    else say("realpath .", "FAILED", errno);

    /* fopen the config the way load_config does, after the chdir */
    f = fopen("/hd0/1/gork.cnf", "r");
    if (f != NULL) {
        char line[200];

        if (fgets(line, sizeof line, f) != NULL) {
            line[strcspn(line, "\r\n")] = '\0';
            say("fopen gork.cnf", line, 0);
        }
        fclose(f);
    } else say("fopen gork.cnf", "FAILED", errno);
    f = fopen("/hd0/1/GORK.CNF", "r");
    if (f != NULL) { say("fopen GORK.CNF (uppercase)", "ok, case-insensitive", 0); fclose(f); }
    else say("fopen GORK.CNF (uppercase)", "FAILED", errno);

    /* opendir/readdir over the root: the file tools and scan_skills */
    d = opendir("/hd0/1");
    if (d == NULL) {
        say("opendir /hd0/1", "FAILED", errno);
    } else {
        count = 0;
        buf[0] = '\0';
        while ((e = readdir(d)) != NULL) {
            if (count < 8) {
                if (count > 0) strncat(buf, " ", sizeof buf - strlen(buf) - 1);
                strncat(buf, e->d_name, sizeof buf - strlen(buf) - 1);
            }
            count++;
        }
        closedir(d);
        say("readdir /hd0/1", buf, count);
    }

    /* DNS and a TCP round trip to the host through slirp */
    he = gethostbyname("10.0.2.2");
    if (he != NULL && he->h_addr_list[0] != NULL) {
        unsigned char *a = (unsigned char *) he->h_addr_list[0];

        sprintf(buf, "%u.%u.%u.%u", a[0], a[1], a[2], a[3]);
        say("gethostbyname 10.0.2.2", buf, 0);
    } else say("gethostbyname 10.0.2.2", "FAILED", 0);

    memset(sa, 0, sizeof sa);
    sa[0] = 2; sa[1] = 0;
    sa[2] = (unsigned char) (8098 >> 8);
    sa[3] = (unsigned char) (8098 & 255);
    sa[4] = 10; sa[5] = 0; sa[6] = 2; sa[7] = 2;
    s = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if (s < 0) {
        say("socket", "FAILED", errno);
    } else {
        say("socket", "ok", s);
        if (connect(s, (struct sockaddr *) sa, 16) != 0) {
            say("connect 10.0.2.2:8098", "FAILED", errno);
        } else {
            say("connect", "ok", 0);
            strcpy(req, "GET /ping HTTP/1.0\r\nHost: h\r\n\r\n");
            n = (int) send(s, req, strlen(req), 0);
            say("send", n > 0 ? "ok" : "FAILED", n);
            for (;;) {
                n = (int) recv(s, rsp, sizeof rsp - 1, MSG_DONTWAIT);
                if (n > 0) {
                    rsp[n] = '\0';
                    say("recv", rsp, n);
                    break;
                }
                if (n == 0) { say("recv", "closed with nothing", 0); break; }
                if (errno != EAGAIN) { say("recv", "FAILED", errno); break; }
                kos_delay_ms(50);
            }
        }
        closesocket(s);
    }

    fputs("--- done ---\n", lg);
    fclose(lg);
    return 0;
}
