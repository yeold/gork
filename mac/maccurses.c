/*
 * maccurses.c -- the curses subset tui.c calls, on the classic Mac OS's
 * QuickDraw console window.  See maccurses.h.
 *
 * The screen is a grid of cells; refresh() draws only the cells that
 * changed since the last frame and the underline cursor, and on the
 * update event a full repaint comes from the window's port.  Keys come
 * from glue.c's key source (the event queue, or the lines of gork.in in
 * a test), as UTF-8 bytes and the MAC_KEY_* codes; on the Mac there are
 * no escape-sequence bytes to wait for, so a positive timeout is a poll.
 * When the TUI ends, the current screen is written to gork's transcript
 * (gork.out) and the console's batch grid is put back.
 */
#include <string.h>

#include "../maccurses.h"
#include "console.h"
#include "roman.h"

#define MAXR 60
#define MAXC 132

int LINES;
int COLS;

static unsigned char scr[MAXR][MAXC];
static int           sty[MAXR][MAXC];
static unsigned char prev[MAXR][MAXC];
static int           psty[MAXR][MAXC];
static int           cur_y, cur_x, cur_attr;
static int           prev_cur_y, prev_cur_x;
static int           inited;
static int           nodelay_on;
static int           timeout_ms = -1;

extern int  bb_console_key(int poll);
extern void bb_udelay(unsigned us);
extern void mac_tui_out(const char *p, size_t n);

static void put_roman(unsigned char ch)
{
    if (cur_y < 0 || cur_y >= LINES || cur_x < 0 || cur_x >= COLS) {
        cur_x++;
        return;
    }
    scr[cur_y][cur_x] = ch;
    sty[cur_y][cur_x] = cur_attr;
    cur_x++;
}

static void add_utf8(const char *s, int n)
{
    int           i = 0, need, k;
    unsigned char c;
    unsigned long u;

    while (i < n && s[i] != '\0') {
        c = (unsigned char) s[i++];
        if (c < 0x80) {
            put_roman(roman_from_unicode(c));
            continue;
        }
        if ((c & 0xE0) == 0xC0) { u = c & 0x1F; need = 1; }
        else if ((c & 0xF0) == 0xE0) { u = c & 0x0F; need = 2; }
        else if ((c & 0xF8) == 0xF0) { u = c & 0x07; need = 3; }
        else { put_roman('?'); continue; }
        for (k = 0; k < need; k++) {
            if (i < n && ((unsigned char) s[i] & 0xC0) == 0x80)
                u = (u << 6) | ((unsigned char) s[i++] & 0x3F);
            else {
                u = '?';
                break;
            }
        }
        put_roman(roman_from_unicode(u));
    }
}

void mac_move(int y, int x)
{
    cur_y = y;
    cur_x = x;
}

void mac_attrset(int a)
{
    cur_attr = a;
}

void mac_hline(int ch, int n)
{
    while (n-- > 0) put_roman((unsigned char) ch);
}

void mac_addnstr(const char *s, int n)
{
    add_utf8(s, n);
}

void mac_addstr(const char *s)
{
    add_utf8(s, (int) strlen(s));
}

void mac_erase(void)
{
    int r, c;

    for (r = 0; r < LINES; r++)
        for (c = 0; c < COLS; c++) {
            scr[r][c] = ' ';
            sty[r][c] = A_NORMAL;
        }
    cur_y = cur_x = 0;
}

/* the update event, and a fresh initscr(): paint the whole screen */
static void repaint(void)
{
    int r, c;

    con_tui_clear();
    for (r = 0; r < LINES; r++)
        for (c = 0; c < COLS; c++) {
            con_tui_cell(r, c, scr[r][c], sty[r][c] & 7);
            prev[r][c] = scr[r][c];
            psty[r][c] = sty[r][c];
        }
    if (cur_y >= 0 && cur_y < LINES && cur_x >= 0 && cur_x < COLS) {
        con_tui_cursor(cur_y, cur_x);
        prev_cur_y = cur_y;
        prev_cur_x = cur_x;
    } else
        prev_cur_y = prev_cur_x = -1;
}

