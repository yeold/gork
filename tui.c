/*
 * tui.c -- the interactive front end.
 *
 * While the TUI is up, fds 1 and 2 point at an unlinked temp file, so the
 * agent loop and relay keep using plain printf/fprintf, and tui_drain() moves
 * whatever they wrote into the chat pane.  A temp file rather than a pipe: a
 * pipe holds 4 KiB on Linux 2.2, and GORK_TRACE alone would fill it and
 * deadlock us against ourselves.  The terminal itself is reached through a
 * dup of the original stdout, handed to newterm().
 *
 * Screen layout:   row 0          status bar
 *                  1 .. LINES-3   chat
 *                  LINES-2        hint / approval prompt
 *                  LINES-1        input (more rows, upwards, when the
 *                                 input has several lines)
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <signal.h>
#include <unistd.h>
#include <fcntl.h>
/* port.h after the system headers: it uses size_t, and on Windows its
   mkdir() macro would break the declaration in <io.h>. */
#include "port.h"
#ifdef GORK_NO_TUI
#include "notui.c"
#else
#ifdef GORK_UNICODE
#include <locale.h>
#endif
#if !defined(_WIN32) && !defined(GORK_DOS16) && !defined(GORK_KOLIBRI) && \
    !defined(GORK_EFI) && !defined(GORK_MAC)
#include <termios.h>
#endif
#ifdef GORK_KOLIBRI
/* No curses: the subset tui.c calls, over console.obj (kosscreen.c). */
#include "koscurses.h"
#elif defined(GORK_EFI)
/* The firmware's simple text console, through the same subset. */
#include "eficurses.h"
#elif defined(GORK_PLAN9)
/* ANSI escapes on /dev/cons, through the same subset. */
#include "p9curses.h"
#elif defined(GORK_MAC)
/* Monaco 9 cells on QuickDraw, through the same subset. */
#include "maccurses.h"
#else
#include <curses.h>
#endif
#undef lines                    /* HP-UX: term.h macros */
#undef columns
#ifdef GORK_MINIX2
#include "minix2.h"
#endif

#include "relay.h"              /* struct buf */
#include "tui.h"
#ifdef GORK_KOLIBRI
#include "kosscreen.h"          /* kos_screen_end() in tui_end() */
#endif

#define HINT_IDLE  "Enter send | Up/Down history | PgUp/PgDn | /new /compact /effort /mcp /quit"
/* 75 characters: it fits an 80-column console (DOS, Windows 9x) whole,
   with the input line under it.  Panes narrower than that lose their
   leading items, not their commands -- see hint_fit() below. */
#define HINT_BUSY  "waiting for the model ... (Esc to abort)"
#define PREVIEW_LINES 20        /* approval detail shown before eliding */

enum { ST_USER, ST_TEXT, ST_TOOL, ST_NOTE, ST_DETAIL, NSTYLES };

struct line {
    int    style;
    char  *text;
    size_t len;
};

static int          active;
static int          cap_rfd = -1, saved_out = -1, saved_err = -1;
#if defined(GORK_NO_FORK) || defined(GORK_EMX)
static char         cap_name[TMPNAM_MAX];   /* DOS and OS/2 cannot unlink */
#endif                                      /* a file that is open */
#ifdef GORK_NO_FORK
static long         cap_off;                /* how far it has been read */
#endif
static struct buf   partial;            /* captured output not yet a line */
static int          open_line = -1;     /* index of the line that shows it */
static size_t       open_len;           /* and how long it was then */
static struct line *lines;
static size_t       nlines, cap_lines;
static int          scroll_rows;        /* rows scrolled up from the bottom */
#ifdef GORK_DOS16               /* attributes do not fit a 16-bit int */
static chtype       style_attr[NSTYLES], dim_attr;
#else
static int          style_attr[NSTYLES], dim_attr;
#endif
static const char  *status_text = "";
static const char  *hint_text = HINT_IDLE;
static char         input[4096];
static size_t       input_len;
static size_t       input_pos;          /* the cursor: a byte offset */
static int          pending_ch = -1;    /* peeked for, not yet handled */

/* Earlier lines, for the Up and Down keys. */
#ifdef GORK_DOS16
#define NHIST     8
#define MAX_LINES 256
#else
#define NHIST     32
#define MAX_LINES 4096
#endif
static char        *hist[NHIST];
static int          nhist;

