#!/bin/sh
# run.sh [qemu args]: run the Windows 98 VM until /vm/stop exists.
# -no-reboot and the loop: after a reboot inside one QEMU process the guest
# gets no more interrupts (the startup menu's countdown and the keyboard
# stand still), so every guest reboot gets a new process.
cd /vm && rm -f stop
while [ ! -e stop ]; do
    rm -f mon.sock
    qemu-system-i386 -M pc -cpu "${CPU:-pentium2}" -m 128 -vga cirrus -display none \
        -rtc base=localtime -monitor unix:/vm/mon.sock,server,nowait -serial none \
        -drive file=${FLOPPY:-boot.img},format=raw,if=floppy \
        -drive file=c.img,format=raw,if=ide,index=0 \
        -drive file=d.img,format=raw,if=ide,index=1 \
        -netdev user,id=n0 -device ne2k_pci,netdev=n0 -no-reboot "$@"
done
