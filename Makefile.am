bin_PROGRAMS = gork
gork_SOURCES = main.c relay.c relay.h serline.c serline.h port.h \
                cJSON/cJSON.c cJSON/cJSON.h

if HAVE_TUI
gork_SOURCES += tui.c tui.h
endif

if HAVE_MCP
gork_SOURCES += mcp.c mcp.h
endif

if HAVE_ACP
gork_SOURCES += acp.c acp.h
endif

if HAVE_A2A
gork_SOURCES += a2a.c a2a.h
endif
EXTRA_DIST = README.md LICENSE CONTRIBUTING.md docs/BUILD.md docs/build/aix.md docs/build/beos.md docs/build/dos.md docs/build/hpux.md docs/build/minix.md docs/build/nextstep.md docs/build/os2.md docs/build/plan9.md docs/build/qnx.md docs/build/sunos4.md docs/build/svr4.md docs/build/uefi.md docs/build/windows.md docs/HACKING.md docs/MAINTAINING.md docs/SERIAL.md Makefile.dj dosbuild.sh dosspx.c win.c \
             dos16build.sh dos16/watcom.err dos16/syserr.c \
             Makefile.w32 winbuild.sh nt3crt.c aixps2.c minix2.c minix2.h nextstep.c sunos4.c beos.c svr40.c plan9.c p9curses.c p9curses.h eficurses.c eficurses.h notui.c cygpack.sh linuxbuild.sh bsdbuild.sh version.sh \
             kobuild.sh kos.c kosnet.h docs/build/kolibrios.md \
             nuggetbuild.sh docs/build/nugget.md \
             uefibuild.sh uefi/efi.h uefi/libc.c uefi/net.c uefi/card.c ip.c ip.h fwlibc.c fwlibc.h \
             bareboxbuild.sh barebox/bb.h barebox/glue.c barebox/libc.c barebox/gork.lds barebox/rename.py \
             docs/build/barebox.md fwinclude/limits.h \
             fwinclude/arpa/inet.h fwinclude/assert.h \
             fwinclude/ctype.h fwinclude/dirent.h \
             fwinclude/errno.h fwinclude/fcntl.h \
             fwinclude/locale.h fwinclude/math.h \
             fwinclude/netdb.h fwinclude/netinet/in.h \
             fwinclude/signal.h fwinclude/stdio.h \
             fwinclude/stdlib.h fwinclude/string.h \
             fwinclude/sys/select.h fwinclude/sys/socket.h \
             fwinclude/sys/stat.h fwinclude/sys/time.h \
             fwinclude/sys/types.h fwinclude/sys/wait.h \
             fwinclude/time.h fwinclude/unistd.h \
             gork.spec debian/changelog debian/control \
             debian/rules debian/copyright debian/source/format \
             a2a.c a2a.h

iconsdir = $(datadir)/icons/hicolor/256x256/apps
dist_icons_DATA = images/gork.png