static void add_line(int style, const char *text, size_t len)
{
    struct line *nl;
    char        *t;
    size_t       i;

    t = (char *) malloc(len + 1);
    if (t == NULL) return;
    if (nlines == MAX_LINES) {
        free(lines[0].text);
        memmove(lines, lines + 1, (MAX_LINES - 1) * sizeof *lines);
        nlines--;
        if (open_line >= 0) open_line--;
    } else if (nlines == cap_lines) {
        size_t ncap = cap_lines ? cap_lines * 2 : 256;
        nl = (struct line *) realloc(lines, ncap * sizeof *lines);
        if (nl == NULL) {
            free(t);
            return;
        }
        lines = nl;
        cap_lines = ncap;
    }
    /* Control bytes (tabs, ANSI colour from commands) would render as ^X
       and throw off the wrapping, so they become spaces. */
    for (i = 0; i < len; i++)
        t[i] = ((unsigned char) text[i] < 32) ? ' ' : text[i];
    t[len] = '\0';
#ifdef _WIN32
    len = win_utf8_to_console(t, len, 1);
    t[len] = '\0';
#endif

    lines[nlines].style = style;
    lines[nlines].text  = t;
    lines[nlines].len   = len;
    nlines++;
    scroll_rows = 0;            /* new output pulls the view to the bottom */
}

static void add_text(int style, const char *s)
{
    add_line(style, s, strlen(s));
}

/* The agent loop marks its diagnostics by prefix; style them to match. */
static int style_of(const char *s)
{
    if (strncmp(s, "[tool]", 6) == 0 || strncmp(s, "[run]", 5) == 0)
        return ST_TOOL;
    if (strncmp(s, "gork:", 6) == 0)
        return ST_NOTE;
    return ST_TEXT;
}

/* Text at a position, by move + waddnstr only.  Old ncurses lacks addnstr
   (1.8.5) and mvhline (1.9.4), and the mvaddnstr macro of the 1993 one
   does not parse. */
static void put(int y, int x, const char *s, int n)
{
    move(y, x);
    waddnstr(stdscr, (char *) s, n);
}

/* The hint is one row of "|"-separated items, and a row is clipped at its
   end when the pane is narrow: on an 80-column console "/quit" and the
   rest of the commands fell off HINT_IDLE, which is 82 characters before
   the status text in front of it is counted.  Drop whole items from the
   left instead, so the tail -- the commands to type, and their answers --
   is what stays.  A line with no "|" in it (an approval question) is
   returned whole and clipped as it always was: its answers are at the
   end, and cutting its head would leave a question with no keys. */
static const char *hint_fit(const char *s, int w)
{
    const char *p;

    if ((int) strlen(s) <= w) return s;
    for (p = s + 1; *p; p++)
        if (p[-1] == '|' && p[0] == ' ' && (int) strlen(p + 1) <= w)
            return p + 1;
    return s;
}

/* Is `c` a byte inside a UTF-8 character, not its first? */
static int is_cont(char c)
{
#ifndef GORK_UNICODE
    (void) c;
    return 0;
#else
    return ((unsigned char) c & 0xC0) == 0x80;
#endif
}

/* How many screen columns the `n` bytes at `s` take. */
static int columns(const char *s, size_t n)
{
    int    c = 0;
    size_t i;

    for (i = 0; i < n; i++)
        if (!is_cont(s[i])) c++;
    return c;
}

/* Byte offset in s[0..len) after at most `w` characters starting at `off`. */
static size_t next_row(const char *s, size_t len, size_t off, int w)
{
    int c = 0;

    while (off < len && c < w) {
        off++;
        while (off < len && is_cont(s[off])) off++;
        c++;
    }
    return off;
}

static int line_rows(size_t i, int w)
{
    int cols = columns(lines[i].text, lines[i].len);

    return cols == 0 ? 1 : (cols + w - 1) / w;
}

static size_t input_scroll(size_t a, size_t pos, int max_cols)
{
    size_t off = 0;
    int    cols = columns(input + a, pos - a);

    while (cols > max_cols && a + off < pos) {
        off++;
        while (a + off < pos && is_cont(input[a + off])) off++;
        cols--;
    }
    return off;
}

/* The line of the input that holds byte `pos`: where it starts and ends
   (at its newline or the end of the input).  Returns its number, from 0. */
static int input_line(size_t pos, size_t *start, size_t *end)
{
    int    n = 0;
    size_t i;

    *start = 0;
    for (i = 0; i < pos; i++)
        if (input[i] == '\n') {
            n++;
            *start = i + 1;
        }
    for (i = pos; i < input_len && input[i] != '\n'; i++)
        ;
    *end = i;
    return n;
}

#ifndef GORK_BARE               /* Enter always sends there: nothing asks */
/* Is a key already waiting to be read?  Nothing blocks: if bytes are on
   their way but have not all arrived, this says no and a hand-typed Enter
   still sends. */
static int input_pending(void)
{
    if (pending_ch >= 0) return 1;
    nodelay(stdscr, TRUE);
    pending_ch = getch();
    nodelay(stdscr, FALSE);
    return pending_ch != ERR;
}
#endif

/* The next key, of the ones already sitting in the input buffer: a paste
   comes as one block, so every key but its last is there when its newline
   is read.  Anywhere else getch() blocks, which is what the loop wants. */
