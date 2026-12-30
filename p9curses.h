/*
 * p9curses.h -- just enough of curses for tui.c on Plan 9 (9front, APE).
 *
 * Plan 9 has no curses.  The TUI writes ANSI/VT100 escape sequences to
 * /dev/cons itself (p9curses.c): on the serial console the terminal at
 * the other end interprets them, and in rio run gork under vt(1), which
 * does too.  This header is the subset of the curses API tui.c calls,
 * as on KolibriOS and UEFI.
 */
#ifndef GORK_P9CURSES_H
#define GORK_P9CURSES_H

#include <stddef.h>

extern int LINES;
extern int COLS;
#define stdscr ((void *) 0)
#define curscr ((void *) 0)
#define flushinp()       p9_flushinp()

#define A_NORMAL    0x00
#define A_BOLD      0x01
#define A_DIM       0x02
#define A_REVERSE   0x04
#define COLOR_PAIR(n) ((n) << 4)

#define OK      0
#define ERR     (-1)

#define TRUE    1
#define FALSE   0

/* Keys tui.c switches on: gork's own ordinals above 0xff. */
#define KEY_ENTER     0x1AA
#define KEY_BACKSPACE 0x1AB
#define KEY_DC        0x1A9
#define KEY_LEFT      0x1A3
#define KEY_RIGHT     0x1A4
#define KEY_UP        0x1A1
#define KEY_DOWN      0x1A2
#define KEY_HOME      0x1A5
#define KEY_END       0x1A6
#define KEY_PPAGE     0x1A7
#define KEY_NPAGE     0x1A8
#define KEY_RESIZE    0x1AC

#define hline(ch, n)     p9_hline((ch), (n))
#define move(y, x)       p9_move((y), (x))
#define mvaddstr(y, x, s) (p9_move((y), (x)), p9_addstr((s)))
#define addstr(s)        p9_addstr((s))
#define waddnstr(w, s, n) p9_addnstr((s), (n))
#define attrset(a)       p9_attrset(a)
#define erase()          p9_erase()
#define clear()          p9_erase()
#define refresh()        p9_refresh()
#define clearok(w, b)    ((void) (w), (void) (b))
#define getch()          p9_getch()
#define nodelay(w, b)    p9_nodelay(b)
#define timeout(ms)      p9_timeout((ms))
#define keypad(w, b)     ((void) (w), (void) (b))
#define noecho()         ((void) 0)
#define cbreak()         ((void) 0)
#define start_color()    ((void) 0)
#define use_default_colors() ((void) 0)
#define init_pair(n, f, b) ((void) (n), (void) (f), (void) (b))
#define has_colors()     0
#define reset_shell_mode() p9_shell_mode()
#define reset_prog_mode()  p9_prog_mode()

int  initscr(void);
void endwin(void);
void p9_nodelay(int on);
void p9_timeout(int ms);
void p9_flushinp(void);
void p9_hline(int ch, int n);
void p9_move(int y, int x);
void p9_addstr(const char *s);
void p9_addnstr(const char *s, int n);
void p9_attrset(int a);
void p9_erase(void);
void p9_refresh(void);
int  p9_getch(void);
void p9_shell_mode(void);
void p9_prog_mode(void);

#endif /* GORK_P9CURSES_H */
