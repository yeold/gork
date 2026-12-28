#!/bin/sh
# Runs in the AIX PS/2 1.3 guest (worst case: MetaWare High C R2.2g), from
# the floppy the host put in drive A: builds gork with aixps2.c and
# testing/fakeapi.c (in the current directory: cc rejects -o with -c),
# runs testing/vmcheck.sh against the fake API over loopback, and writes
# the result back to the floppy (/dev/rfd0) as result.txt, which the host
# reads from vm/fd0.img.  The markers are spelled in two pieces so that
# the host's grep does not find them in this script's own text on the
# input floppy.
PATH=/bin:/usr/bin:/etc:/usr/sbin:/usr/ucb
export PATH
cd /u/w/gork || exit 1
rm -f *.o gork fakeapi build.log check.out result.txt
(
    echo "== gork"
    for f in main relay tui mcp aixps2 cJSON/cJSON; do
        cc -DGORK_TUI -DGORK_MCP -DGORK_NO_ACP -c $f.c || { echo "FAILED $f"; exit 1; }
    done
    cc -o gork main.o relay.o tui.o mcp.o aixps2.o cJSON.o -lcurses -lm || { echo "FAILED link"; exit 1; }
    cc -o fakeapi testing/fakeapi.c || { echo "FAILED fakeapi"; exit 1; }
    ls -l gork fakeapi
) > build.log 2>&1
cat build.log

if [ -x ./gork ] && [ -x ./fakeapi ]; then
    {
        echo "== checks"
        sh testing/vmcheck.sh ./gork ./fakeapi ./testing/mcp.sh
        echo "VMCHECK-RC=$?"
    } > check.out 2>&1
else
    {
        echo "build failed"
        echo "== build.log"
        cat build.log
    } > check.out
fi
cat check.out

B1='PROV''ISION-BEGIN'
B2='PROV''ISION-END'
{
    echo "$B1"
    cat check.out
    echo "$B2"
} > result.txt
tar cvf /dev/rfd0 result.txt
echo "RESULT-WRITTEN _"
exit 0