static int next_ch(void)
{
    int ch;

    if (pending_ch < 0) return getch();
    ch = pending_ch;
    pending_ch = -1;
    return ch;
}

static void draw(void)
{
    /* Leave the rightmost column untouched: on the Minix 3.3.0 console it
       wraps at once while curses expects xenl, and the next linefeed
       scrolls the screen. */
    int    w = COLS - 1, avail, total = 0, first, g, k, rows;
    int    in_rows, in_all, cur, top, y;
    size_t i, a, b, off, end;

    /* The input takes a row for each of its lines, up to a third of the
       screen; with more, the rows around the cursor show. */
    cur = input_line(input_pos, &a, &b);
    in_all = input_line(input_len, &a, &b) + 1;
    in_rows = in_all;
    if (in_rows > LINES / 3) in_rows = LINES / 3;
    if (in_rows < 1) in_rows = 1;
    top = cur >= in_rows ? cur - in_rows + 1 : 0;
    avail = LINES - 2 - in_rows;

    if (avail < 1 || w < 4) return;     /* terminal too small to bother */
    erase();

    attrset(A_REVERSE);
    move(0, 0);
    hline(' ', w);
    put(0, 0, status_text,
        (int) next_row(status_text, strlen(status_text), 0, w));

    if (scroll_rows < 0) scroll_rows = 0;
    for (i = nlines; i > 0 && total < scroll_rows + avail; ) {
        i--;
        total += line_rows(i, w);
    }
    if (scroll_rows > total - avail) scroll_rows = total - avail;
    if (scroll_rows < 0) scroll_rows = 0;
    first = total > avail ? total - avail - scroll_rows : 0;

    for (g = 0; i < nlines && g < first + avail; i++) {
        size_t pos = 0;

        rows = line_rows(i, w);
        attrset(style_attr[lines[i].style]);
        for (k = 0; k < rows; k++, g++) {
            end = next_row(lines[i].text, lines[i].len, pos, w);
            if (g >= first && g < first + avail)
                put(1 + g - first, 0, lines[i].text + pos, (int) (end - pos));
            pos = end;
        }
    }

    attrset(dim_attr);
    {
        /* the "[scrolled]" marker sits in the last ten columns */
        int            hw = w - (scroll_rows > 0 ? 10 : 0);
        const char    *hint = hint_fit(hint_text, hw);

        put(LINES - 1 - in_rows, 0, hint, (int) next_row(hint, strlen(hint), 0, hw));
        if (scroll_rows > 0)
            mvaddstr(LINES - 1 - in_rows, w - 10, "[scrolled]");
    }

    /* Input: of a line wider than the screen, the part with the cursor
       (or its start, in the lines the cursor is not in).  One column is
       kept free so the cursor never sits in the bottom-right corner. */
    a = 0;
    for (k = 0; k < top + in_rows && k < in_all; k++) {
        for (b = a; b < input_len && input[b] != '\n'; b++)
            ;
        if (k >= top) {
            y = LINES - in_rows + (k - top);
            attrset(A_BOLD);
            mvaddstr(y, 0, k == 0 ? "> " : "  ");
            attrset(A_NORMAL);
            off = k == cur ? input_scroll(a, input_pos, w - 3) : 0;
            end = next_row(input, b, a + off, w - 3);
            put(y, 2, input + a + off, (int) (end - (a + off)));
        }
        a = b + 1;
    }
    input_line(input_pos, &a, &b);
    off = input_scroll(a, input_pos, w - 3);
    move(LINES - in_rows + (cur - top),
         2 + columns(input + a + off, input_pos - a - off));
    refresh();
}

static void scroll_key(int ch)
{
    if (ch == KEY_PPAGE) scroll_rows += LINES / 2;
    if (ch == KEY_NPAGE) scroll_rows -= LINES / 2;
}

/* Esc aborts, but it also begins every other sequence: a scroll key, an
   arrow (which is what a mouse wheel sends), a mouse report.  curses hands
   over a bare 27 when it does not know the sequence, or when its bytes
   arrive apart (over ssh, in tmux), and that used to abort a reply or
   decline an approval when all the user did was scroll.  So after a 27,
   read on for the rest of a sequence: what comes back is the key, with a
   lone Esc (nothing following) as 27.
   The wait only costs anything when a 27 arrives, and then only when it was
   a real Esc: a key sequence that follows comes at once.
   A sequence curses does not decode -- a wheel notch in a terminal whose
   terminfo has the application-mode arrows, a mouse report -- comes back
   as 27 and its bytes as separate keys.  Reading only one of them left the
   rest to be typed into the input line as text ("[A" after scrolling).
   So read the whole sequence, to its final byte, and report 0 for one gork
   does not act on: no caller treats 0 as a key or as an abort.
   The caller's loop goes on reading keys as `then` says: -1 blocking, 0 not. */

