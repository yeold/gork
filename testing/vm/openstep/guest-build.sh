#!/bin/sh
# Runs in the OPENSTEP guest as root (uploaded and started over telnet by
# provision.sh).  Builds mawk 1.3.3 (ncurses's scripts need a newer awk
# than the system's), ncurses 4.2 into /usr/local, the TERM=NeXT terminfo
# entry, then gork with nextstep.c and testing/fakeapi.c.
# Inputs, in /usr/w: mawk-1.3.3-20080909.tgz, ncurses-4.2.tar.gz, gsrc.tgz.
PATH=/usr/local/bin:/bin:/usr/bin:/usr/ucb:/usr/etc
export PATH
cd /usr/w || exit 1

if [ ! -x /usr/local/bin/mawk ]; then
    echo "== mawk 1.3.3"
    rm -rf mawk-1.3.3-20080909
    gunzip -c mawk-1.3.3-20080909.tgz | tar xf - || exit 1
    cd mawk-1.3.3-20080909 || exit 1
    chmod +x configure 2>/dev/null
    ./configure --prefix=/usr/local > /usr/w/mawk-conf.log 2>&1 || exit 1
    make > /usr/w/mawk-build.log 2>&1 || exit 1
    make install > /usr/w/mawk-install.log 2>&1 || exit 1
    ln -s mawk /usr/local/bin/awk 2>/dev/null
    cd /usr/w
fi

if [ ! -f /usr/local/lib/libncurses.a ]; then
    echo "== ncurses 4.2"
    rm -rf ncurses-4.2
    gunzip -c ncurses-4.2.tar.gz | tar xf - || exit 1
    cd ncurses-4.2 || exit 1
    PATH=.:/usr/local/bin:$PATH
    export PATH
    ./configure --prefix=/usr/local --without-cxx --without-ada \
        > /usr/w/ncurses-conf.log 2>&1 || exit 1
    make > /usr/w/ncurses-build.log 2>&1 || exit 1
    make install > /usr/w/ncurses-install.log 2>&1 || exit 1
    cd /usr/w
fi

if [ ! -f /usr/local/share/terminfo/N/NeXT ]; then
    echo "== terminfo NeXT"
    sed -n 8,10p /etc/termcap > /usr/w/nx.cap
    /usr/local/bin/tic /usr/w/nx.cap > /usr/w/tic.log 2>&1 || exit 1
fi

echo "== gork"
rm -rf gork
mkdir gork || exit 1
cd gork || exit 1
gunzip -c ../gsrc.tgz | tar xf - || exit 1
for f in main relay tui mcp nextstep cJSON/cJSON; do
    cc -posix -O -DGORK_TUI -DGORK_MCP -DGORK_NO_ACP -I/usr/local/include -c $f.c \
        > /usr/w/gork-build.log 2>&1 || {
        echo "FAILED $f"; tail -20 /usr/w/gork-build.log; exit 1; }
done
cc -posix -o gork main.o relay.o tui.o mcp.o nextstep.o cJSON.o \
    -L/usr/local/lib -lncurses -lm >> /usr/w/gork-build.log 2>&1 || {
    echo "FAILED link"; tail -20 /usr/w/gork-build.log; exit 1; }
cc -posix -O -o fakeapi testing/fakeapi.c >> /usr/w/gork-build.log 2>&1 || {
    echo "FAILED fakeapi"; tail -20 /usr/w/gork-build.log; exit 1; }
ls -l gork fakeapi
echo "build complete"
