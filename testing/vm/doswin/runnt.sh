#!/bin/sh
# runnt.sh [qemu args]: the Windows NT 4.0 VM, as run.sh.  A Pentium: NT 4
# as shipped does not start on a CPU that reports much more than that.  An
# ISA NE2000 at the driver's defaults: with QEMU's pcnet, NT 4's bundled AMD
# driver ends in "The network failed to start (0x42a)".
cd /vm/nt4 && rm -f stop
while [ ! -e stop ]; do
    rm -f /vm/mon.sock
    qemu-system-i386 -M pc -cpu "${CPU:-pentium}" -m 64 -vga cirrus -display none \
        -rtc base=localtime -monitor unix:/vm/mon.sock,server,nowait -serial none \
        -drive file=${FLOPPY:-boot.img},format=raw,if=floppy \
        -drive file=c.img,format=raw,if=ide,index=0 \
        -drive file=d.img,format=raw,if=ide,index=1 \
        -netdev user,id=n0 -device ne2k_isa,netdev=n0,iobase=0x300,irq=${NEIRQ:-3} -no-reboot \
        ${ICOUNT:+-icount shift=$ICOUNT} "$@"
done