/* How long to wait for the rest of a sequence, and between its bytes.
   A terminal in a browser (Proxmox's console, noVNC) or one over ssh or in
   tmux can put a gap of hundreds of ms between any two bytes of a key, and
   this used to be 500 ms: a PgUp whose 27 arrived 600 ms before its '[' was
   taken as a lone Esc, so the pane did not scroll and "[5~" was typed into
   the input line instead.  curses' own ESCDELAY (50 ms here) covers only
   the 27, so the whole sequence needs this one.
   shortcut: a gap over a second is a stalled link, not a key; a longer
   wait would cost that much on every real Esc. */
#define ESC_SEQ_MS 1000

static int esc_alone(int ch, int then)
{
    int last, i, n;                 /* C89: no declarations after statements */

    if (ch != 27) return ch;
    timeout(ESC_SEQ_MS);
    ch = next_ch();
    if (ch == ERR) {                /* nothing followed: a real Esc */
        timeout(then);
        return 27;
    }
    if (ch == '[' || ch == 'O') {
        /* a sequence: read on to its final byte 0x40..0x7e.  curses decoded
           none of it, so the keys gork acts on have to be recognised here:
           that is the whole point of this, since a slow terminal splits them
           and they arrive this way instead of as KEY_PPAGE, KEY_HOME or
           KEY_END. */
        i = n = 0;
        last = -1;

        for (;;) {
            ch = next_ch();
            if (ch == ERR) break;
            i++;
            last = ch;
            if (ch >= '0' && ch <= '9') n = n * 10 + (ch - '0');
            if (ch >= 0x40 && ch <= 0x7e) break;
        }
        timeout(then);
        /* PgUp and PgDn are 5~ and 6~ in every terminfo that has them; Home
           and End are H and F (vt100, ansi) or 1~ and 4~ (the Linux console,
           screen), while xterm names OH and OF, which curses does decode, and
           7~ and 8~ are rxvt's.  So the forms recognised here are the ones a
           terminal still sends when the terminfo curses read is not the one
           it is in -- a split by a browser console, an ssh or a tmux -- and
           are handed on as the KEY_ the decoded form would have given.
           Up and Down are not among them: ESC[A and ESC[B arriving like this
           are a mouse wheel more often than an arrow, and the wheel scrolls. */
        if (last == '~' && (n == 5 || n == 6)) {
            scroll_key(n == 5 ? KEY_PPAGE : KEY_NPAGE);
            return 0;
        }
        if (i == 1 && last == 'A') return 0;            /* the wheel */
        if (i == 1 && last == 'B') return 0;
        if (i == 1 && last == 'C') return KEY_RIGHT;
        if (i == 1 && last == 'D') return KEY_LEFT;
        if (i == 1 && last == 'H') return KEY_HOME;
        if (i == 1 && last == 'F') return KEY_END;
        if (last == '~' && (n == 1 || n == 7)) return KEY_HOME;
        if (last == '~' && (n == 4 || n == 8)) return KEY_END;
        if (last == '~' && n == 3) return KEY_DC;
        return 0;                   /* anything else: ignored */
    }
    timeout(then);
    scroll_key(ch);                 /* a key curses did decode */
    return ch;
}

#ifndef GORK_CURSES_SHIM
/* Default SIGINT would leave the terminal in cbreak/noecho. */
static void on_signal(int sig)
{
    endwin();
    signal(sig, SIG_DFL);
    raise(sig);
}

/* The window title.  PDCurses knows how on DOS and Windows.  Elsewhere it
   is the xterm sequence, sent only to the terminals known to take it: a
   console or a real VT100 would print it.  xterm's title stack (22 and 23)
   puts the old title back in tui_end(). */
static FILE *term;
static int   titled;

static void set_title(const char *title)
{
#ifdef PDCURSES
    PDC_set_title(title);
#else
    static const char *const takes[] = { "xterm", "rxvt", "screen", "tmux",
                                         "alacritty", "foot", "konsole",
                                         "putty" };
    const char *t = getenv("TERM");
    size_t      i;

    for (i = 0; t != NULL && i < sizeof takes / sizeof *takes; i++)
        if (strncmp(t, takes[i], strlen(takes[i])) == 0) {
            fprintf(term, "\033[22;0t\033]0;%s\007", title);
            fflush(term);
            titled = 1;
            return;
        }
#endif
}
#endif /* !GORK_CURSES_SHIM */

