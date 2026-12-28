#!/bin/bash
# regall.sh: build both DOS zips from /vm/srcf and run every configuration
cd /vm/srcf && rm -rf out
sh dosbuild.sh /vm/srcf/out /vm/djwork 2>&1 | grep -i "warning\|error"
sh dos16build.sh /vm/srcf/out /vm/work16 2>&1 | grep -i "warning\|error" | grep -v W1027
ls out
rm -rf /vm/src/testing && cp -r /vm/srcf/testing /vm/src/testing
bash /vm/reg.sh "$(ls /vm/srcf/out/*-dos.zip)" > /vm/reg.log 2>&1
bash /vm/reg16.sh "$(ls /vm/srcf/out/*-dos16.zip)" > /vm/reg16.log 2>&1
echo REGALL-DONE
