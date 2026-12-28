#!/bin/sh
# run9x.sh DIR [qemu args]: a Windows 9x VM in /vm/DIR, as run.sh.
d=$1; shift
cd /vm/$d && rm -f stop
while [ ! -e stop ]; do
    rm -f /vm/mon.sock
    qemu-system-i386 -M pc -cpu "${CPU:-pentium2}" -m ${MEM:-128} -vga ${VGA:-cirrus} -display none \
        -rtc base=localtime -monitor unix:/vm/mon.sock,server,nowait -serial none \
        -drive file=${FLOPPY:-boot.img},format=raw,if=floppy \
        -drive file=c.img,format=raw,if=ide,index=0 \
        -drive file=d.img,format=raw,if=ide,index=1 \
        -netdev user,id=n0 -device ${NIC:-ne2k_pci,netdev=n0} -no-reboot \
        ${ICOUNT:+-icount shift=$ICOUNT} "$@"
done
