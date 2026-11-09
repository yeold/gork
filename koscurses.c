/*
 * koscurses.c -- the curses subset tui.c calls, over console.obj.  See
 * koscurses.h.
 *
 * The screen is a grid of cells here, written by move(), addstr() and
 * hline(); refresh() sends the whole grid to console.obj, which has no
 * incremental update and does not need one at 80x25.  So drawing is cheap
 * and only refresh() touches the guest's window.
 */
#include <string.h>

#include "koscurses.h"
#include "kosscreen.h"

int LINES;
int COLS;

static int cur_y, cur_x;
static int attr;
static int nodelay_on;              /* getch() must not block */
static int timeout_ms;              /* and when it may: how long to wait */

/* curses' nodelay() and timeout() say both. */
void kos_nodelay(int on) { nodelay_on = on; }
void kos_timeout(int ms) { timeout_ms = ms; nodelay_on = 0; }

/* Drop the keys waiting: tui_poll_abort does this after Esc. */
void kos_flushinp(void)
{
    int n;

    for (n = 0; n < 64; n++)
        if (kos_screen_getch() <= 0) break;
}

/* tui.c's attributes, as console.obj's flag byte: text on black. */
static unsigned style_of(int a)
{
    unsigned s;

    if (a & A_REVERSE) {
        /* the status bar for A_REVERSE, an approvaL prompt's title for
           the rest */
        s = KOSS_STYLE_STATUS;
        if (a & A_BOLD) s = 0x8f;               /* white on grey */
        else if (a & A_DIM) s = 0x87;           /* grey on grey */
        return s;
    }
    if (a & A_DIM) s = KOSS_STYLE_DIM;          /* grey */
    else s = KOSS_STYLE_PLAIN;                  /* white, or bright white */
    return s;
}

int initscr(void)
{
    if (kos_screen_init("gork") != 0) return ERR;
    LINES = kos_screen_rows();
    COLS = kos_screen_cols();
    cur_y = cur_x = 0;
    attr = A_NORMAL;
    return OK;
}

void kos_erase(void)
{
    kos_screen_clear();
    cur_y = cur_x = 0;
}

void kos_move(int y, int x)
{
    cur_y = y;
    cur_x = x;
}

void kos_attrset(int a)
{
    attr = a;
    kos_screen_style((int) style_of(a));
}

/* One character, advancing as curses does; nothing wraps, because tui.c
   never writes past the width it computed. */
static void putch(int ch)
{
    kos_screen_putc(cur_y, cur_x, ch);
    cur_x++;
}

void kos_hline(int ch, int n)
{
    while (n-- > 0) putch(ch);
}

void kos_addnstr(const char *s, int n)
{
    int i;

    for (i = 0; i < n && s[i] != '\0'; i++) putch((unsigned char) s[i]);
}

void kos_addstr(const char *s)
{
    kos_addnstr(s, (int) strlen(s));
}

void kos_refresh(void)
{
    kos_screen_flush();
    kos_screen_cursor(cur_y, cur_x);
}

int kos_getch(void)
{
    int waited = 0, c;

    /* tui_poll_abort runs this with nodelay on, every 50 ms while a reply
       is in flight, so it must return ERR rather than block there; the
       input loop runs it with nodelay off and wants a key, and esc_alone()
       with a timeout.  console.obj's getch2 never blocks, so waiting here
       is a poll of the event queue -- which also keeps the window alive
       while it waits. */
    for (;;) {
        c = kos_screen_getch();
        if (c > 0) return c;
        if (nodelay_on) return ERR;
        if (timeout_ms > 0 && waited >= timeout_ms) {
            timeout_ms = 0;
            return ERR;
        }
        /* ~20 ms, then look again */
        { int r; __asm__ __volatile__("int $0x40" : "=a"(r)
                                     : "a"(5), "b"(2)); }
        waited += 20;
    }
}
