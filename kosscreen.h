/*
 * kosscreen.h -- the screen, for the KolibriOS build of tui.c.
 *
 * The system has no curses.  What it has is console.obj, the GUI console
 * window that any program loads from /sys/lib/console.obj, with character
 * cells, cursor addressing, colours and keys (docs/build/kolibrios.md).
 * tui.c asks curses for a closed set of things -- erase(), move(), a
 * character with an attribute, refresh(), and a key that does not block --
 * so this is that set, on console.obj.
 *
 * The colours are console.obj's own: one foreground and one background for
 * the whole run of characters, since it has no per-cell colour call.
 */
#ifndef GORK_KOSSCREEN_H
#define GORK_KOSSCREEN_H

#define KOSS_MAX_ROWS 40
#define KOSS_MAX_COLS 80

/* The window, titled `title`.  0, or -1 if console.obj will not load. */
int  kos_screen_init(const char *title);
void kos_screen_end(void);

int  kos_screen_rows(void);
int  kos_screen_cols(void);

/* The styles tui.c uses, as console.obj's flags: 0x01/0x02/0x04 are
   blue/green/red and 0x08 makes them bright, so white is 0x07 and bright
   white 0x0f -- 0x08 alone is bright black, which is invisible. */
#define KOSS_STYLE_PLAIN   0x0f              /* bright white */
#define KOSS_STYLE_STATUS  0x8f              /* bright white on bright grey */
#define KOSS_STYLE_DIM     0x07              /* grey */

void kos_screen_clear(void);
void kos_screen_style(int style);
void kos_screen_putc(int row, int col, int ch);
void kos_screen_cursor(int row, int col);
void kos_screen_flush(void);

/* A key code, or -1 if none waits.  Pumps the window's event queue first:
   without that console.obj never sees a key (measured in the guest). */
int  kos_screen_getch(void);

/* Just pump the queue, for a loop that is not reading keys this time. */
void kos_screen_pump(void);

#endif /* GORK_KOSSCREEN_H */
