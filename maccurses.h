/*
 * maccurses.h -- just enough of curses for tui.c on the classic Mac OS.
 *
 * The classic Mac OS has no curses; mac/maccurses.c draws the same subset
 * tui.c calls onto gork's QuickDraw console window (mac/console.c), with
 * Monaco 9 cells and bold, dim and reverse styles.  Keys come through the
 * Mac's event queue (arrows, page, home, end, delete), as UTF-8 bytes.
 * The key ordinals are the ones tui.c uses on Plan 9 and UEFI.
 */
#ifndef GORK_MACCURSES_H
#define GORK_MACCURSES_H

#include <stddef.h>
#include "mac/mackeys.h"

extern int LINES;
extern int COLS;
#define stdscr ((void *) 0)
#define curscr ((void *) 0)
#define flushinp()       mac_flushinp()

#define A_NORMAL    0x00
#define A_BOLD      0x01
#define A_DIM       0x02
#define A_REVERSE   0x04
#define COLOR_PAIR(n) ((n) << 4)

#define OK      0
#define ERR     (-1)

#define TRUE    1
#define FALSE   0

#define KEY_ENTER     MAC_KEY_ENTER
#define KEY_BACKSPACE MAC_KEY_BACKSPACE
#define KEY_DC        MAC_KEY_DC
#define KEY_LEFT      MAC_KEY_LEFT
#define KEY_RIGHT     MAC_KEY_RIGHT
#define KEY_UP        MAC_KEY_UP
#define KEY_DOWN      MAC_KEY_DOWN
#define KEY_HOME      MAC_KEY_HOME
#define KEY_END       MAC_KEY_END
#define KEY_PPAGE     MAC_KEY_PPAGE
#define KEY_NPAGE     MAC_KEY_NPAGE
#define KEY_RESIZE    MAC_KEY_RESIZE

#define hline(ch, n)     mac_hline((ch), (n))
#define move(y, x)       mac_move((y), (x))
#define mvaddstr(y, x, s) (mac_move((y), (x)), mac_addstr((s)))
#define addstr(s)        mac_addstr((s))
#define waddnstr(w, s, n) mac_addnstr((s), (n))
#define attrset(a)       mac_attrset(a)
#define erase()          mac_erase()
#define clear()          mac_erase()
#define refresh()        mac_refresh()
#define clearok(w, b)    ((void) (w), (void) (b))
#define getch()          mac_getch()
#define nodelay(w, b)    mac_nodelay(b)
#define timeout(ms)      mac_timeout((ms))
#define keypad(w, b)     ((void) (w), (void) (b))
#define noecho()         ((void) 0)
#define cbreak()         ((void) 0)
#define start_color()    ((void) 0)
#define use_default_colors() ((void) 0)
#define init_pair(n, f, b) ((void) (n), (void) (f), (void) (b))
#define has_colors()     0
#define endwin()         mac_endwin()
#define reset_shell_mode() ((void) 0)
#define reset_prog_mode()  ((void) 0)

int  initscr(void);
void mac_nodelay(int on);
void mac_timeout(int ms);
void mac_flushinp(void);
void mac_hline(int ch, int n);
void mac_move(int y, int x);
void mac_addstr(const char *s);
void mac_addnstr(const char *s, int n);
void mac_attrset(int a);
void mac_erase(void);
void mac_refresh(void);
int  mac_getch(void);
void mac_endwin(void);

#endif /* GORK_MACCURSES_H */