int tui_init(const char *status, const char *title)
{
#ifdef GORK_KOLIBRI
    /* console.obj gives the window, and printf still goes to the console
       behind it: 1 and 2 are pointed at a capture file in $HOME and
       tui_drain() moves what lands there into the pane, as the DOS build
       does.  There is no /tmp on this system -- tmpnam() names a file
       there and open() then fails -- so the name is built from HOME. */
    char *name = cap_name;
#else
#ifdef GORK_NO_FORK
    char *name = cap_name;
#elif defined(GORK_EMX)
    char *name = cap_name, *dir = getenv("TMP");
#else
    char  name[512];
    const char *dir = getenv("TMPDIR");     /* Termux has no /tmp */
#endif
#endif
    int   fd;
#ifdef GORK_CURSES_SHIM
    (void) title;
#else
    FILE *tty;
    const char *t;
#endif

    status_text = status;
#ifndef GORK_CURSES_SHIM
    /* Esc is a key here, not just a prefix: don't wait a second for the
       rest of an escape sequence.  ncurses reads this at init. */
    if (getenv("ESCDELAY") == NULL) putenv("ESCDELAY=50");
#endif
    setvbuf(stdout, NULL, _IOLBF, 0);   /* before anything is printed */

    if (buf_init(&partial) != 0) return -1;
#ifdef GORK_KOLIBRI
    {
        char *home = getenv("HOME");

        if (home == NULL || strlen(home) + 16 > sizeof cap_name) return -1;
        sprintf(name, "%s/gorkcap.tmp", home);
    }
    fd = open(name, O_WRONLY | O_CREAT | O_TRUNC, 0600);
#elif defined(GORK_NO_FORK)
    fd = tmpnam(name) != NULL ? open(name, O_WRONLY | O_CREAT | O_EXCL, 0600)
                              : -1;
#else
#ifdef GORK_EMX                         /* no /tmp: %TMP%, or here */
    if (dir == NULL) dir = getenv("TEMP");
    if (dir == NULL || strlen(dir) + 16 > sizeof cap_name) dir = ".";
    sprintf(name, "%s/gorkXXXXXX", dir);
#else
    if (dir == NULL || *dir == '\0' || strlen(dir) + 16 > sizeof name)
        dir = "/tmp";
    sprintf(name, "%s/gorkXXXXXX", dir);
#endif
    fd = mkstemp(name);
#endif
    if (fd < 0) return -1;
    cap_rfd = open(name, O_RDONLY);     /* own offset, independent of writers */
#if !defined(GORK_NO_FORK) && !defined(GORK_EMX)
    unlink(name);
#endif

    saved_out = dup(1);
    saved_err = dup(2);
#ifndef GORK_CURSES_SHIM
    tty = fdopen(dup(1), "w");
#ifdef _WIN32
    /* PDCurses would draw in a second screen buffer, which Windows 9x
       never shows: have it use the console's own. */
    if (getenv("PDC_RESTORE_SCREEN") == NULL) putenv("PDC_RESTORE_SCREEN=0");
    win_own_console();
#endif
#ifdef GORK_UNICODE
    /* LC_CTYPE only: curses needs it for UTF-8, while LC_NUMERIC would make
       cJSON print 1,5 for 1.5 (it is built without ENABLE_LOCALES). */
    setlocale(LC_CTYPE, "");
#endif
    /* $TERM spelled out: AIX PS/2's curses fails on NULL, which elsewhere
       means the same thing. */
    if (cap_rfd < 0 || saved_out < 0 || saved_err < 0 || tty == NULL ||
        newterm(getenv("TERM"), tty, stdin) == NULL) {
        close(fd);
        return -1;
    }
#else
    /* No curses library: the shim's screen is the system's console, so
       there is no terminal type to set up. */
    if (cap_rfd < 0 || saved_out < 0 || saved_err < 0 ||
        initscr() == ERR) {
        close(fd);
        return -1;
    }
#endif

    fflush(stdout);
    fflush(stderr);
    dup2(fd, 1);
    dup2(fd, 2);
    close(fd);

#ifndef GORK_CURSES_SHIM
    cbreak();
    noecho();
    keypad(stdscr, TRUE);

    /* QNX's terminal type (qansi, as in Photon's pterm) draws dim text in
       black. */
    t = getenv("TERM");
    dim_attr = t != NULL && strncmp(t, "qansi", 5) == 0 ? A_NORMAL : A_DIM;
#else
    dim_attr = A_DIM;
#endif
    style_attr[ST_USER]   = A_BOLD;
    style_attr[ST_TEXT]   = A_NORMAL;
    style_attr[ST_TOOL]   = dim_attr;
    style_attr[ST_NOTE]   = A_BOLD;
    style_attr[ST_DETAIL] = dim_attr;
#ifdef COLOR_BLACK                      /* AIX PS/2's curses has no colour */
    if (has_colors()) {
        start_color();
        init_pair(1, COLOR_CYAN, COLOR_BLACK);
        init_pair(2, COLOR_YELLOW, COLOR_BLACK);
        style_attr[ST_TOOL] = COLOR_PAIR(1);
        style_attr[ST_NOTE] = COLOR_PAIR(2);
    }
#endif

#if !defined(GORK_CURSES_SHIM)
    /* Signal handlers and a title escape sequence are for terminals. */
    signal(SIGINT, on_signal);
    signal(SIGTERM, on_signal);

    term = tty;
    set_title(title);
#endif
    active = 1;
    draw();
    return 0;
}

