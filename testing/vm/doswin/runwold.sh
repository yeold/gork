#!/bin/sh
# runwold.sh NAME [qemu args]: the install VM for an old Windows.
cd /vm/wold/$1.vm && shift && rm -f /vm/mon.sock
exec qemu-system-i386 -M pc -cpu 486 -m 16 -vga std -display none \
    -rtc base=localtime -monitor unix:/vm/mon.sock,server,nowait -serial none \
    -drive file=boot.img,format=raw,if=floppy \
    -drive file=c.img,format=raw,if=ide,index=0 "$@"
