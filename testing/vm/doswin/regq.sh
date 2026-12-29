#!/bin/bash
# regq.sh [ZIP32 ZIP16]: a shorter round after a change to the DOS network
# code (default: the zips provision.sh or regall.sh left in /vm/out).
cd /vm/src
z32=${1:-$(ls /vm/out/gork-*-dos.zip | head -1)}
z16=${2:-$(ls /vm/out/gork-*-dos16.zip | head -1)}
D622=$(ls /vm/w31/d/*/Disk1.img | head -1); D401=/vm/wold/dos401-boot.img; D330=/vm/wold/dos330-boot.img
run() { echo "=== $1"; z=$2; shift 2; env "$@" timeout 2400 python3 testing/dostest.py "$z" 2>&1 | cut -c1-400 | tail -3; }
run "32-bit: FreeDOS with SPX" "$z32" GORK_VM=/vm/reg GORK_RELAY=/vm/relay/gork-relay
run "32-bit: MS-DOS 6.22" "$z32" GORK_VM=/vm/reg GORK_DOS_FLOPPY="$D622"
run "32-bit: Windows 3.1" "$z32" GORK_VM=/vm/reg GORK_DOS_FLOPPY="$D622" GORK_DOS_WINDOWS=/vm/w31/tree/WINDOWS
run "16-bit: MS-DOS 3.30" "$z16" GORK_VM=/vm/reg16 GORK_DOS_FLOPPY=$D330 GORK_DOS_SMALL_DISKS=1
run "16-bit: Windows 2.11/386" "$z16" GORK_VM=/vm/reg16 GORK_DOS_FLOPPY=$D401 GORK_DOS_SMALL_DISKS=1 GORK_DOS_WINDOWS=/vm/wold/w211-386.vm/tree/WINDOWS
echo ALL-DONE
