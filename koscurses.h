/*
 * koscurses.h -- just enough of curses for tui.c on KolibriOS.
 *
 * tui.c is written against curses and is covered by the suites on every
 * other system, so the port keeps it as it is and gives it this: the
 * subset it actually calls, over console.obj (kosscreen.c).  Not a curses
 * implementation -- no windows, no pads, no line drawing -- only what the
 * chat pane, the input line and the approval prompt use.
 *
 * The attributes are KolibriOS's own, from console.obj's flag mask: one
 * foreground and one background colour for a whole run of characters.
 * A_REVERSE swaps them; A_BOLD and A_DIM pick bright or grey text.
 */
#ifndef GORK_KOSCURSES_H
#define GORK_KOSCURSES_H

#include <stddef.h>

/* the screen, as curses reports it after initscr() */
extern int LINES;
extern int COLS;
#define stdscr ((void *) 0)            /* never passed: there is one screen */
#define curscr ((void *) 0)
#define flushinp()       kos_flushinp()

/* attributes: not a bit mask curses would recognise, but nothing here mixes
   them, and each maps onto a console.obj flag byte */
#define A_NORMAL    0x00
#define A_BOLD      0x01
#define A_DIM       0x02
#define A_REVERSE   0x04
#define COLOR_PAIR(n) ((n) << 4)

#define OK      0
#define ERR     (-1)

#define TRUE    1
#define FALSE   0

/* keys tui.c switches on.  Enter and Backspace are plain characters here,
   so they are already handled by tui.c's own cases and these two are left
   as curses' ordinals that never match.  The rest are console.obj's
   extended codes (measured in the guest): 0x4b00 is Left, 0x4d00 Right,
   0x4800 Up, 0x5000 Down, 0x4700 Home, 0x4f00 End, 0x5300 Delete, 0x4900
   and 0x5100 the page keys. */
#define KEY_ENTER   0xffff
#define KEY_BACKSPACE 0xfffe
#define KEY_DC      0x5300
#define KEY_LEFT    0x4b00
#define KEY_RIGHT   0x4d00
#define KEY_UP      0x4800
#define KEY_DOWN    0x5000
#define KEY_HOME    0x4700
#define KEY_END     0x4f00
#define KEY_PPAGE   0x4900
#define KEY_NPAGE   0x5100
#define KEY_RESIZE  0xffff             /* never sent by console.obj */

#define hline(ch, n)     kos_hline((ch), (n))
#define move(y, x)       kos_move((y), (x))
#define mvaddstr(y, x, s) (kos_move((y), (x)), kos_addstr((s)))
#define addstr(s)        kos_addstr((s))
#define waddnstr(w, s, n) kos_addnstr((s), (n))
#define attrset(a)       kos_attrset(a)
#define erase()          kos_erase()
#define refresh()        kos_refresh()
#define clearok(w, b)    ((void) (w), (void) (b))
#define getch()          kos_getch()
#define nodelay(w, b)    kos_nodelay(b)
#define timeout(ms)      kos_timeout((ms))
#define keypad(w, b)     ((void) (w), (void) (b))
#define noecho()         ((void) 0)
#define cbreak()         ((void) 0)
#define start_color()    ((void) 0)
#define use_default_colors() ((void) 0)
#define init_pair(n, f, b) ((void) (n), (void) (f), (void) (b))
#define has_colors()     1
#define endwin()         ((void) 0)
#define reset_shell_mode() ((void) 0)
#define reset_prog_mode()  ((void) 0)
#define COLS_INIT 80

int  initscr(void);
void kos_nodelay(int on);
void kos_timeout(int ms);
void kos_flushinp(void);
void kos_hline(int ch, int n);
void kos_move(int y, int x);
void kos_addstr(const char *s);
void kos_addnstr(const char *s, int n);
void kos_attrset(int a);
void kos_erase(void);
void kos_refresh(void);
int  kos_getch(void);

#endif /* GORK_KOSCURSES_H */