void tui_end(void)
{
    if (!active) return;
    active = 0;
#ifdef GORK_KOLIBRI
    /* the window stays, marked [Finished]: the answer is still there */
    kos_screen_end();
#else
#if (defined(GORK_NO_FORK) || defined(GORK_EMX)) && !defined(GORK_MAC)
    clear();
    refresh();
#endif
#ifndef GORK_CURSES_SHIM
    if (titled) {
        fputs("\033[23;0t", term);
        fflush(term);
    }
#endif
    endwin();
#endif /* !GORK_KOLIBRI */
    fflush(stdout);
    fflush(stderr);
    dup2(saved_out, 1);
    dup2(saved_err, 2);
#if defined(GORK_NO_FORK) || defined(GORK_EMX)
    close(cap_rfd);
    remove(cap_name);
#endif
}

void tui_drain(void)
{
    char   chunk[4096];
    char  *start, *nl;
    int    n, was = scroll_rows;
    size_t rest;

    if (!active) return;
    fflush(stdout);
    fflush(stderr);             /* msvcrt buffers it when it is a file */

#ifdef GORK_NO_FORK
    /* A second handle does not see what the first appends until the file
       is committed and opened again. */
    fsync(1);
#ifdef __MSDOS__
    {                           /* MS-DOS 2 has no commit: closing a */
        int d = dup(1);         /* duplicate does the same */

        if (d >= 0) close(d);
    }
#endif
    close(cap_rfd);
    cap_rfd = open(cap_name, O_RDONLY);
    lseek(cap_rfd, cap_off, SEEK_SET);
#endif
    while ((n = read(cap_rfd, chunk, sizeof chunk)) > 0)
        if (buf_add(&partial, chunk, (size_t) n) != 0) break;
#ifdef GORK_NO_FORK
    cap_off = lseek(cap_rfd, 0L, SEEK_CUR);
#endif

    /* The unfinished line was shown as it stood (a streamed reply grows
       word by word): take that out again, it is about to be redone. */
    {
        int prev_open = open_line;

        if (open_line >= 0 && (size_t) open_line < nlines) {
            free(lines[open_line].text);
            memmove(lines + open_line, lines + open_line + 1,
                    (nlines - (size_t) open_line - 1) * sizeof *lines);
            nlines--;
        }
        open_line = -1;

        start = partial.p;
        while ((nl = (char *) memchr(start, '\n',
                                     partial.len - (start - partial.p))) != NULL) {
            *nl = '\0';
            add_line(style_of(start), start, (size_t) (nl - start));
            start = nl + 1;
        }
        rest = partial.len - (start - partial.p);   /* unfinished line: keep */
        memmove(partial.p, start, rest);
        partial.len = rest;
        partial.p[rest] = '\0';
        if (rest > 0) {
            size_t want = nlines < MAX_LINES ? nlines : MAX_LINES - 1;

            add_line(style_of(partial.p), partial.p, rest);
            if (nlines > want) {
                /* nothing new: leave the view where the user scrolled it */
                if (prev_open >= 0 && (size_t) prev_open == want &&
                    rest == open_len)
                    scroll_rows = was;
                open_line = (int) want;
                open_len = rest;
            }
        }
    }

    draw();
}

static void set_input(const char *text)
{
    input_len = strlen(text);
    if (input_len > sizeof input - 1) input_len = sizeof input - 1;
    memcpy(input, text, input_len);
    input[input_len] = '\0';
    input_pos = input_len;
}

/* Remember a line that was sent; the oldest goes when the list is full. */
static void remember(const char *text)
{
    char *copy;

    if (nhist > 0 && strcmp(hist[nhist - 1], text) == 0) return;
    copy = (char *) malloc(strlen(text) + 1);
    if (copy == NULL) return;
    strcpy(copy, text);
    if (nhist == NHIST) {
        free(hist[0]);
        memmove(hist, hist + 1, (NHIST - 1) * sizeof *hist);
        nhist--;
    }
    hist[nhist++] = copy;
}

