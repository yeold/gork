#!/bin/sh
# runnt5.sh DIR [qemu args]: the Windows 2000 or XP VM in /vm/DIR, as
# run.sh.  The CD stays in: with a system on the disk it asks for a key
# before booting and then starts the disk.
d=$1; shift
cd /vm/$d && rm -f stop
while [ ! -e stop ]; do
    rm -f /vm/mon.sock
    qemu-system-i386 -M pc -cpu "${CPU:-pentium3}" -m 256 -vga cirrus -display none \
        -rtc base=localtime -monitor unix:/vm/mon.sock,server,nowait -serial none \
        -drive file=${FLOPPY:-sif.img},format=raw,if=floppy \
        -drive file=c.img,format=qcow2,if=ide,index=0 \
        -drive file=cd.iso,media=cdrom,if=ide,index=2 \
        -netdev user,id=n0 -device ${NIC:-rtl8139},netdev=n0 -no-reboot -boot order=cd "$@"
done
