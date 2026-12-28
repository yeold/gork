#!/bin/sh
# runw31.sh [qemu args]: the DOS and Windows 3.x VM in /vm/w31.
cd /vm/w31 && rm -f /vm/mon.sock
exec qemu-system-i386 -M pc -cpu 486 -m 16 -vga std -display none \
    -rtc base=localtime -monitor unix:/vm/mon.sock,server,nowait -serial none \
    -drive file=${FLOPPY:-boot.img},format=raw,if=floppy \
    -drive file=c.img,format=raw,if=ide,index=0 \
    -netdev user,id=n0 -device ne2k_isa,netdev=n0,iobase=0x300,irq=5 "$@"
