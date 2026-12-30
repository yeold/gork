/*
 * eficurses.c -- the curses subset tui.c calls, over the UEFI console
 * (ConOut's SimpleTextOutput and ConIn's SimpleTextInput).  See
 * eficurses.h.
 *
 * The console is a grid of character/attribute cells with cursor
 * addressing (SetCursorPosition) and a write call that prints a wide
 * string at the cursor (OutputString), so, as on KolibriOS, the screen
 * is a grid here and refresh() sends only the rows that changed.
 *
 * The shell hands a program its StdIn and StdOut handles; the TUI does
 * not use those, because the shell's line editing and scrollback would
 * sit between gork and the keys.  tui.c has already pointed fds 1 and 2
 * at a capture file by the time drawing starts, so nothing printed in
 * the pane reaches the console: only this file's own calls do.
 */
#include <stddef.h>
#include <string.h>

#include "uefi/efi.h"
#include "eficurses.h"

/* console attribute byte: background in the high nibble, foreground low */
#define EFI_BLACK       0x00
#define EFI_BLUE        0x01
#define EFI_GREEN       0x02
#define EFI_CYAN        0x03
#define EFI_LIGHTGRAY   0x07
#define EFI_DARKGRAY    0x08
#define EFI_WHITE       0x0f
#define EFI_BG_LIGHTGRAY 0x70

#define EF_MAX_ROWS 60
#define EF_MAX_COLS 200

int LINES;
int COLS;

static CHAR16     cell[EF_MAX_ROWS * EF_MAX_COLS];
static unsigned char attr_cell[EF_MAX_ROWS * EF_MAX_COLS];
static CHAR16     prev_cell[EF_MAX_ROWS * EF_MAX_COLS];
static unsigned char prev_attr[EF_MAX_ROWS * EF_MAX_COLS];
static int        dirty[EF_MAX_ROWS];
static int        rows = 25, cols = 80;
static int        cur_y, cur_x;
static int        attr = A_NORMAL;
static int        nodelay_on;
static int        timeout_ms = -1;
static int        inited;
static int        prev_valid;

static EFI_SIMPLE_TEXT_OUTPUT_PROTOCOL *out(void)
{
    return efi_st->ConOut;
}

static EFI_SIMPLE_TEXT_INPUT_PROTOCOL *in(void)
{
    return efi_st->ConIn;
}

void ef_nodelay(int on) { nodelay_on = on; }
void ef_timeout(int ms) { timeout_ms = ms; nodelay_on = (ms == 0); }

/* The console's attribute byte for an attribute tui.c set. */
static unsigned char efi_attr(int a)
{
    if (a & A_REVERSE) return EFI_BG_LIGHTGRAY | EFI_BLACK;
    if (a & A_BOLD)    return EFI_WHITE;
    if (a & A_DIM)     return EFI_DARKGRAY;
    return EFI_LIGHTGRAY;
}

int initscr(void)
{
    UINTN m, c, r;

    if (efi_st == NULL || efi_st->ConOut == NULL || efi_st->ConIn == NULL)
        return ERR;
    m = efi_st->ConOut->Mode != NULL ? (UINTN) efi_st->ConOut->Mode->Mode : 0;
    c = 80;
    r = 25;
    if (efi_st->ConOut->QueryMode != NULL &&
        efi_st->ConOut->QueryMode(out(), m, &c, &r) != EFI_SUCCESS) {
        c = 80;
        r = 25;
    }
    if ((int) r > EF_MAX_ROWS) r = EF_MAX_ROWS;
    if ((int) c > EF_MAX_COLS) c = EF_MAX_COLS;
    if (r == 0 || c == 0) { r = 25; c = 80; }
    rows = (int) r;
    cols = (int) c;
    LINES = rows;
    COLS = cols;
    cur_y = cur_x = 0;
    attr = A_NORMAL;
    memset(cell, 0, sizeof cell);
    memset(attr_cell, 0, sizeof attr_cell);
    memset(dirty, 0, sizeof dirty);
    prev_valid = 0;
    if (out()->ClearScreen != NULL) out()->ClearScreen(out());
    if (out()->SetAttribute != NULL) out()->SetAttribute(out(), EFI_LIGHTGRAY);
    inited = 1;
    return OK;
}

void ef_erase(void)
{
    int i;

    for (i = 0; i < rows * cols; i++) {
        cell[i] = ' ';
        attr_cell[i] = 0;
    }
    for (i = 0; i < rows; i++) dirty[i] = 1;
    cur_y = cur_x = 0;
}

void ef_move(int y, int x)
{
    cur_y = y;
    cur_x = x;
}

void ef_attrset(int a)
{
    attr = a;
}