char *tui_read_line(void)
{
    static char echo[sizeof input + 2];
    static char draft[sizeof input];    /* what was typed before Up */
    static char row[sizeof input + 2];
    int         ch, at = nhist;         /* at: the history line shown */
    size_t      n, e, a, b;

    if (!active) return NULL;
    tui_drain();
    hint_text = HINT_IDLE;
    set_input("");

    for (;;) {
        draw();
        /* A sequence curses does not decode comes back as 27 and its bytes
           as separate keys: read the whole of it here too, so its tail is
           not typed into the line.  An arrow or a wheel notch scrolls the
           pane, not the history, so 0 is dropped. */
        ch = esc_alone(next_ch(), -1);
        switch (ch) {
        case '\n': case '\r': case KEY_ENTER:
            if (input_len == 0) break;
#ifndef GORK_BARE
            /* A pasted block arrives as its lines with their newlines, and
               sending each one would send the block as separate messages
               (a command, then its output, then the question).  Keys still
               waiting to be read mean the rest of a paste, so a newline
               with any is a line break; typed by hand, Enter has nothing
               after it and sends. */
            if (input_pending()) {
                if (input_len < sizeof input - 1) {
                    memmove(input + input_pos + 1, input + input_pos,
                            input_len - input_pos + 1);
                    input[input_pos++] = '\n';
                    input_len++;
                }
                break;
            }
            /* a backslash before the cursor: not sent, a new line */
            if (input_pos > 0 && input[input_pos - 1] == '\\') {
                input[input_pos - 1] = '\n';
                break;
            }
#endif
            if (strcmp(input, "/quit") == 0) return NULL;
            remember(input);
            sprintf(echo, "> %s", input);
            for (n = 0; ; n = e + 1) {          /* a line of chat for each */
                for (e = n; echo[e] != '\0' && echo[e] != '\n'; e++)
                    ;
                if (n == 0) {
                    add_line(ST_USER, echo, e);
                } else {                        /* under the first: indented */
                    sprintf(row, "  %.*s", (int) (e - n), echo + n);
                    add_line(ST_USER, row, e - n + 2);
                }
                if (echo[e] == '\0') break;
            }
            set_input("");
            hint_text = HINT_BUSY;
            draw();
#ifdef _WIN32
            {   /* typed in the console's code page; the API wants UTF-8 */
                static char utf8[3 * sizeof input];
                char       *u = win_input_to_utf8(echo + 2, 1);

                if (u != NULL && strlen(u) < sizeof utf8) {
                    strcpy(utf8, u);
                    free(u);
                    return utf8;
                }
                free(u);
            }
#endif
            return echo + 2;
        case KEY_BACKSPACE: case 127: case 8:
            /* drop a whole UTF-8 sequence, not half of one */
            n = input_pos;
            while (n > 0 && is_cont(input[n - 1])) n--;
            if (n > 0) n--;
            memmove(input + n, input + input_pos, input_len - input_pos + 1);
            input_len -= input_pos - n;
            input_pos = n;
            break;
        case KEY_DC:
            n = input_pos;
            if (n < input_len) n++;
            while (n < input_len && is_cont(input[n])) n++;
            memmove(input + input_pos, input + n, input_len - n + 1);
            input_len -= n - input_pos;
            break;
        case KEY_LEFT:
            if (input_pos > 0) input_pos--;
            while (input_pos > 0 && is_cont(input[input_pos])) input_pos--;
            break;
        case KEY_RIGHT:
            if (input_pos < input_len) input_pos++;
            while (input_pos < input_len && is_cont(input[input_pos]))
                input_pos++;
            break;
        case KEY_HOME: case 1:          /* ^A */
            input_line(input_pos, &a, &b);
            input_pos = a;
            break;
        case KEY_END: case 5:           /* ^E */
            input_line(input_pos, &a, &b);
            input_pos = b;
            break;
        case KEY_UP:
            /* within an input of several lines: to the line above */
            if (input_line(input_pos, &a, &b) > 0) {
                n = input_pos - a;
                input_line(a - 1, &a, &b);
                input_pos = a + n < b ? a + n : b;
                while (input_pos > a && is_cont(input[input_pos])) input_pos--;
                break;
            }
            if (at == 0) break;
            if (at == nhist) strcpy(draft, input);
            set_input(hist[--at]);
            break;
        case KEY_DOWN:
            input_line(input_pos, &a, &b);
            if (b < input_len) {                /* to the line below */
                n = input_pos - a;
                input_line(b + 1, &a, &b);
                input_pos = a + n < b ? a + n : b;
                while (input_pos > a && is_cont(input[input_pos])) input_pos--;
                break;
            }
            if (at == nhist) break;
            at++;
            set_input(at == nhist ? draft : hist[at]);
            break;
        case 21:                        /* ^U */
            set_input("");
            break;
        case 4:                         /* ^D on an empty line quits */
            if (input_len == 0) return NULL;
            break;
        case KEY_PPAGE: case KEY_NPAGE:
            scroll_key(ch);
            break;
        default:                        /* KEY_RESIZE lands here: redraw */
            if (ch >= 32 && ch < 256 && ch != 127 &&
                input_len < sizeof input - 1) {
                memmove(input + input_pos + 1, input + input_pos,
                        input_len - input_pos + 1);
                input[input_pos++] = (char) ch;
                input_len++;
            }
        }
    }
}

