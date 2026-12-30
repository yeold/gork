/*
 * mackeys.h -- key codes shared by the Mac console, the glue and the curses
 * shim (console.c, glue.c, maccurses.h).  Plain characters and UTF-8 bytes
 * are 0..255; the keys tui.c switches on are the ordinals it also uses on
 * Plan 9 and UEFI.  Command-period and Command-Q / the close box are not
 * curses keys: glue.c and console.c pass them on as their own codes.
 */
#ifndef GORK_MAC_KEYS_H
#define GORK_MAC_KEYS_H

#define MAC_KEY_UP        0x1A1
#define MAC_KEY_DOWN      0x1A2
#define MAC_KEY_LEFT      0x1A3
#define MAC_KEY_RIGHT     0x1A4
#define MAC_KEY_HOME      0x1A5
#define MAC_KEY_END       0x1A6
#define MAC_KEY_PPAGE     0x1A7
#define MAC_KEY_NPAGE     0x1A8
#define MAC_KEY_DC        0x1A9
#define MAC_KEY_ENTER     0x1AA
#define MAC_KEY_BACKSPACE 0x1AB
#define MAC_KEY_RESIZE    0x1AC
#define MAC_KEY_INTR      0x1AD      /* Command-period */
#define MAC_KEY_QUIT      0x1AE      /* Command-Q, the close box */

#endif /* GORK_MAC_KEYS_H */
