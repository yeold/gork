#!/bin/sh
# run95.sh [qemu args]: the Windows 95 VM, as run.sh; an ISA NE2000 that
# Windows 95 drives without the PCI bus, at its defaults (0x200, IRQ 3).  -icount: at full
# speed Windows 95 dies with "While initializing device IOS: Windows
# protection error", its fault on CPUs faster than it expected; shift=3 is
# 125 million instructions a second.
cd /vm/95 && rm -f stop
while [ ! -e stop ]; do
    rm -f /vm/mon.sock
    qemu-system-i386 -M pc -cpu "${CPU:-pentium}" -m 64 -vga std -display none \
        -rtc base=localtime -monitor unix:/vm/mon.sock,server,nowait -serial none \
        -drive file=${FLOPPY:-boot.img},format=raw,if=floppy \
        -drive file=c.img,format=raw,if=ide,index=0 \
        -drive file=d.img,format=raw,if=ide,index=1 \
        -netdev user,id=n0 -device ne2k_isa,netdev=n0,iobase=0x200,irq=3 -no-reboot \
        ${ICOUNT:+-icount shift=$ICOUNT} "$@"
done