int tui_confirm(const char *title, const char *detail)
{
    char        hint[256];
    const char *p, *nl;
    int         ch, shown = 0, more = 0;

    if (!active) return 'n';
    tui_drain();                /* the model's text first, then the ask */

    for (p = detail; *p; p = nl + 1) {
        nl = strchr(p, '\n');
        if (shown < PREVIEW_LINES) {
            add_line(ST_DETAIL, p, nl ? (size_t) (nl - p) : strlen(p));
            shown++;
        } else {
            more++;
        }
        if (nl == NULL) break;
    }
    if (more > 0) {
        sprintf(hint, "  ... %d more lines", more);
        add_text(ST_DETAIL, hint);
    }

    sprintf(hint, "Allow %.100s?   y = yes   n = no   a = always this session",
            title);
    hint_text = hint;
    for (;;) {
        draw();
        ch = esc_alone(next_ch(), -1);
        if (ch == 'y' || ch == 'Y' || ch == 'a' || ch == 'A' ||
            ch == 'n' || ch == 'N' || ch == 27)
            break;
        scroll_key(ch);
    }
    ch = (ch == 'y' || ch == 'Y') ? 'y' : (ch == 'a' || ch == 'A') ? 'a'
       : ch == 27 ? 27 : 'n';
    add_text(ST_NOTE, ch == 'y' || ch == 'a' ? "  approved"
                    : ch == 27 ? "  declined, aborting" : "  declined");
    hint_text = HINT_BUSY;
    draw();
    return ch;
}

/* Hand the terminal back in shell modes (canonical, echo, CR -> NL) so a
   command that prompts on /dev/tty -- ssh, ftp, sudo -- can read a line.
   Esc becomes the interrupt key, so the terminal itself sends SIGINT to the
   command and gork never reads keys a prompt is waiting for.  The TUI stays
   on screen; tui_resume() repaints over whatever was typed and restores the
   modes, the interrupt key included.
   ponytail: arrow keys start with Esc too, so they interrupt here; a key
   reader that tells them apart would have to steal the prompts' input. */
void tui_suspend(void)
{
#ifdef GORK_KOLIBRI
    /* no shell and no commands (GORK_NO_RUN), so nothing to hand over */
    return;
#else
#if !defined(_WIN32) && !defined(GORK_DOS16) && !defined(GORK_EMX) && \
    !defined(GORK_EFI) && !defined(GORK_MAC)
    struct termios t;
#endif

    if (!active) return;
#ifdef __MSDOS__
    hint_text = "running command ... (DOS cannot interrupt it)";
#elif defined(_WIN32) || defined(GORK_EMX) || defined(GORK_MINIX2) || \
      defined(GORK_NEXT) || defined(GORK_BEOS) || defined(GORK_EFI)
    hint_text = "running command ... (it cannot be interrupted)";
#else
    hint_text = "running command ... (answer any prompt it shows; Esc aborts)";
#endif
    draw();
    reset_shell_mode();
    /* Not on OS/2: termios on the console makes emx.dll read the keyboard
       itself, and it goes on taking every other key from PDCurses.  Not on
       Minix 2: without job control the interrupt would reach gork.  Not on
       OPENSTEP: no tcsetattr, and its curses would keep Esc as the
       interrupt key afterwards.  Not on BeOS: its Terminal has no job
       control either. */
#if !defined(_WIN32) && !defined(GORK_DOS16) && !defined(GORK_EMX) && \
    !defined(GORK_MINIX2) && !defined(GORK_NEXT) && !defined(GORK_BEOS) && \
    !defined(GORK_EFI) && !defined(GORK_MAC)
    if (tcgetattr(0, &t) == 0) {
        t.c_cc[VINTR] = 27;
        tcsetattr(0, TCSANOW, &t);
    }
#endif
#endif /* !GORK_KOLIBRI */
}

void tui_resume(void)
{
    if (!active) return;
#ifndef GORK_KOLIBRI
    reset_prog_mode();
#endif
    /* A wheel notch while a command had the terminal left the tail of its
       escape sequence in the input queue: its Esc went to the command as the
       interrupt key.  Dropped here, or it is typed into the next line. */
    flushinp();
    hint_text = HINT_BUSY;
    clearok(curscr, TRUE);
    draw();
}

int tui_poll_abort(void)
{
    int ch, esc = 0;

    if (!active) return 0;
    tui_drain();
    nodelay(stdscr, TRUE);
    while ((ch = next_ch()) != ERR) {
        if (esc_alone(ch, 0) == 27) {
            /* Stop here and empty the queue: 64-bit Solaris curses leaves
               a -1 in it after a lone Esc and crashes on the next read. */
            esc = 1;
            flushinp();
            break;
        }
        /* the rest of what was typed while waiting is dropped, as before */
    }
    nodelay(stdscr, FALSE);
    if (esc) {
        add_text(ST_NOTE, "  aborting ...");
        draw();
    }
    return esc;
}
#endif /* !GORK_NO_TUI */
