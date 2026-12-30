/*
 * p9curses.c -- the curses subset tui.c calls, on Plan 9's console with
 * ANSI escapes.  See p9curses.h.
 *
 * The screen is a grid of character/attribute cells, as in koscurses.c,
 * and refresh() writes only the rows that changed: cursor-addressed
 * (ESC[row;colH), one SGR sequence per run of one attribute, then the
 * cursor back where tui.c put it.  The console is /dev/cons, opened for
 * reading and writing here: tui.c's fd 1/2 go to its capture file before
 * drawing starts, so the screen must not be fd 1.
 *
 * Keys come from the same /dev/cons, in raw mode (termios is APE's):
 * printable bytes as they are, ESC sequences for the arrow, page, home,
 * end and delete keys decoded to the KEY_ ordinals tui.c switches on.
 * A sequence that is not decoded is handed back as a lone 27 with its
 * bytes put back, which is what tui.c's esc_alone() expects from curses.
 */
#include <string.h>
#include <stdlib.h>
#include <stdio.h>
#include <fcntl.h>
#include <unistd.h>
#include <termios.h>
#include <sys/types.h>
#include <sys/time.h>
#include <sys/select.h>
#include "port.h"
#include "p9curses.h"

#define P9_MAX_ROWS 60
#define P9_MAX_COLS 200

int LINES;
int COLS;

static int           fd = -1;
static int           rows = 24, cols = 80;
static char          cell[P9_MAX_ROWS * P9_MAX_COLS];
static unsigned char cellattr[P9_MAX_ROWS * P9_MAX_COLS];
static char          prev_cell[P9_MAX_ROWS * P9_MAX_COLS];
static unsigned char prev_attr[P9_MAX_ROWS * P9_MAX_COLS];
static int           cur_y, cur_x;
static int           attr = A_NORMAL;
static int           nodelay_on;
static int           timeout_ms = -1;
static int           inited;
static int           prev_valid;
static struct termios saved_tio;
static int           have_saved;

/* bytes pushed back when a sequence is not one gork decodes */
static unsigned char push[16];
static int           npush;

static void out_s(const char *s);

/* one output buffer per refresh, written with write() */
static char    obuf[4096];
static size_t  olen;

static void out_flush(void)
{
    size_t done = 0;

    while (done < olen) {
        ssize_t n = write(fd, obuf + done, olen - done);
        if (n <= 0) break;
        done += (size_t) n;
    }
    olen = 0;
}

static void out_s(const char *s)
{
    size_t n = strlen(s);

    if (n > sizeof obuf - olen) out_flush();
    if (n > sizeof obuf) return;
    memcpy(obuf + olen, s, n);
    olen += n;
}

static void out_int(int v)
{
    char t[16];

    sprintf(t, "%d", v);
    out_s(t);
}

/* ESC[row;colH, one-based */
static void out_pos(int y, int x)
{
    out_s("\033[");
    out_int(y + 1);
    out_s(";");
    out_int(x + 1);
    out_s("H");
}

/* the SGR sequence for an attribute */
static void out_sgr(int a)
{
    out_s("\033[0");
    if (a & A_BOLD)    out_s(";1");
    if (a & A_DIM)     out_s(";2");
    if (a & A_REVERSE) out_s(";7");
    out_s("m");
}

static void set_raw(void)
{
    struct termios t;

    if (tcgetattr(fd, &t) != 0) return;
    if (!have_saved) {
        saved_tio = t;
        have_saved = 1;
    }
    t.c_lflag &= ~(ICANON | ECHO | ISIG);
    t.c_iflag &= ~(INLCR | ICRNL | IXON);
    t.c_oflag &= ~(ONLCR);
    t.c_cc[VMIN] = 1;
    t.c_cc[VTIME] = 0;
    tcsetattr(fd, TCSANOW, &t);
}

