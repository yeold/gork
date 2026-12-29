#!/bin/bash
# regall.sh: build both DOS zips from the tree at /vm/src and run every
# DOS configuration (reg.sh for the 32-bit zip, reg16.sh for the 16-bit
# one); the logs land in /vm/reg.log and /vm/reg16.log.
rm -rf /tmp/gork /vm/out
cp -a /vm/src /tmp/gork
rm -rf /tmp/gork/.git
cd /tmp/gork
sh dosbuild.sh /vm/out /vm/djwork 2>&1 | grep -i "warning\|error" || true
sh dos16build.sh /vm/out /vm/work16 2>&1 | grep -i "warning\|error" | grep -v W1027 || true
ls /vm/out
here=$(cd "$(dirname "$0")" && pwd)
cd /vm/src
bash "$here/reg.sh" "$(ls /vm/out/gork-*-dos.zip | head -1)" > /vm/reg.log 2>&1
bash "$here/reg16.sh" "$(ls /vm/out/gork-*-dos16.zip | head -1)" > /vm/reg16.log 2>&1
echo REGALL-DONE
