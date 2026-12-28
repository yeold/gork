#!/bin/bash
# reg.sh ZIP: every DOS configuration of dostest.py, one after the other
zip=$1; cd /vm/src; export GORK_VM=/vm/reg
D622=$(ls /vm/w31/d/*/Disk1.img | head -1); D401=/vm/wold/dos401-boot.img; D330=/vm/wold/dos330-boot.img
run() { echo "=== $1"; shift; env "$@" timeout 2400 python3 testing/dostest.py "$zip" 2>&1 | cut -c1-400 | tail -14; }
run "FreeDOS 1.3 with SPX through gork-relay" GORK_RELAY=/vm/relay/gork-relay
run "MS-DOS 6.22" GORK_DOS_FLOPPY="$D622"
run "MS-DOS 4.01" GORK_DOS_FLOPPY=$D401 GORK_DOS_SMALL_DISKS=1
run "MS-DOS 3.30" GORK_DOS_FLOPPY=$D330 GORK_DOS_SMALL_DISKS=1
run "Windows 3.1 on MS-DOS 6.22" GORK_DOS_FLOPPY="$D622" GORK_DOS_WINDOWS=/vm/w31/tree/WINDOWS
run "Windows 3.0 on MS-DOS 6.22" GORK_DOS_FLOPPY="$D622" GORK_DOS_WINDOWS=/vm/wold/w30.vm/tree/WINDOWS
run "Windows 2.11 on MS-DOS 4.01" GORK_DOS_FLOPPY=$D401 GORK_DOS_SMALL_DISKS=1 GORK_DOS_WINDOWS=/vm/wold/w211.vm/tree/WINDOWS
run "Windows 2.03 on MS-DOS 4.01" GORK_DOS_FLOPPY=$D401 GORK_DOS_SMALL_DISKS=1 GORK_DOS_WINDOWS=/vm/wold/w203.vm/tree/WINDOWS
run "Windows 1.04 on MS-DOS 3.30" GORK_DOS_FLOPPY=$D330 GORK_DOS_SMALL_DISKS=1 GORK_DOS_WINDOWS=/vm/wold/w104.vm/tree/WINDOWS
echo ALL-DONE
