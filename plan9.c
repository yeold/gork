/*
 * plan9.c -- what Plan 9's APE lacks: realpath and mkstemp.  Plan 9 has
 * no symbolic links, so the directory resolves through chdir and getcwd.
 * The Fourth Edition's APE has no mkstemp (9front's has one).  Built only
 * there, by hand: see docs/build/plan9.md.
 */
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <sys/stat.h>
#include "port.h"

#ifndef PATH_MAX
#define PATH_MAX 1024
#endif

/* realpath: the path must exist. */
char *realpath(const char *path, char *out)
{
    char        cur[PATH_MAX], here[PATH_MAX];
    char       *slash, *base;
    const char *dir;
    struct stat st;
    int         ok;

    if (strlen(path) >= PATH_MAX) {
        errno = ENAMETOOLONG;
        return NULL;
    }
    strcpy(cur, path);
    if (stat(cur, &st) != 0 || getcwd(here, sizeof here) == NULL)
        return NULL;
    dir = cur;
    base = NULL;
    if (!S_ISDIR(st.st_mode)) {
        slash = strrchr(cur, '/');
        if (slash == NULL) {
            dir = ".";
            base = cur;
        } else {
            *slash = '\0';
            base = slash + 1;
            if (cur[0] == '\0')
                dir = "/";
        }
    }
    if (chdir(dir) != 0)
        return NULL;
    ok = getcwd(out, PATH_MAX) != NULL;
    chdir(here);
    if (!ok)
        return NULL;
    if (base != NULL) {
        if (strlen(out) + 1 + strlen(base) >= PATH_MAX) {
            errno = ENAMETOOLONG;
            return NULL;
        }
        if (strcmp(out, "/") != 0)
            strcat(out, "/");
        strcat(out, base);
    }
    return out;
}

/* The trailing XXXXXX become the process id and a counter. */
int mkstemp(char *tmpl)
{
    static unsigned n;
    size_t          len = strlen(tmpl);
    char            tail[16];
    int             fd, tries;

    if (len < 6 || strcmp(tmpl + len - 6, "XXXXXX") != 0) {
        errno = EINVAL;
        return -1;
    }
    for (tries = 0; tries < 100; tries++) {
        sprintf(tail, "%03u%03u", (unsigned) getpid() % 1000, n++ % 1000);
        memcpy(tmpl + len - 6, tail, 6);
        fd = open(tmpl, O_RDWR | O_CREAT | O_EXCL, 0600);
        if (fd >= 0 || errno != EEXIST)
            return fd;
    }
    return -1;
}
