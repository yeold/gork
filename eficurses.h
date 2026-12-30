/*
 * eficurses.h -- just enough of curses for tui.c on UEFI.
 *
 * tui.c is written against curses and is covered by the suites on every
 * other system, so the port keeps it as it is and gives it this: the
 * subset it actually calls, over the firmware's simple text console
 * (eficurses.c).  Not a curses implementation -- no windows, no pads, no
 * line drawing -- only what the chat pane, the input line and the
 * approval prompt use.
 *
 * The attributes are gork's own bits, mapped onto the UEFI console's
 * foreground/background byte in eficurses.c.  COLOR_PAIR(n) is kept so
 * tui.c's colour table compiles, though UEFI has no has_colors() here
 * (the console's 16 colours would do; not needed for the chat pane).
 */
#ifndef GORK_EFICURSES_H
#define GORK_EFICURSES_H

#include <stddef.h>

extern int LINES;
extern int COLS;
#define stdscr ((void *) 0)
#define curscr ((void *) 0)
#define flushinp()       ef_flushinp()

#define A_NORMAL    0x00
#define A_BOLD      0x01
#define A_DIM       0x02
#define A_REVERSE   0x04
#define COLOR_PAIR(n) ((n) << 4)

#define OK      0
#define ERR     (-1)

#define TRUE    1
#define FALSE   0

/* Keys tui.c switches on.  Enter, Backspace and Esc are plain characters
   from the console; the rest are gork's own ordinals above 0xff, as the
   firmware's scan codes are not curses' KEY_ values. */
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

#define hline(ch, n)     ef_hline((ch), (n))
#define move(y, x)       ef_move((y), (x))
#define mvaddstr(y, x, s) (ef_move((y), (x)), ef_addstr((s)))
#define addstr(s)        ef_addstr((s))
#define waddnstr(w, s, n) ef_addnstr((s), (n))
#define attrset(a)       ef_attrset(a)
#define erase()          ef_erase()
#define clear()          ef_erase()
#define refresh()        ef_refresh()
#define clearok(w, b)    ((void) (w), (void) (b))
#define getch()          ef_getch()
#define nodelay(w, b)    ef_nodelay(b)
#define timeout(ms)      ef_timeout((ms))
#define keypad(w, b)     ((void) (w), (void) (b))
#define noecho()         ((void) 0)
#define cbreak()         ((void) 0)
#define start_color()    ((void) 0)
#define use_default_colors() ((void) 0)
#define init_pair(n, f, b) ((void) (n), (void) (f), (void) (b))
#define has_colors()     0
#define endwin()         ef_endwin()
#define reset_shell_mode() ((void) 0)
#define reset_prog_mode()  ((void) 0)

int  initscr(void);
void ef_nodelay(int on);
void ef_timeout(int ms);
void ef_flushinp(void);
void ef_hline(int ch, int n);
void ef_move(int y, int x);
void ef_addstr(const char *s);
void ef_addnstr(const char *s, int n);
void ef_attrset(int a);
void ef_erase(void);
void ef_refresh(void);
int  ef_getch(void);
void ef_endwin(void);

#endif /* GORK_EFICURSES_H */