void mac_refresh(void)
{
    int r, c;

    if (!inited) return;
    for (r = 0; r < LINES; r++)
        for (c = 0; c < COLS; c++)
            if (scr[r][c] != prev[r][c] || sty[r][c] != psty[r][c]) {
                con_tui_cell(r, c, scr[r][c], sty[r][c] & 7);
                prev[r][c] = scr[r][c];
                psty[r][c] = sty[r][c];
            }
    if (prev_cur_y >= 0 && prev_cur_y < LINES &&
        prev_cur_x >= 0 && prev_cur_x < COLS)
        con_tui_cell(prev_cur_y, prev_cur_x, scr[prev_cur_y][prev_cur_x],
                     sty[prev_cur_y][prev_cur_x] & 7);
    if (cur_y >= 0 && cur_y < LINES && cur_x >= 0 && cur_x < COLS) {
        con_tui_cursor(cur_y, cur_x);
        prev_cur_y = cur_y;
        prev_cur_x = cur_x;
    } else
        prev_cur_y = prev_cur_x = -1;
}

int initscr(void)
{
    int r, c;

    if (con_tui_cols() <= 0 || con_tui_rows() <= 0) return ERR;
    LINES = con_tui_rows();
    COLS = con_tui_cols();
    if (LINES > MAXR) LINES = MAXR;
    if (COLS > MAXC) COLS = MAXC;
    for (r = 0; r < LINES; r++)
        for (c = 0; c < COLS; c++) {
            scr[r][c] = prev[r][c] = ' ';
            sty[r][c] = psty[r][c] = A_NORMAL;
        }
    cur_y = cur_x = 0;
    cur_attr = A_NORMAL;
    prev_cur_y = prev_cur_x = -1;
    nodelay_on = 0;
    timeout_ms = -1;
    inited = 1;
    con_tui_begin(repaint);
    repaint();
    return OK;
}

/* The TUI's last frame, as UTF-8 lines, to the transcript (gork.out). */
static void dump(void)
{
    char          buf[4096];
    size_t        len = 0;
    int           r, c, last, n;
    char          u[3];

    for (r = 0; r < LINES; r++) {
        last = COLS - 1;
        while (last >= 0 && scr[r][last] == ' ') last--;
        if (last < 0) continue;
        for (c = 0; c <= last; c++) {
            n = roman_to_utf8(scr[r][c], u);
            if (len + (size_t) n + 1 >= sizeof buf) {
                mac_tui_out(buf, len);
                len = 0;
            }
            memcpy(buf + len, u, (size_t) n);
            len += (size_t) n;
        }
        buf[len++] = '\n';
        if (len >= sizeof buf - 2) {
            mac_tui_out(buf, len);
            len = 0;
        }
    }
    if (len > 0) mac_tui_out(buf, len);
}

void mac_endwin(void)
{
    if (!inited) return;
    dump();
    con_tui_end();
    inited = 0;
    cur_y = cur_x = 0;
    cur_attr = A_NORMAL;
    nodelay_on = 0;
    timeout_ms = -1;
}

void mac_nodelay(int on)
{
    nodelay_on = on;
}

void mac_timeout(int ms)
{
    timeout_ms = ms;
    nodelay_on = (ms == 0);
}

void mac_flushinp(void)
{
    int i;

    for (i = 0; i < 64; i++)
        if (bb_console_key(1) < 0) break;
}

int mac_getch(void)
{
    int c;

    if (nodelay_on || timeout_ms > 0) {
        c = bb_console_key(1);
        if (c < 0) return ERR;
    } else {
        for (;;) {
            c = bb_console_key(0);
            if (c >= 0) break;
            bb_udelay(1000);            /* ~16 ms, and SystemTask() runs */
        }
    }
    if (c == MAC_KEY_QUIT) return 4;    /* ^D: quit on an empty line */
    if (c == MAC_KEY_INTR) return 27;   /* Command-period as Esc */
    return c;
}