int initscr(void)
{
    const char *s;

    fd = open("/dev/cons", O_RDWR);
    if (fd < 0) fd = open("/dev/cons", O_RDONLY);
    if (fd < 0) return ERR;

    s = getenv("LINES");
    if (s != NULL && atoi(s) > 0) rows = atoi(s);
    s = getenv("COLS");
    if (s != NULL && atoi(s) > 0) cols = atoi(s);
    if (rows > P9_MAX_ROWS) rows = P9_MAX_ROWS;
    if (cols > P9_MAX_COLS) cols = P9_MAX_COLS;
    if (rows < 4) rows = 24;
    if (cols < 20) cols = 80;
    LINES = rows;
    COLS = cols;

    cur_y = cur_x = 0;
    attr = A_NORMAL;
    memset(cell, ' ', sizeof cell);
    memset(cellattr, 0, sizeof cellattr);
    prev_valid = 0;
    npush = 0;

    set_raw();
    out_flush();
    out_s("\033[2J\033[H");
    out_flush();
    inited = 1;
    return OK;
}

void endwin(void)
{
    if (!inited) return;
    inited = 0;
    out_flush();
    /* Blank the screen so the shell prompt after exit does not land on
       the remains of the input line. */
    out_s("\033[2J\033[H\033[0m");
    out_flush();
    if (have_saved && fd >= 0) tcsetattr(fd, TCSANOW, &saved_tio);
    if (fd >= 0) close(fd);
    fd = -1;
}

void p9_shell_mode(void)
{
    if (have_saved && fd >= 0) tcsetattr(fd, TCSANOW, &saved_tio);
}

void p9_prog_mode(void)
{
    if (fd >= 0) set_raw();
}

void p9_nodelay(int on) { nodelay_on = on; }
void p9_timeout(int ms) { timeout_ms = ms; nodelay_on = (ms == 0); }

void p9_move(int y, int x)
{
    cur_y = y;
    cur_x = x;
}

void p9_attrset(int a) { attr = a; }

void p9_erase(void)
{
    int i;

    for (i = 0; i < rows * cols; i++) {
        cell[i] = ' ';
        cellattr[i] = 0;
    }
    cur_y = cur_x = 0;
}

static void putch(int ch)
{
    int idx;

    if (cur_y < 0 || cur_y >= rows || cur_x < 0 || cur_x >= cols) return;
    idx = cur_y * cols + cur_x;
    cell[idx] = (char) ch;
    cellattr[idx] = (unsigned char) attr;
    cur_x++;
}

void p9_hline(int ch, int n)
{
    while (n-- > 0) putch(ch);
}

void p9_addnstr(const char *s, int n)
{
    int i;

    for (i = 0; i < n && s[i] != '\0'; i++) putch((unsigned char) s[i]);
}

void p9_addstr(const char *s)
{
    p9_addnstr(s, (int) strlen(s));
}

void p9_refresh(void)
{
    int row, col, end, k, changed;
    unsigned char have;

    if (!inited) return;
    for (row = 0; row < rows; row++) {
        changed = !prev_valid;
        if (!changed)
            for (col = 0; col < cols; col++) {
                k = row * cols + col;
                if (cell[k] != prev_cell[k] ||
                    cellattr[k] != prev_attr[k]) {
                    changed = 1;
                    break;
                }
            }
        if (!changed) continue;
        out_pos(row, 0);
        col = 0;
        while (col < cols) {
            have = cellattr[row * cols + col];
            out_sgr(have);
            end = col;
            while (end < cols && cellattr[row * cols + end] == have) end++;
            /* append the run as bytes */
            {
                int n = end - col;
                if (n > 0) {
                    if ((size_t) n > sizeof obuf - olen) out_flush();
                    if ((size_t) n <= sizeof obuf) {
                        memcpy(obuf + olen, cell + row * cols + col,
                               (size_t) n);
                        olen += (size_t) n;
                    }
                }
            }
            col = end;
        }
        for (col = 0; col < cols; col++) {
            k = row * cols + col;
            prev_cell[k] = cell[k];
            prev_attr[k] = cellattr[k];
        }
    }
    prev_valid = 1;
    out_s("\033[0m");
    out_pos(cur_y, cur_x);
    out_flush();
}