static void putch(int ch)
{
    int idx;

    if (cur_y < 0 || cur_y >= rows || cur_x < 0 || cur_x >= cols) return;
    idx = cur_y * cols + cur_x;
    cell[idx] = (CHAR16) (unsigned char) ch;
    attr_cell[idx] = (unsigned char) attr;
    dirty[cur_y] = 1;
    cur_x++;
}

void ef_hline(int ch, int n)
{
    while (n-- > 0) putch(ch);
}

void ef_addnstr(const char *s, int n)
{
    int i;

    for (i = 0; i < n && s[i] != '\0'; i++) putch((unsigned char) s[i]);
}

void ef_addstr(const char *s)
{
    ef_addnstr(s, (int) strlen(s));
}

/* Send one changed row: a run of one attribute at a time, then the cursor
   set back where tui.c asked for it.  Rows are compared before and after
   so an unchanged row costs nothing. */
void ef_refresh(void)
{
    static CHAR16 line[EF_MAX_COLS + 1];
    int    row, col, k, changed;
    unsigned char want, have;

    if (!inited) return;
    for (row = 0; row < rows; row++) {
        changed = 0;
        if (dirty[row] || !prev_valid) changed = 1;
        if (!changed)
            for (col = 0; col < cols; col++) {
                k = row * cols + col;
                if (cell[k] != prev_cell[k] ||
                    attr_cell[k] != prev_attr[k]) {
                    changed = 1;
                    break;
                }
            }
        if (!changed) continue;
        col = 0;
        while (col < cols) {
            have = attr_cell[row * cols + col];
            k = 0;
            while (col < cols && attr_cell[row * cols + col] == have) {
                line[k++] = cell[row * cols + col];
                col++;
            }
            line[k] = 0;
            want = efi_attr(have);
            if (out()->SetAttribute != NULL) out()->SetAttribute(out(), want);
            if (out()->SetCursorPosition != NULL)
                out()->SetCursorPosition(out(), (UINTN) (col - k), (UINTN) row);
            out()->OutputString(out(), line);
        }
        for (col = 0; col < cols; col++) {
            k = row * cols + col;
            prev_cell[k] = cell[k];
            prev_attr[k] = attr_cell[k];
        }
        dirty[row] = 0;
    }
    prev_valid = 1;
    if (out()->SetAttribute != NULL) out()->SetAttribute(out(), EFI_LIGHTGRAY);
    if (out()->SetCursorPosition != NULL)
        out()->SetCursorPosition(out(), (UINTN) cur_x, (UINTN) cur_y);
}

/* One key from the console, or -1 if none is waiting. */
static int read_key(void)
{
    EFI_INPUT_KEY k;

    if (in()->ReadKeyStroke(in(), &k) != EFI_SUCCESS) return -1;
    if (k.ScanCode != 0) {
        switch (k.ScanCode) {
        case 0x01: return KEY_UP;
        case 0x02: return KEY_DOWN;
        case 0x03: return KEY_RIGHT;
        case 0x04: return KEY_LEFT;
        case 0x05: return KEY_HOME;
        case 0x06: return KEY_END;
        case 0x08: return KEY_DC;
        case 0x09: return KEY_PPAGE;
        case 0x0a: return KEY_NPAGE;
        case 0x17: return 27;           /* Esc */
        default: break;                 /* fall through to the character */
        }
    }
    if (k.UnicodeChar == 0) return 0;   /* a key tui.c does not act on */
    if (k.UnicodeChar == 0x08) return 8;
    if (k.UnicodeChar == 0x0d || k.UnicodeChar == 0x0a) return '\n';
    if (k.UnicodeChar < 0x100) return (int) k.UnicodeChar;
    return '?';
}

int ef_getch(void)
{
    int c, waited = 0, limit;

    c = read_key();
    if (c >= 0) return c;
    if (nodelay_on) return ERR;
    limit = timeout_ms > 0 ? timeout_ms : -1;
    for (;;) {
        /* 5 ms steps: the tick timer runs at 10 ms, Stall is what the
           firmware gives for a short pause without an event. */
        efi_st->BootServices->Stall(5000);
        c = read_key();
        if (c >= 0) return c;
        if (limit >= 0) {
            waited += 5;
            if (waited >= limit) return ERR;
        }
    }
}

void ef_flushinp(void)
{
    int n;

    for (n = 0; n < 64; n++)
        if (read_key() < 0) break;
}

void ef_endwin(void)
{
    if (!inited) return;
    inited = 0;
    if (out()->SetAttribute != NULL) out()->SetAttribute(out(), EFI_LIGHTGRAY);
    if (out()->SetCursorPosition != NULL)
        out()->SetCursorPosition(out(), 0, 0);
}
