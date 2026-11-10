/*
 * kosscreen.c -- the screen, for the KolibriOS build of tui.c.  See
 * kosscreen.h.
 *
 * console.obj is loaded through system call 68 subfunction 19 (_ksys_dlopen
 * in sys/ksys.h) and its functions are called through the table it returns.
 * Its exports are __stdcall, so each is taken as a function pointer of the
 * right shape and called normally.
 *
 * Two things about it were measured in the guest (2026-11-06) and are not
 * obvious from its documentation:
 *   - con_kbhit()/con_getch2() see nothing unless the program drains the
 *     window's event queue: check_event() (68.11) must run first.  A
 *     blocking con_getch() does that for itself, which is why the library's
 *     own examples look fine without it.
 *   - Writing at a position and then writing again at another leaves the
 *     first text in place, so a full repaint per frame is what it wants.
 */
#include <string.h>

#include <sys/ksys.h>

#include "kosscreen.h"

/* console.obj's exports are __stdcall: the callee pops the arguments.  A
   pointer declared without it makes the caller pop them too, and the stack
   goes 20 bytes off per call -- it survives the first call and dies on the
   return into initscr(). */
#define STDCALL __attribute__((stdcall))
static void     (STDCALL *con_exit)(int);
static void     (STDCALL *con_cls)(void);
static void     (STDCALL *con_write_string)(const char *, unsigned);
static void     (STDCALL *con_set_cursor_pos)(int, int);
static int      (STDCALL *con_kbhit)(void);
static unsigned short (STDCALL *con_getch2)(void);
static unsigned (STDCALL *con_set_flags)(unsigned);
static void     (STDCALL *con_set_title)(const char *);

static int      rows = 25, cols = 80;
static unsigned style = KOSS_STYLE_PLAIN;

/* One character per cell, and the style it was written with, so that a
   repaint can be sent a run of one style at a time. */
static char     cell[KOSS_MAX_ROWS * KOSS_MAX_COLS];
static unsigned cellstyle[KOSS_MAX_ROWS * KOSS_MAX_COLS];

static void sym(void *lib, const char *name, void **into)
{
    *into = _ksys_dlsym((ksys_dll_t *) lib, name);
}

int kos_screen_init(const char *title)
{
    void *lib = _ksys_dlopen("/sys/lib/console.obj");

    if (lib == NULL) return -1;
    sym(lib, "con_exit", (void **) &con_exit);
    sym(lib, "con_cls", (void **) &con_cls);
    sym(lib, "con_write_string", (void **) &con_write_string);
    sym(lib, "con_set_cursor_pos", (void **) &con_set_cursor_pos);
    sym(lib, "con_kbhit", (void **) &con_kbhit);
    sym(lib, "con_getch2", (void **) &con_getch2);
    sym(lib, "con_set_flags", (void **) &con_set_flags);
    sym(lib, "con_set_title", (void **) &con_set_title);
    if (con_cls == NULL || con_write_string == NULL ||
        con_set_cursor_pos == NULL || con_set_flags == NULL ||
        con_set_title == NULL)
        return -1;

    /* An 80x25 window, the SDK libc's own: it makes one before main (the
       app header says subsystem 3), so taking that one over instead of
       calling con_init() again is what keeps the keys coming.  Two windows
       of one thread, and the desktop hands the keys to whichever it stacked
       on top -- measured, about one boot in four got none.  Its con_init
       asked for the same 80x25 this uses, so the title is all that is left.

       The whole chat is redrawn each frame, so the console's own scrollback
       is not used, and the window is 25 rows high whatever the console is:
       `rows` is 25 too, as a taller value writes below it, onto the
       desktop. */
    con_set_title(title != NULL ? title : "gork");
    cols = KOSS_MAX_COLS;
    rows = 25;
    memset(cell, ' ', sizeof cell);
    memset(cellstyle, 0, sizeof cellstyle);
    con_cls();
    return 0;
}

void kos_screen_end(void)
{
    /* 0: the window stays on screen, marked [Finished], as the library's
       examples leave it -- the answer is still there to read. */
    if (con_exit != NULL) con_exit(0);
}

int kos_screen_rows(void) { return rows; }
int kos_screen_cols(void) { return cols; }

void kos_screen_clear(void)
{
    memset(cell, ' ', sizeof cell);
    if (con_cls != NULL) con_cls();
}

void kos_screen_style(int s) { style = (unsigned) s; }

void kos_screen_putc(int row, int col, int ch)
{
    if (row < 0 || row >= rows || col < 0 || col >= cols) return;
    cell[row * KOSS_MAX_COLS + col] = (char) ch;
    cellstyle[row * KOSS_MAX_COLS + col] = style;
}

void kos_screen_cursor(int row, int col)
{
    if (con_set_cursor_pos != NULL) con_set_cursor_pos(col, row);
}

/* Every row, a run of one style at a time: console.obj sets the colour for
   a whole write, and has no per-cell call. */
void kos_screen_flush(void)
{
    char line[KOSS_MAX_COLS + 1];
    int  row, col;

    for (row = 0; row < rows; row++) {
        col = 0;
        while (col < cols) {
            unsigned s = cellstyle[row * KOSS_MAX_COLS + col];
            int      end = col;

            while (end < cols && cellstyle[row * KOSS_MAX_COLS + end] == s)
                end++;
            con_set_flags(s);
            con_set_cursor_pos(col, row);
            memcpy(line, cell + row * KOSS_MAX_COLS + col,
                   (size_t) (end - col));
            con_write_string(line, (unsigned) (end - col));
            col = end;
        }
    }
}

void kos_screen_pump(void)
{
    /* 68.11: takes one event off the window's queue, or returns at once if
       there is none.  Nothing else hands console.obj its keys. */
    (void) _ksys_check_event();
}

int kos_screen_getch(void)
{
    int c;

    kos_screen_pump();
    if (con_kbhit == NULL || con_getch2 == NULL || !con_kbhit())
        return -1;
    c = (int) con_getch2();
    /* Only ax is meaningful: the high byte is the keyboard scan code, so
       'h' arrives as 0x2368.  A key with an ASCII byte keeps only that; an
       extended key (Left is 0x4b00) has no low byte and keeps its code. */
    if (c & 0xff) c &= 0xff;
    return c;
}
