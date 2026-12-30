/*
 * console.h -- gork's console window on the classic Mac OS (console.c).
 *
 * Batch mode writes lines with con_write and reads them with con_readline.
 * The TUI (maccurses.c, on gork's half) draws a cell screen with the
 * con_tui_* calls and gets keys from con_getkey (UTF-8 bytes and the
 * MAC_KEY_* codes in mackeys.h).
 */
#ifndef GORK_MAC_CONSOLE_H
#define GORK_MAC_CONSOLE_H

int  con_init(void);                    /* the Toolbox, and the window */
void con_write(const char *p, unsigned long n);
int  con_readline(char *buf, unsigned long size);  /* its length, or -1
                                                       when the user quits */
void con_idle(void);                    /* the window's own events */

/* the TUI's screen, over the same window */
int  con_tui_cols(void);
int  con_tui_rows(void);
void con_tui_begin(void (*repaint)(void));
void con_tui_end(void);
void con_tui_clear(void);
void con_tui_cell(int r, int c, unsigned char ch, int style);
void con_tui_cursor(int r, int c);
int  con_getkey(void);                  /* next key, or -1 if none */
int  con_interrupt(void);               /* 1 if Command-period was pressed */

/* style bits for con_tui_cell (the same values as the curses shim's A_*) */
#define CON_STYLE_BOLD    0x01
#define CON_STYLE_DIM     0x02
#define CON_STYLE_REVERSE 0x04

#endif /* GORK_MAC_CONSOLE_H */