/* Wait up to ms for fd to become readable: 1 yes, 0 no, -1 error. */
static int readable(int ms)
{
    fd_set       set;
    struct timeval tv;
    int          r;

    FD_ZERO(&set);
    FD_SET(fd, &set);
    if (ms >= 0) {
        tv.tv_sec = ms / 1000;
        tv.tv_usec = (ms % 1000) * 1000;
        r = select(fd + 1, &set, NULL, NULL, &tv);
    } else {
        r = select(fd + 1, &set, NULL, NULL, NULL);
    }
    return r > 0 ? 1 : r;
}

/* Next byte: wait_ms -1 blocks, 0 polls, >0 waits that long. */
static int getbyte(int wait_ms)
{
    unsigned char c;
    int           r;

    if (npush > 0) return push[--npush];
    r = readable(wait_ms);
    if (r <= 0) return -1;
    if (read(fd, &c, 1) != 1) return -1;
    return c;
}

static void pushbyte(int c)
{
    if (npush < (int) sizeof push) push[npush++] = (unsigned char) c;
}

/* Decode a CSI/SS3 sequence already collected in seq[0..n). */
static int decode(unsigned char *seq, int n)
{
    int i, num, last;

    if (n < 2) return 0;
    if (seq[0] == 'O') {
        switch (seq[1]) {
        case 'A': return KEY_UP;
        case 'B': return KEY_DOWN;
        case 'C': return KEY_RIGHT;
        case 'D': return KEY_LEFT;
        case 'H': return KEY_HOME;
        case 'F': return KEY_END;
        }
        return 0;
    }
    /* CSI: params then a final byte */
    num = 0;
    last = seq[n - 1];
    for (i = 1; i < n - 1; i++)
        if (seq[i] >= '0' && seq[i] <= '9')
            num = num * 10 + (seq[i] - '0');
    if (n == 2) {
        switch (last) {
        case 'A': return KEY_UP;
        case 'B': return KEY_DOWN;
        case 'C': return KEY_RIGHT;
        case 'D': return KEY_LEFT;
        case 'H': return KEY_HOME;
        case 'F': return KEY_END;
        }
        return 0;
    }
    if (last == '~') {
        switch (num) {
        case 1: case 7: return KEY_HOME;
        case 4: case 8: return KEY_END;
        case 3: return KEY_DC;
        case 5: return KEY_PPAGE;
        case 6: return KEY_NPAGE;
        }
    }
    return 0;
}

static int key_wait(int wait_ms)
{
    int           c, b, n, code, i;
    unsigned char seq[16];

    c = getbyte(wait_ms);
    if (c < 0) return ERR;
    if (c != 27) return c;

    /* Esc: collect a short sequence if one follows promptly. */
    b = getbyte(50);
    if (b < 0) return 27;
    if (b != '[' && b != 'O') {
        pushbyte(b);
        return 27;
    }
    seq[0] = (unsigned char) b;
    n = 1;
    while (n < (int) sizeof seq) {
        b = getbyte(50);
        if (b < 0) break;
        seq[n++] = (unsigned char) b;
        if (b >= 0x40 && b <= 0x7e) break;
    }
    code = decode(seq, n);
    if (code > 0) return code;
    /* unknown or incomplete: give the bytes back for tui.c's esc_alone */
    for (i = n - 1; i >= 0; i--) pushbyte(seq[i]);
    return 27;
}

int p9_getch(void)
{
    if (nodelay_on) return key_wait(0);
    return key_wait(timeout_ms < 0 ? -1 : timeout_ms);
}

void p9_flushinp(void)
{
    unsigned char b;
    int           n;

    npush = 0;
    /* APE's termios.h has no TCIFLUSH: drain what is already there. */
    for (n = 0; fd >= 0 && n < 128; n++) {
        if (readable(0) <= 0) break;
        if (read(fd, &b, 1) != 1) break;
    }
}
