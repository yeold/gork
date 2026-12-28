#!/bin/sh
# Runs in the NeXTSTEP 3.3 guest as root, started from the data CD
# (/cd1) that provision.sh builds: builds mawk 1.3.3 (ncurses's scripts
# need a newer awk than the system's), ncurses 4.2 into /usr/local, the
# TERM=NeXT terminfo entry, then gork with nextstep.c and testing/fakeapi.c,
# runs testing/vmcheck.sh and reports the result on COM1 (/dev/ttya; 86Box
# writes it to $W/ser.out).
# Inputs on /cd1: GSRC.TAR, MAWK.TGZ, NC42.TGZ.
PATH=/usr/local/bin:/bin:/usr/bin:/usr/ucb:/usr/etc
export PATH
PAD=/usr/local/bin/awk
[ -x "$PAD" ] || PAD=awk
# Tell the host this run has started before the minutes of building: the
# host types the commands again when it does not see this marker (keys go
# missing while the kernel is still booting).  The padding makes the 4 KB
# stdio buffer of 86Box's File (COM) device flush.
echo "PROVISION-START" > /dev/ttya
"$PAD" 'BEGIN{for(i=0;i<5000;i++)printf "X"}' > /dev/ttya
[ -d /usr/w ] || mkdir /usr/w
cd /usr/w || exit 1

if [ ! -x /usr/local/bin/awk ]; then
    echo "== mawk 1.3.3"
    rm -rf mawk-1.3.3-20080909
    gunzip -c /cd1/mawk.tgz | tar xf - || exit 1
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
    gunzip -c /cd1/nc42.tgz | tar xf - || exit 1
    cd ncurses-4.2 || exit 1
    PATH=.:/usr/local/bin:$PATH
    export PATH
    ./configure --prefix=/usr/local --without-cxx --without-ada \
        > /usr/w/ncurses-conf.log 2>&1 || exit 1
    make > /usr/w/ncurses-build.log 2>&1 || exit 1
    make install > /usr/w/ncurses-install.log 2>&1 || exit 1
    cd /usr/w
fi

if [ ! -f /usr/local/lib/terminfo/N/NeXT ]; then
    echo "== terminfo NeXT"
    /usr/local/bin/awk 'BEGIN{p=0} /^NeXT\|/{p=1} p{print} p && !/\\$/{exit}' \
        /etc/termcap > /usr/w/nx.cap
    /usr/local/bin/tic /usr/w/nx.cap > /usr/w/tic.log 2>&1 || exit 1
fi

echo "== gork"
rm -rf /usr/w/gork
mkdir /usr/w/gork || exit 1
cd /usr/w/gork || exit 1
tar xf /cd1/gsrc.tar || exit 1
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

echo "== checks"
sh testing/vmcheck.sh ./gork ./fakeapi ./testing/mcp.sh > /usr/w/check.out 2>&1
rc=$?
cat /usr/w/check.out

# Report on COM1: 86Box's File (COM) device buffers in 4 KB blocks, so pad
# well past a block to make sure the block above reaches ser.out.
{
    echo "PROVISION-BEGIN"
    cat /usr/w/check.out
    echo "PROVISION-RC=$rc"
    echo "PROVISION-END"
} > /dev/ttya
PAD=/usr/local/bin/awk
[ -x "$PAD" ] || PAD=awk
"$PAD" 'BEGIN{for(i=0;i<5000;i++)printf "X"}' > /dev/ttya
exit $rc
